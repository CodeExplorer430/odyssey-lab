"""Base protocol for classical educational ciphers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Cipher(ABC):
    """Abstract base class for reversible educational classical ciphers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Canonical lowercase cipher identifier."""

    @abstractmethod
    def encrypt(self, plaintext: str) -> str:
        """Transform plaintext into ciphertext."""

    @abstractmethod
    def decrypt(self, ciphertext: str) -> str:
        """Recover plaintext from ciphertext."""

    def metadata(self) -> dict[str, Any]:
        """Return parameters needed to reconstruct and invert this cipher."""
        return {"algorithm": self.name}
