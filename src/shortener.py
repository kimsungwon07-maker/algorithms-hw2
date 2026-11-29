"""In-memory URL shortening service."""

from collections.abc import Callable
from typing import Protocol
from urllib.parse import urlsplit

from src.base62 import encode
from src.hash_table import HashTable
from src.linear_probe import LinearProbeHashTable


class _StringTable(Protocol):
    def put(self, key: str, value: str) -> None: ...

    def get(self, key: str) -> str: ...


class Shortener:
    def __init__(self, table_class: Callable[[], _StringTable] = HashTable) -> None:
        self._url_to_code = table_class()
        self._code_to_url = table_class()
        self._next_id = 0

    @property
    def url_table(self) -> HashTable[str] | LinearProbeHashTable:
        if not isinstance(self._url_to_code, (HashTable, LinearProbeHashTable)):
            raise TypeError("URL table visualization requires a supported hash table")
        return self._url_to_code

    @staticmethod
    def _validate_url(url: str) -> None:
        if not isinstance(url, str):
            raise ValueError("url must be a string")
        if not url or len(url) > 2048 or any(character.isspace() for character in url):
            raise ValueError("url must be non-empty, whitespace-free, and at most 2048 characters")

        try:
            parsed = urlsplit(url)
        except ValueError as error:
            raise ValueError("url must be an absolute HTTP or HTTPS URL") from error

        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError("url must be an absolute HTTP or HTTPS URL with a host")

    def shorten(self, url: str) -> str:
        self._validate_url(url)
        try:
            return self._url_to_code.get(url)
        except KeyError:
            pass

        code = encode(self._next_id)
        self._url_to_code.put(url, code)
        self._code_to_url.put(code, url)
        self._next_id += 1
        return code

    def expand(self, code: str) -> str:
        return self._code_to_url.get(code)
