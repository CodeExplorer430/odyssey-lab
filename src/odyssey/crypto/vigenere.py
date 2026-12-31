"""Vigenere polyalphabetic classical cipher implementation."""

from __future__ import annotations

from typing import Any

from odyssey.constants import DEFAULT_SUBSTITUTION_KEYWORD
from odyssey.crypto.base import Cipher


def _normalize_vigenere_key(key: str) -> str:
    cleaned = "".join(ch for ch in key.upper() if "A" <= ch <= "Z")
    if len(cleaned) < 2:
        raise ValueError("Vigenere key must contain at least two ASCII letters.")
    if all(ch == "A" for ch in cleaned):
        raise ValueError("Vigenere key of all 'A' letters is a no-op; choose another key.")
    return cleaned


class VigenereCipher(Cipher):
    """Classical polyalphabetic Vigenere cipher preserving case and non-letters."""

    def __init__(self, key: str = DEFAULT_SUBSTITUTION_KEYWORD) -> None:
        self._key = _normalize_vigenere_key(key)
        self._shifts = tuple(ord(ch) - 65 for ch in self._key)
        self._enc_upper = tuple(
            tuple(chr(((i + s) % 26) + 65) for i in range(26)) for s in self._shifts
        )
        self._enc_lower = tuple(
            tuple(chr(((i + s) % 26) + 97) for i in range(26)) for s in self._shifts
        )
        self._dec_upper = tuple(
            tuple(chr(((i - s) % 26) + 65) for i in range(26)) for s in self._shifts
        )
        self._dec_lower = tuple(
            tuple(chr(((i - s) % 26) + 97) for i in range(26)) for s in self._shifts
        )

    @property
    def name(self) -> str:
        return "vigenere"

    @property
    def key(self) -> str:
        """Normalized uppercase ASCII keyword."""
        return self._key

    def _transform(self, text: str, *, decrypt: bool) -> str:
        upper_tables = self._dec_upper if decrypt else self._enc_upper
        lower_tables = self._dec_lower if decrypt else self._enc_lower
        out: list[str] = []
        append = out.append
        key_idx = 0
        key_len = len(self._shifts)

        for ch in text:
            code = ord(ch)
            if 65 <= code <= 90:
                append(upper_tables[key_idx][code - 65])
                key_idx += 1
                if key_idx == key_len:
                    key_idx = 0
            elif 97 <= code <= 122:
                append(lower_tables[key_idx][code - 97])
                key_idx += 1
                if key_idx == key_len:
                    key_idx = 0
            else:
                append(ch)
        return "".join(out)

    def encrypt(self, plaintext: str) -> str:
        return self._transform(plaintext, decrypt=False)

    def decrypt(self, ciphertext: str) -> str:
        return self._transform(ciphertext, decrypt=True)

    def metadata(self) -> dict[str, Any]:
        return {
            "algorithm": self.name,
            "key": self._key,
            "key_length": len(self._key),
            "polyalphabetic": True,
        }
