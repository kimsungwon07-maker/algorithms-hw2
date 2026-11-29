import unittest

from src.base62 import encode
from src.shortener import Shortener


VALID_URL = "https://example.com/path"


class ShortenerTests(unittest.TestCase):
    def test_same_url_reuses_code_and_distinct_urls_get_distinct_codes(self):
        shortener = Shortener()

        first_code = shortener.shorten(VALID_URL)
        self.assertEqual(shortener.shorten(VALID_URL), first_code)

        different_url_code = shortener.shorten("https://example.com/path/")
        self.assertNotEqual(different_url_code, first_code)
        self.assertEqual(first_code, encode(0))
        self.assertEqual(different_url_code, encode(1))

    def test_url_matching_is_exact_and_not_normalized(self):
        shortener = Shortener()
        lower_case_code = shortener.shorten("https://example.com")
        upper_case_code = shortener.shorten("https://EXAMPLE.com")

        self.assertNotEqual(lower_case_code, upper_case_code)
        self.assertEqual(shortener.expand(lower_case_code), "https://example.com")
        self.assertEqual(shortener.expand(upper_case_code), "https://EXAMPLE.com")

    def test_expand_returns_original_url_and_unknown_code_raises_key_error(self):
        shortener = Shortener()
        code = shortener.shorten(VALID_URL)

        self.assertEqual(shortener.expand(code), VALID_URL)
        with self.assertRaises(KeyError):
            shortener.expand("unknown-code")

    def test_invalid_urls_raise_without_consuming_a_code_or_changing_mappings(self):
        shortener = Shortener()
        existing_code = shortener.shorten(VALID_URL)

        invalid_urls = (
            "",
            " https://example.com",
            "https://example.com/has space",
            "ftp://example.com",
            "https:///missing-host",
        )
        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    shortener.shorten(url)

        self.assertEqual(shortener.shorten(VALID_URL), existing_code)
        self.assertEqual(shortener.shorten("https://other.example"), encode(1))
        self.assertEqual(shortener.expand(existing_code), VALID_URL)

    def test_url_length_limit_includes_boundary(self):
        shortener = Shortener()
        prefix = "https://example.com/"
        url_at_limit = prefix + "a" * (2048 - len(prefix))

        self.assertEqual(len(url_at_limit), 2048)
        code = shortener.shorten(url_at_limit)
        self.assertEqual(shortener.expand(code), url_at_limit)

        with self.assertRaises(ValueError):
            shortener.shorten(url_at_limit + "a")

    def test_codes_cross_base62_single_digit_boundary(self):
        shortener = Shortener()
        codes = [
            shortener.shorten(f"https://example.com/{index}")
            for index in range(63)
        ]

        self.assertEqual(codes[0], "0")
        self.assertEqual(codes[60], "Y")
        self.assertEqual(codes[61], "Z")
        self.assertEqual(codes[62], "10")
        self.assertEqual(shortener.expand(codes[61]), "https://example.com/61")
        self.assertEqual(shortener.expand(codes[62]), "https://example.com/62")

    def test_hash_table_implementation_can_be_injected(self):
        class ListBackedTable:
            instances = []

            def __init__(self, **kwargs):
                self.entries = []
                type(self).instances.append(self)

            def put(self, key, value):
                for index, (stored_key, _) in enumerate(self.entries):
                    if stored_key == key:
                        self.entries[index] = (key, value)
                        return
                self.entries.append((key, value))

            def get(self, key):
                for stored_key, value in self.entries:
                    if stored_key == key:
                        return value
                raise KeyError(key)

        ListBackedTable.instances = []
        shortener = Shortener(table_class=ListBackedTable)
        code = shortener.shorten(VALID_URL)

        self.assertEqual(shortener.expand(code), VALID_URL)
        self.assertEqual(len(ListBackedTable.instances), 2)


if __name__ == "__main__":
    unittest.main()
