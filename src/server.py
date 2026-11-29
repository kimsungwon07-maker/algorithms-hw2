"""HTTP interface for the in-memory URL shortener."""

import argparse
import html
import json
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hash_table import HashTable
from src.linear_probe import LinearProbeHashTable
from src.shortener import Shortener

BODY_READ_TIMEOUT_SECONDS = 5
CONNECTION_TIMEOUT_SECONDS = 30
MAX_REQUEST_BODY_BYTES = 1_048_576


class _JSONObject:
    def __init__(self, pairs: list[tuple[str, object]]) -> None:
        self.pairs = pairs


class _RequestBodyTooLarge(ValueError):
    pass


class ShortenerHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self, server_address: tuple[str, int], shortener: Shortener | None = None
    ) -> None:
        self.shortener = shortener if shortener is not None else Shortener()
        self.shortener_lock = threading.RLock()
        super().__init__(server_address, ShortenerRequestHandler)


class ShortenerRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(CONNECTION_TIMEOUT_SECONDS)

    @property
    def application_server(self) -> ShortenerHTTPServer:
        if not isinstance(self.server, ShortenerHTTPServer):
            raise RuntimeError("handler requires ShortenerHTTPServer")
        return self.server

    @property
    def shortener(self) -> Shortener:
        return self.application_server.shortener

    def _send_body(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: HTTPStatus, body: str) -> None:
        self._send_body(status, "text/html; charset=utf-8", body.encode("utf-8"))

    def _send_json(self, status: HTTPStatus, pairs: tuple[tuple[str, str], ...]) -> None:
        fields = []
        for key, value in pairs:
            fields.append(f"{json.dumps(key)}:{json.dumps(value)}")
        body = ("{" + ",".join(fields) + "}").encode("utf-8")
        self._send_body(status, "application/json; charset=utf-8", body)

    @staticmethod
    def _page(title: str, body: str) -> str:
        return (
            "<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
            f"<title>{html.escape(title)}</title></head><body>"
            f"<h1>{html.escape(title)}</h1>{body}</body></html>"
        )

    def _form(self, message: str = "", url: str = "", short_url: str = "") -> str:
        safe_url = html.escape(url, quote=True)
        safe_message = html.escape(message)
        body = (
            '<form action="/shorten" method="post">'
            '<label for="url">URL</label> '
            f'<input id="url" name="url" type="url" value="{safe_url}" required> '
            '<button type="submit">URL 줄이기</button></form>'
        )
        if safe_message:
            body += f"<p>{safe_message}</p>"
        if short_url:
            safe_short_url = html.escape(short_url, quote=True)
            body += (
                f'<p>단축 링크: <a href="{safe_short_url}">'
                f"{html.escape(short_url)}</a></p>"
            )
        return self._page("URL 단축 서비스", body)

    def _request_origin(self) -> tuple[str, str]:
        forwarded_host = self.headers.get("X-Forwarded-Host")
        host_value = forwarded_host if forwarded_host else self.headers.get("Host", "")
        host = host_value.split(",", 1)[0].strip()

        forwarded_proto = self.headers.get("X-Forwarded-Proto")
        proto_value = forwarded_proto if forwarded_proto else "http"
        scheme = proto_value.split(",", 1)[0].strip().lower()

        if scheme not in ("http", "https"):
            raise ValueError("unsupported forwarded protocol")
        if not host or any(
            character.isspace() or character in "/?#\\@"
            for character in host
        ):
            raise ValueError("invalid request host")
        try:
            authority = urlsplit(f"{scheme}://{host}")
            authority.port
        except ValueError as error:
            raise ValueError("invalid request host") from error
        if (
            authority.hostname is None
            or authority.path
            or authority.query
            or authority.fragment
            or authority.username is not None
        ):
            raise ValueError("invalid request host")
        return scheme, host

    def _read_body(self) -> bytes:
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            raise ValueError("Transfer-Encoding is not supported")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("invalid Content-Length") from error
        if length < 0:
            raise ValueError("invalid Content-Length")
        if length > MAX_REQUEST_BODY_BYTES:
            self.close_connection = True
            raise _RequestBodyTooLarge("request body is too large")

        previous_timeout = self.connection.gettimeout()
        self.connection.settimeout(BODY_READ_TIMEOUT_SECONDS)
        try:
            body = self.rfile.read(length)
        except TimeoutError as error:
            self.close_connection = True
            raise TimeoutError("request body timed out") from error
        finally:
            self.connection.settimeout(previous_timeout)
        if len(body) != length:
            self.close_connection = True
            raise ValueError("incomplete request body")
        return body

    @staticmethod
    def _is_json_content_type(content_type: str) -> bool:
        media_type = content_type.split(";", 1)[0].strip().lower()
        return media_type == "application/json" or media_type.endswith("+json")

    @classmethod
    def _extract_url(cls, content_type: str, body: bytes) -> tuple[str, bool]:
        media_type = content_type.split(";", 1)[0].strip().lower()
        if cls._is_json_content_type(content_type):
            payload = json.loads(body.decode("utf-8"), object_pairs_hook=_JSONObject)
            if not isinstance(payload, _JSONObject):
                raise ValueError("JSON request body must be an object")
            url = None
            for key, value in payload.pairs:
                if key == "url":
                    url = value
            if not isinstance(url, str):
                raise ValueError("JSON request must include a string URL")
            return url, True

        if media_type == "application/x-www-form-urlencoded":
            fields = parse_qsl(body.decode("utf-8"), keep_blank_values=True)
            for key, value in fields:
                if key == "url":
                    return value, False
            raise ValueError("form request must include a URL")

        raise ValueError("use JSON or form-encoded request data")

    def _send_not_found(self) -> None:
        self._send_html(
            HTTPStatus.NOT_FOUND,
            self._page("404 Not Found", "<p>Not found.</p>"),
        )

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            self._send_html(HTTPStatus.OK, self._form())
            return
        if path == "/table":
            self._send_table()
            return
        if path.startswith("/") and "/" not in path[1:] and path[1:]:
            code = path[1:]
            try:
                with self.application_server.shortener_lock:
                    url = self.shortener.expand(code)
            except KeyError:
                self._send_not_found()
                return
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._send_not_found()

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/shorten":
            self._send_not_found()
            return

        content_type = self.headers.get("Content-Type", "")
        is_json = self._is_json_content_type(content_type)
        try:
            url, is_json = self._extract_url(content_type, self._read_body())
            scheme, host = self._request_origin()
            with self.application_server.shortener_lock:
                code = self.shortener.shorten(url)
            short_url = f"{scheme}://{host}/{code}"
        except _RequestBodyTooLarge as error:
            self._send_request_error(
                is_json, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, str(error)
            )
            return
        except TimeoutError as error:
            self.close_connection = True
            self._send_request_error(is_json, HTTPStatus.REQUEST_TIMEOUT, str(error))
            return
        except (ValueError, UnicodeError) as error:
            self._send_request_error(is_json, HTTPStatus.BAD_REQUEST, str(error))
            return

        if is_json:
            self._send_json(
                HTTPStatus.OK, (("code", code), ("short_url", short_url))
            )
        else:
            self._send_html(HTTPStatus.OK, self._form("단축 링크가 발급되었습니다.", url, short_url))

    def _send_request_error(
        self, is_json: bool, status: HTTPStatus, message: str
    ) -> None:
        if is_json:
            self._send_json(status, (("error", message),))
        else:
            self._send_html(status, self._form(message))

    def _send_table(self) -> None:
        try:
            scheme, host = self._request_origin()
            with self.application_server.shortener_lock:
                table = self.shortener.url_table
                capacity = table.capacity
                entry_count = len(table)
                load_factor = table.load_factor
                is_linear = isinstance(table, LinearProbeHashTable)
                buckets = tuple(
                    (
                        index,
                        tuple(
                            (
                                key,
                                code,
                                table.hash_trace(key),
                                table.probe_trace(key) if is_linear else (),
                            )
                            for key, code in entries
                        ),
                    )
                    for index, entries in table.iter_buckets()
                )
        except (TypeError, ValueError) as error:
            self._send_html(
                HTTPStatus.BAD_REQUEST,
                self._page("400 Bad Request", f"<p>{html.escape(str(error))}</p>"),
            )
            return

        body_parts = [
            "<p>URL → 코드 해시 테이블</p>",
            (
                f"<p>방식: {'선형 탐지' if is_linear else '개별 체이닝'}; "
                f"용량: {capacity}; 저장 키 개수: {entry_count}; "
                f"적재율: {load_factor:.6f}</p><ol>"
            ),
        ]
        if not is_linear and not isinstance(table, HashTable):
            self._send_html(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                self._page("500 Internal Server Error", "<p>Unsupported hash table.</p>"),
            )
            return

        for index, entries in buckets:
            if is_linear:
                body_parts.append(f'<li class="slot">슬롯 {index}: ')
                if not entries:
                    body_parts.append("<strong>빈 슬롯</strong></li>")
                    continue
                key, code, trace, probe_path = entries[0]
                body_parts.append(
                    self._format_table_node(
                        key, code, trace, capacity, scheme, host, probe_path
                    )
                )
                body_parts.append("</li>")
                continue

            body_parts.append(f"<li>버킷 {index}: ")
            if not entries:
                body_parts.append("<code>NULL</code></li>")
                continue

            nodes = []
            for key, code, trace, _ in entries:
                nodes.append(
                    self._format_table_node(
                        key, code, trace, capacity, scheme, host, ()
                    )
                )
            body_parts.append(" → ".join(nodes) + " → <code>NULL</code></li>")
        body_parts.append("</ol>")
        body_parts.append('<p><a href="/">돌아가기</a></p>')
        self._send_html(HTTPStatus.OK, self._page("해시 테이블", "".join(body_parts)))

    @staticmethod
    def _format_table_node(
        key: str,
        code: str,
        trace: tuple[int, ...],
        capacity: int,
        scheme: str,
        host: str,
        probe_path: tuple[int, ...],
    ) -> str:
        safe_key = html.escape(key)
        short_url = f"{scheme}://{host}/{code}"
        safe_short_url = html.escape(short_url, quote=True)
        previous = 0
        steps = []
        for character, value in zip(key, trace):
            step = (
                f"h = (31 * {previous} + ord({character!r})) "
                f"% {capacity} = {value}"
            )
            steps.append(html.escape(step))
            previous = value
        explanation = "; ".join(steps) if steps else "h = 0"
        node = (
            '<span class="node">'
            f"<code>URL 키: {safe_key}</code>; "
            f"<code>단축 코드: {html.escape(code)}</code>; "
            f'<a href="{safe_short_url}">{html.escape(short_url)}</a> '
            "<details><summary>Horner 해시 계산 과정</summary>"
            f"<code>{explanation}</code></details>"
        )
        if probe_path:
            escaped_path = " → ".join(str(index) for index in probe_path)
            node += (
                "<p>탐지 경로(시작 위치 → 저장 위치): "
                f"<code>{escaped_path}</code>; 탐지 횟수: "
                f"{len(probe_path)}</p>"
            )
        return node + "</span>"

def main() -> None:
    parser = argparse.ArgumentParser(description="Run the URL shortener server.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--table",
        choices=("chaining", "linear"),
        default="chaining",
        help="hash-table strategy (default: chaining)",
    )
    args = parser.parse_args()

    if args.table == "linear":
        shortener = Shortener(table_class=LinearProbeHashTable)
    else:
        shortener = Shortener(table_class=HashTable)
    server = ShortenerHTTPServer(("", args.port), shortener)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
