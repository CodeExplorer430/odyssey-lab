"""Caesar cipher and ROT13 implementation."""

from __future__ import annotations

from typing import Any

from odyssey.crypto.base import Cipher


class CaesarCipher(Cipher):
    """Classical monoalphabetic shift cipher preserving case and non-letters."""

    def __init__(self, shift: int = 3) -> None:
        if not isinstance(shift, int) or isinstance(shift, bool):
            raise ValueError("Caesar shift must be an integer.")
        normalized = shift % 26
        if normalized == 0:
            raise ValueError("Caesar shift must not be a multiple of 26 (no-op).")
        self._shift = normalized

    @property
    def shift(self) -> int:
        """Return effective shift in [1, 25]."""
        return self._shift

    @property
    def name(self) -> str:
        return "rot13" if self._shift == 13 else "caesar"

    def _transform(self, text: str, delta: int) -> str:
        out: list[str] = []
        for ch in text:
            if "A" <= ch <= "Z":
                out.append(chr(((ord(ch) - ord("A") + delta) % 26) + ord("A")))
            elif "a" <= ch <= "z":
                out.append(chr(((ord(ch) - ord("a") + delta) % 26) + ord("a")))
            else:
                out.append(ch)
        return "".join(out)

    def encrypt(self, plaintext: str) -> str:
        return self._transform(plaintext, self._shift)

    def decrypt(self, ciphertext: str) -> str:
        return self._transform(ciphertext, -self._shift)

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
