"""Signature and behavioral indicator database for Odyssey Antivirus."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass

from odyssey.constants import (
    ALL_SIGNATURES,
    ARTIFACT_FILENAMES,
    ENCRYPTED_SUFFIX,
    INFECTED_SUFFIX,
    LEGACY_VIRUS_SIGNATURE,
    LOCKED_PREFIX,
    VIRUS_SIGNATURE,
)


@dataclass(frozen=True)
class SignatureInfo:
    """Metadata describing a known Odyssey signature family."""

    signature: str
    name: str
    family: str
    risk_level: str
    description: str


class SignatureDatabase:
    """Matches filenames, artifacts, infection markers, and payload signatures."""

    def __init__(self) -> None:
        self._signatures: dict[str, SignatureInfo] = {
            VIRUS_SIGNATURE: SignatureInfo(
                signature=VIRUS_SIGNATURE,
                name="Odyssey Security Lab v4",
                family="Odyssey Educational Simulator",
                risk_level="Educational Only",
                description=(
                    "Multi-cipher sandboxed educational simulator "
                    "(Caesar/ROT13/Atbash/Baconian/Substitution/Vigenere)."
                ),
            ),
            LEGACY_VIRUS_SIGNATURE: SignatureInfo(
                signature=LEGACY_VIRUS_SIGNATURE,
                name="Odyssey Virus v2 (Legacy)",
                family="Odyssey Educational Simulator",
                risk_level="Educational Only",
                description="Legacy NTC ROT13 educational simulator signature.",
            ),
        }
        self._encrypted_globs: tuple[str, ...] = (
            f"*{ENCRYPTED_SUFFIX}*",
            f"{LOCKED_PREFIX}*",
        )
        self._infected_globs: tuple[str, ...] = (f"*{INFECTED_SUFFIX}*",)
        self._infection_markers: tuple[str, ...] = (
            f"{VIRUS_SIGNATURE} INFECTION START",
            f"{VIRUS_SIGNATURE} INFECTION END",
            f"{LEGACY_VIRUS_SIGNATURE} INFECTION MARKER",
            f"INFECTED BY {LEGACY_VIRUS_SIGNATURE}",
            "Educational Malware Injection",
            "Virus Code Injection",
            "Script Infection",
        )
        self._content_markers: tuple[str, ...] = (
            *ALL_SIGNATURES,
            "=== ENCRYPTED",
            "Encrypted Document -",
            "Cipher-Metadata:",
        )

    def all_signatures(self) -> tuple[str, ...]:
        """Return all known Odyssey signature strings."""
        return tuple(self._signatures.keys())

    def get_info(self, signature: str) -> SignatureInfo | None:
        """Look up metadata for a signature identifier."""
        return self._signatures.get(signature)

    def is_encrypted_filename(self, filename: str) -> bool:
        """Check whether filename matches an Odyssey encrypted or locked pattern."""
        return any(fnmatch.fnmatch(filename, pat) for pat in self._encrypted_globs)

    def is_infected_filename(self, filename: str) -> bool:
        """Check whether filename matches an Odyssey infected-copy pattern."""
        return any(fnmatch.fnmatch(filename, pat) for pat in self._infected_globs)

    def is_artifact_filename(self, filename: str) -> bool:
        """Check whether filename matches a known Odyssey simulator artifact."""
        return filename in ARTIFACT_FILENAMES

    def find_infection_markers(self, content: str) -> tuple[str, ...]:
        """Return all infection marker strings found in file content."""
        return tuple(marker for marker in self._infection_markers if marker in content)

    def find_content_signatures(self, content: str) -> tuple[str, ...]:
        """Return all Odyssey signature/header markers found in content."""
        return tuple(sig for sig in self._content_markers if sig in content)
