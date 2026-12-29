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
        self._shifts = tuple(ord(ch) - ord("A") for ch in self._key)

    @property
    def name(self) -> str:
        return "vigenere"

    @property
    def key(self) -> str:
        """Normalized uppercase ASCII keyword."""
        return self._key

    def _transform(self, text: str, *, decrypt: bool) -> str:
        out: list[str] = []
        key_idx = 0
        key_len = len(self._shifts)

        for ch in text:
            if "A" <= ch <= "Z":
                shift = self._shifts[key_idx % key_len]
                delta = -shift if decrypt else shift
                out.append(chr(((ord(ch) - ord("A") + delta) % 26) + ord("A")))
                key_idx += 1
            elif "a" <= ch <= "z":
                shift = self._shifts[key_idx % key_len]
                delta = -shift if decrypt else shift
                out.append(chr(((ord(ch) - ord("a") + delta) % 26) + ord("a")))
                key_idx += 1
            else:
                out.append(ch)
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
