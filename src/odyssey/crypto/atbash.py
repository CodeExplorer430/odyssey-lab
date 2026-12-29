"""Atbash classical cipher implementation."""

from __future__ import annotations

from typing import Any

from odyssey.crypto.base import Cipher


class AtbashCipher(Cipher):
    """Self-inverse alphabet-reversal cipher (A<->Z, B<->Y, ..., M<->N)."""

    @property
    def name(self) -> str:
        return "atbash"

    def _transform(self, text: str) -> str:
        out: list[str] = []
        for ch in text:
            if "A" <= ch <= "Z":
                out.append(chr(ord("Z") - (ord(ch) - ord("A"))))
            elif "a" <= ch <= "z":
                out.append(chr(ord("z") - (ord(ch) - ord("a"))))
            else:
                out.append(ch)
        return "".join(out)

    def encrypt(self, plaintext: str) -> str:
        return self._transform(plaintext)

    def decrypt(self, ciphertext: str) -> str:
        return self._transform(ciphertext)

    def metadata(self) -> dict[str, Any]:
        return {"algorithm": self.name, "self_inverse": True}
