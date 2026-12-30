"""Factory registry for creating classical ciphers by name or manifest metadata."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from odyssey.constants import DEFAULT_SUBSTITUTION_KEYWORD
from odyssey.crypto.atbash import AtbashCipher
from odyssey.crypto.baconian import BaconianCipher
from odyssey.crypto.base import Cipher
from odyssey.crypto.caesar import CaesarCipher, ROT13Cipher
from odyssey.crypto.substitution import SubstitutionCipher
from odyssey.crypto.vigenere import VigenereCipher

SUPPORTED_CIPHERS: tuple[str, ...] = (
    "rot13",
    "caesar",
    "atbash",
    "baconian",
    "substitution",
    "vigenere",
)


def create_cipher(
    name: str,
    *,
    shift: int = 13,
    key: str | None = None,
) -> Cipher:
    """Instantiate a classical cipher from its canonical name and parameters."""
    normalized = name.strip().lower()
    if normalized == "rot13":
        return ROT13Cipher()
    if normalized == "caesar":
        return CaesarCipher(shift=shift)
    if normalized == "atbash":
        return AtbashCipher()
    if normalized == "baconian":
        return BaconianCipher()
    if normalized == "substitution":
        return SubstitutionCipher(key=key or DEFAULT_SUBSTITUTION_KEYWORD)
    if normalized == "vigenere":
        return VigenereCipher(key=key or DEFAULT_SUBSTITUTION_KEYWORD)
    supported = ", ".join(SUPPORTED_CIPHERS)
    raise ValueError(f"Unsupported cipher '{name}'. Choose from: {supported}")


def create_cipher_from_metadata(meta: Mapping[str, Any]) -> Cipher:
    """Reconstruct a cipher instance from saved manifest/payload metadata."""
    raw_algo = str(meta.get("algorithm") or meta.get("encryption_algorithm") or "rot13")
    raw_shift = meta.get("shift", 13)
    if isinstance(raw_shift, bool):
        shift = 13
    elif isinstance(raw_shift, (int, str)):
        shift = int(raw_shift)
    else:
        shift = 13
    raw_key = meta.get("key")
    key = str(raw_key) if raw_key is not None else None
    return create_cipher(raw_algo, shift=shift, key=key)
