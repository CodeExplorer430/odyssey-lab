"""Shared scanner helpers: root deduplication, marker parsing, and payload decryption."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from odyssey.constants import (
    ENCRYPTED_PAYLOAD_FILE,
    INFECTION_MARKER_FILE,
    MAX_CONTENT_SCAN_BYTES,
)
from odyssey.crypto.registry import create_cipher, create_cipher_from_metadata
from odyssey.logging_utils import EventLogger

CIPHER_META_RE = re.compile(r"Cipher-Metadata:\s*(\{.*?\})")

CODE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".js",
        ".ts",
        ".jsx",
        ".tsx",
        ".css",
        ".html",
        ".htm",
        ".xml",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
        ".sql",
        ".sh",
        ".bat",
        ".ps1",
        ".c",
        ".cpp",
        ".cs",
        ".h",
        ".java",
        ".go",
        ".rs",
        ".rb",
        ".php",
    }
)


def deduplicate_roots(directories: list[Path]) -> list[Path]:
    """Resolve directories and eliminate overlapping child paths."""
    resolved = sorted({d.resolve() for d in directories if d.exists() and d.is_dir()})
    unique: list[Path] = []
    for candidate in resolved:
        if any(candidate.is_relative_to(existing) for existing in unique):
            continue
        unique.append(candidate)
    return unique


def parse_infection_marker(directory: Path, logger: EventLogger) -> dict[str, Any] | None:
    """Parse `.odyssey_infection_marker` JSON metadata if present."""
    marker_path = directory / INFECTION_MARKER_FILE
    if not marker_path.is_file():
        return None
    try:
        if marker_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
            return None
        data = json.loads(marker_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        logger.log(f"Analyzed infection marker in {directory.name}", "DETECTION")
        return data
    except (OSError, ValueError) as exc:
        logger.log(f"Failed parsing infection marker: {exc}", "WARNING")
        return None


def decrypt_encrypted_payload(directory: Path, logger: EventLogger) -> dict[str, Any] | None:
    """Decrypt and parse `odyssey_encrypted_payload.dat` across all supported ciphers."""
    payload_path = directory / ENCRYPTED_PAYLOAD_FILE
    if not payload_path.is_file():
        return None
    try:
        if payload_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
            return None
        raw = payload_path.read_text(encoding="utf-8", errors="replace")
        meta_match = CIPHER_META_RE.search(raw)
        if meta_match:
            cipher = create_cipher_from_metadata(json.loads(meta_match.group(1)))
        else:
            cipher = create_cipher("rot13")

        body_lines = [line for line in raw.splitlines() if not line.strip().startswith("<!--")]
        decrypted = cipher.decrypt("\n".join(body_lines).strip())
        parsed = json.loads(decrypted)
        if not isinstance(parsed, dict):
            return None
        logger.log(
            f"Decrypted payload using {cipher.name.upper()} in {directory.name}",
            "CRYPTO",
        )
        return parsed
    except Exception as exc:
        logger.log(f"Failed decrypting payload: {exc}", "WARNING")
        return None
