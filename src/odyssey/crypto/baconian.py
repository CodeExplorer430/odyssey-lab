"""Baconian 5-bit classical cipher implementation (26-letter variant)."""

from __future__ import annotations

from typing import Any

from odyssey.crypto.base import Cipher

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_ENCODE_UPPER: dict[str, str] = {
    letter: f"{idx:05b}".replace("0", "A").replace("1", "B") for idx, letter in enumerate(_ALPHABET)
}
_ENCODE_LOWER: dict[str, str] = {
    letter.lower(): code.lower() for letter, code in _ENCODE_UPPER.items()
}
_DECODE_MAP: dict[str, str] = {code: letter for letter, code in _ENCODE_UPPER.items()}
_DECODE_MAP.update({code: letter for letter, code in _ENCODE_LOWER.items()})

# Token delimiter and literal escape prefix so arbitrary text round-trips cleanly
_SEP = " "
_LITERAL_PREFIX = "~"


class BaconianCipher(Cipher):
    """26-letter Baconian cipher encoding ASCII letters as 5-char A/B sequences.

    Uppercase letters map to uppercase 5-char A/B groups (A=AAAAA .. Z=BBABB);
    lowercase letters map to lowercase 5-char a/b groups so case survives
    round-trip decryption. Non-letter characters are hex-escaped (`~XX`) so
    punctuation, newlines, and digits round-trip losslessly.
    """

    @property
    def name(self) -> str:
        return "baconian"

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        tokens: list[str] = []
        for ch in plaintext:
            if ch in _ENCODE_UPPER:
                tokens.append(_ENCODE_UPPER[ch])
            elif ch in _ENCODE_LOWER:
                tokens.append(_ENCODE_LOWER[ch])
            else:
                tokens.append(f"{_LITERAL_PREFIX}{ord(ch):x}")
        return _SEP.join(tokens)

    def decrypt(self, ciphertext: str) -> str:
        if not ciphertext.strip():
            return ""
        out: list[str] = []
        for token in ciphertext.strip().split():
            if token in _DECODE_MAP:
                out.append(_DECODE_MAP[token])
            elif token.startswith(_LITERAL_PREFIX) and len(token) > 1:
                try:
                    cp = int(token[1:], 16)
                    if 0xD800 <= cp <= 0xDFFF:
                        out.append(token)
                    else:
                        out.append(chr(cp))
                except (ValueError, OverflowError):
                    out.append(token)
            elif len(token) == 5 and token.upper() in _DECODE_MAP:
                out.append(_DECODE_MAP[token.upper()])
            else:
                out.append(token)
        return "".join(out)

    def metadata(self) -> dict[str, Any]:
        return {"algorithm": self.name, "variant": "26-letter-5bit"}
