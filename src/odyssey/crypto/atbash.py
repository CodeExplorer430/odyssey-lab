"""Atbash classical cipher implementation."""

from __future__ import annotations

from typing import Any

from odyssey.crypto.base import Cipher

_ATBASH_TABLE = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "ZYXWVUTSRQPONMLKJIHGFEDCBAzyxwvutsrqponmlkjihgfedcba",
)


class AtbashCipher(Cipher):
    """Self-inverse alphabet-reversal cipher (A<->Z, B<->Y, ..., M<->N)."""

    @property
    def name(self) -> str:
        return "atbash"

    def encrypt(self, plaintext: str) -> str:
        return plaintext.translate(_ATBASH_TABLE)

    def decrypt(self, ciphertext: str) -> str:
        return ciphertext.translate(_ATBASH_TABLE)

    def metadata(self) -> dict[str, Any]:
        return {"algorithm": self.name, "self_inverse": True}
