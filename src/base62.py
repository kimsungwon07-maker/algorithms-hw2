"""Base62 encoding and decoding."""

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def encode(n):
    """Encode a non-negative integer as a Base62 string."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an integer")
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return ALPHABET[0]

    encoded = []
    while n:
        n, remainder = divmod(n, len(ALPHABET))
        encoded.append(ALPHABET[remainder])
    return "".join(reversed(encoded))


def decode(s):
    """Decode a Base62 string to a non-negative integer."""
    if not isinstance(s, str):
        raise TypeError("s must be a string")
    if not s:
        raise ValueError("s must not be empty")

    value = 0
    for character in s:
        if "0" <= character <= "9":
            digit = ord(character) - ord("0")
        elif "a" <= character <= "z":
            digit = ord(character) - ord("a") + 10
        elif "A" <= character <= "Z":
            digit = ord(character) - ord("A") + 36
        else:
            raise ValueError(f"invalid Base62 character: {character!r}") from None
        value = value * len(ALPHABET) + digit
    return value
