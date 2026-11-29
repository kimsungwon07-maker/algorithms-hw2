import unittest

from src.base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_encode_uses_the_specified_digit_order(self):
        self.assertEqual(encode(0), "0")
        self.assertEqual(encode(9), "9")
        self.assertEqual(encode(10), "a")
        self.assertEqual(encode(35), "z")
        self.assertEqual(encode(36), "A")
        self.assertEqual(encode(61), "Z")
        self.assertEqual(encode(62), "10")

    def test_decode_uses_the_specified_digit_order(self):
        for encoded, expected in (
            ("0", 0),
            ("9", 9),
            ("a", 10),
            ("z", 35),
            ("A", 36),
            ("Z", 61),
            ("10", 62),
        ):
            with self.subTest(encoded=encoded):
                self.assertEqual(decode(encoded), expected)

    def test_large_numbers_round_trip(self):
        number = 2**256 + 123456789
        self.assertEqual(decode(encode(number)), number)

    def test_encode_rejects_negative_and_non_integer_values(self):
        with self.assertRaises(ValueError):
            encode(-1)
        with self.assertRaises(TypeError):
            encode("1")

    def test_decode_rejects_empty_and_invalid_strings(self):
        with self.assertRaises(ValueError):
            decode("")
        with self.assertRaises(ValueError):
            decode("a!")
        with self.assertRaises(TypeError):
            decode(1)


if __name__ == "__main__":
    unittest.main()
