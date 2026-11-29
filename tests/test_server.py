import http.client
import json
import threading
import unittest
from urllib.parse import urlencode

from src.linear_probe import LinearProbeHashTable
from src.server import ShortenerHTTPServer
from src.shortener import Shortener


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.shortener = Shortener()
        self.server = ShortenerHTTPServer(("127.0.0.1", 0), self.shortener)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.port, timeout=2
        )
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        result = response.status, response.headers, response.read()
        connection.close()
        return result

    def test_root_serves_url_form(self):
        status, headers, body = self.request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b'action="/shorten" method="post"', body)
        self.assertIn(b'name="url"', body)

    def test_json_api_uses_forwarded_origin_and_returns_json(self):
        url = "https://example.test/path"
        status, headers, body = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": url}),
            {
                "Content-Type": "application/json",
                "Host": "internal.example.test:8080",
                "X-Forwarded-Host": "short.example.test",
                "X-Forwarded-Proto": "https",
            },
        )
        payload = json.loads(body)

        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(payload["code"], "0")
        self.assertEqual(payload["short_url"], "https://short.example.test/0")

    def test_json_api_falls_back_to_request_host_and_http(self):
        status, _, body = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": "https://example.test"}),
            {
                "Content-Type": "application/json; charset=utf-8",
                "Host": "public.example.test:8443",
            },
        )

        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body)["short_url"], "http://public.example.test:8443/0"
        )

    def test_form_submission_shows_escaped_short_link(self):
        url = "https://example.test/?q=<script>"
        status, headers, body = self.request(
            "POST",
            "/shorten",
            urlencode({"url": url}),
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"URL \xec\xa4\x84\xec\x9d\xb4\xea\xb8\xb0", body)
        self.assertIn(b"&lt;script&gt;", body)
        self.assertNotIn(b"<script>", body)
        self.assertIn(b"http://127.0.0.1:", body)
        self.assertIn(b"/0", body)

    def test_short_link_redirects_with_http_302(self):
        url = "https://example.test/redirect"
        status, _, body = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": url}),
            {"Content-Type": "application/json"},
        )
        code = json.loads(body)["code"]

        self.assertEqual(status, 200)
        redirect_status, headers, _ = self.request("GET", f"/{code}")
        self.assertEqual(redirect_status, 302)
        self.assertEqual(headers["Location"], url)

    def test_invalid_json_and_urls_return_bad_request(self):
        cases = (
            ("not-json", "application/json"),
            (json.dumps({"url": "ftp://example.test"}), "application/json"),
            (json.dumps({"other": "https://example.test"}), "application/json"),
            (
                urlencode({"url": "https://example.test/has space"}),
                "application/x-www-form-urlencoded",
            ),
        )
        for body, content_type in cases:
            with self.subTest(content_type=content_type, body=body):
                status, _, _ = self.request(
                    "POST",
                    "/shorten",
                    body,
                    {"Content-Type": content_type},
                )
                self.assertEqual(status, 400)

    def test_unregistered_code_returns_not_found(self):
        status, _, _ = self.request("GET", "/not-registered")
        self.assertEqual(status, 404)

    def test_table_shows_chains_nodes_and_horner_trace(self):
        url = "https://example.test/?q=<script>"
        self.shortener.shorten(url)

        status, headers, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"URL \xe2\x86\x92 \xec\xbd\x94\xeb\x93\x9c", body)
        self.assertIn("방식: 개별 체이닝".encode(), body)
        self.assertIn("용량: 8".encode(), body)
        self.assertIn("저장 키 개수: 1".encode(), body)
        self.assertIn("적재율: 0.125000".encode(), body)
        self.assertIn(b"URL \xed\x82\xa4", body)
        self.assertIn(b"0", body)
        self.assertIn(b"&lt;script&gt;", body)
        self.assertIn(b" \xe2\x86\x92 <code>NULL</code>", body)
        self.assertIn(b"<details>", body)
        self.assertIn(b"Horner", body)
        self.assertIn(b"ord(", body)

    def test_table_connects_colliding_nodes_with_arrows(self):
        first_url = "https://example.test/a"
        second_url = "https://example.test/i"
        self.assertEqual(
            self.shortener.url_table.hash_trace(first_url)[-1],
            self.shortener.url_table.hash_trace(second_url)[-1],
        )
        self.shortener.shorten(first_url)
        self.shortener.shorten(second_url)

        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn(first_url.encode(), body)
        self.assertIn(second_url.encode(), body)
        self.assertIn(b"</span> \xe2\x86\x92 <span class=\"node\">", body)


class LinearProbeServerTests(unittest.TestCase):
    def setUp(self):
        self.shortener = Shortener(table_class=LinearProbeHashTable)
        self.server = ShortenerHTTPServer(("127.0.0.1", 0), self.shortener)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.port, timeout=2
        )
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        result = response.status, response.headers, response.read()
        connection.close()
        return result

    def test_linear_table_shorten_duplicate_redirect_and_error_statuses(self):
        url = "https://linear.example.test/item"
        request_body = json.dumps({"url": url})
        request_headers = {"Content-Type": "application/json"}

        status, _, first_body = self.request(
            "POST", "/shorten", request_body, request_headers
        )
        first_code = json.loads(first_body)["code"]
        second_status, _, second_body = self.request(
            "POST", "/shorten", request_body, request_headers
        )
        second_code = json.loads(second_body)["code"]

        self.assertEqual(status, 200)
        self.assertEqual(second_status, 200)
        self.assertEqual(first_code, second_code)
        redirect_status, redirect_headers, _ = self.request(
            "GET", f"/{first_code}"
        )
        self.assertEqual(redirect_status, 302)
        self.assertEqual(redirect_headers["Location"], url)

        invalid_status, _, _ = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": "ftp://invalid.example.test"}),
            request_headers,
        )
        missing_status, _, _ = self.request("GET", "/missing-code")
        self.assertEqual(invalid_status, 400)
        self.assertEqual(missing_status, 404)

    def test_linear_table_page_shows_every_slot_stats_and_probe_trace(self):
        first_url = "https://linear.example.test/0"
        colliding_url = "https://linear.example.test/8"
        table = self.shortener.url_table
        self.assertEqual(
            table.hash_trace(first_url)[-1],
            table.hash_trace(colliding_url)[-1],
        )
        self.shortener.shorten(first_url)
        self.shortener.shorten(colliding_url)

        status, headers, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("방식: 선형 탐지".encode(), body)
        self.assertIn("용량: 8".encode(), body)
        self.assertIn("저장 키 개수: 2".encode(), body)
        self.assertIn("적재율: 0.250000".encode(), body)
        for index in range(8):
            self.assertIn(f"슬롯 {index}:".encode(), body)
        self.assertIn("빈 슬롯".encode(), body)
        self.assertIn(first_url.encode(), body)
        self.assertIn(colliding_url.encode(), body)
        self.assertIn("Horner 해시 계산 과정".encode(), body)
        self.assertIn("탐지 경로(시작 위치 → 저장 위치):".encode(), body)
        self.assertIn("탐지 횟수: 2".encode(), body)
