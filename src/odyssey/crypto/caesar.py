"""Caesar cipher and ROT13 implementation."""

from __future__ import annotations

from typing import Any

from odyssey.crypto.base import Cipher

_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_LOWER = "abcdefghijklmnopqrstuvwxyz"


class CaesarCipher(Cipher):
    """Classical monoalphabetic shift cipher preserving case and non-letters."""

    def __init__(self, shift: int = 3) -> None:
        if not isinstance(shift, int) or isinstance(shift, bool):
            raise ValueError("Caesar shift must be an integer.")
        normalized = shift % 26
        if normalized == 0:
            raise ValueError("Caesar shift must not be a multiple of 26 (no-op).")
        self._shift = normalized
        enc_upper = _UPPER[normalized:] + _UPPER[:normalized]
        enc_lower = _LOWER[normalized:] + _LOWER[:normalized]
        self._enc_table = str.maketrans(_UPPER + _LOWER, enc_upper + enc_lower)
        self._dec_table = str.maketrans(enc_upper + enc_lower, _UPPER + _LOWER)

    @property
    def shift(self) -> int:
        """Return effective shift in [1, 25]."""
        return self._shift

    @property
    def name(self) -> str:
        return "rot13" if self._shift == 13 else "caesar"

    def encrypt(self, plaintext: str) -> str:
        return plaintext.translate(self._enc_table)

    def decrypt(self, ciphertext: str) -> str:
        return ciphertext.translate(self._dec_table)

    def metadata(self) -> dict[str, Any]:
        return {
            "algorithm": self.name,
            "shift": self._shift,
            "self_inverse": self._shift == 13,
        }


class ROT13Cipher(CaesarCipher):
    """ROT13 special case of Caesar cipher (fixed shift of 13)."""

    def __init__(self) -> None:
        super().__init__(shift=13)
