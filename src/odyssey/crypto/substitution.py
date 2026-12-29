"""Keyed monoalphabetic substitution cipher implementation."""

from __future__ import annotations

from typing import Any

from odyssey.constants import DEFAULT_SUBSTITUTION_KEYWORD
from odyssey.crypto.base import Cipher

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def build_keyed_alphabet(keyword: str) -> str:
    """Derive a 26-letter substitution alphabet from a keyword or full key."""
    cleaned = [ch for ch in keyword.upper() if "A" <= ch <= "Z"]
    if not cleaned:
        raise ValueError("Substitution key must contain at least one ASCII letter.")
    seen: list[str] = []
    for ch in cleaned:
        if ch not in seen:
            seen.append(ch)
    for ch in _ALPHABET:
        if ch not in seen:
            seen.append(ch)
    alphabet = "".join(seen)
    if alphabet == _ALPHABET:
        raise ValueError("Substitution key produces an identity alphabet; choose another key.")
    return alphabet


class SubstitutionCipher(Cipher):
    """Keyword-derived monoalphabetic substitution cipher."""

    def __init__(self, key: str = DEFAULT_SUBSTITUTION_KEYWORD) -> None:
        self._key = key
        self._cipher_alphabet = build_keyed_alphabet(key)
        self._encrypt_map: dict[str, str] = {}
        self._decrypt_map: dict[str, str] = {}

        for plain_ch, cipher_ch in zip(_ALPHABET, self._cipher_alphabet, strict=True):
            self._encrypt_map[plain_ch] = cipher_ch
            self._encrypt_map[plain_ch.lower()] = cipher_ch.lower()
            self._decrypt_map[cipher_ch] = plain_ch
            self._decrypt_map[cipher_ch.lower()] = plain_ch.lower()

    @property
    def name(self) -> str:
        return "substitution"

    @property
    def key(self) -> str:
        """Original keyword used to derive the substitution alphabet."""
        return self._key

    @property
    def cipher_alphabet(self) -> str:
        """26-letter uppercase substitution alphabet."""
        return self._cipher_alphabet

    def encrypt(self, plaintext: str) -> str:
        return "".join(self._encrypt_map.get(ch, ch) for ch in plaintext)

    def decrypt(self, ciphertext: str) -> str:
        return "".join(self._decrypt_map.get(ch, ch) for ch in ciphertext)

    def metadata(self) -> dict[str, Any]:
        return {
            "algorithm": self.name,
            "key": self._key,
            "cipher_alphabet": self._cipher_alphabet,
        }
