"""Pure helper routines for Odyssey antivirus remediation and marker stripping."""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from odyssey.constants import (
    ENCRYPTED_SUFFIX,
    LEGACY_VIRUS_SIGNATURE,
    LOCKED_PREFIX,
    RECOVERED_SUFFIX,
    SANDBOX_MARKER_FILE,
    VIRUS_SIGNATURE,
)
from odyssey.crypto.base import Cipher
from odyssey.crypto.registry import create_cipher, create_cipher_from_metadata
from odyssey.logging_utils import EventLogger
from odyssey.models import RecoveryReport
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError, SnapshotManager

CIPHER_META_RE = re.compile(r"Cipher-Metadata:\s*(\{.*?\})")
ORIGINAL_FILE_RE = re.compile(r"^Original File:\s*(.+)$", re.MULTILINE)
DIVIDER = "=" * 50

LEGACY_MARKER_SUBSTRINGS: tuple[str, ...] = (
    f"{VIRUS_SIGNATURE} INFECTION START",
    f"{VIRUS_SIGNATURE} INFECTION END",
    f"{LEGACY_VIRUS_SIGNATURE} INFECTION MARKER",
    f"INFECTED BY {LEGACY_VIRUS_SIGNATURE}",
    "Educational Malware Simulation | Timestamp:",
    "Educational Virus Injection",
    "Educational Malware Injection",
    "Educational Malware Simulation",
    "Virus Code Injection",
    "Script Infection",
    "Infection performed for educational cybersecurity research",
    "National Teachers College - Security Analysis Project",
    "NO BACKUP FILE WAS CREATED",
    "NO BACKUP FILE CREATED",
    "Infection Time:",
    "Educational Purpose: Malware Behavior Simulation",
    "Institution: National Teachers College",
    "Educational virus injection completed",
    "Educational Purpose Only - NO BACKUP",
)

ODYSSEY_FOOTER_PREFIXES: tuple[str, ...] = (
    f"<!-- {VIRUS_SIGNATURE}",
    f"<!-- {LEGACY_VIRUS_SIGNATURE}",
    "<!-- Encryption:",
    "<!-- Cipher-Metadata:",
    "<!-- Original:",
    "<!-- Document Type:",
    "<!-- Timestamp:",
)

DOCX_BOILERPLATE_PREFIXES: tuple[str, ...] = (
    "Encrypted Document -",
    "Encrypted Content:",
    "Educational Note:",
    "This document was encrypted",
    "This document has been encrypted",
    "ROT13 is a simple Caesar cipher",
    "This is part of a cybersecurity",
)

_BINARY_EXTS: frozenset[str] = frozenset(
    {".pdf", ".xlsx", ".pptx", ".docx", ".odt", ".ods", ".odp"}
)


def is_odyssey_comment(line: str) -> bool:
    """Return True if a line is an Odyssey HTML footer comment."""
    stripped = line.strip()
    return any(stripped.startswith(prefix) for prefix in ODYSSEY_FOOTER_PREFIXES)


def strip_infection_markers(text: str) -> str:
    """Remove v3 and legacy v2.x Odyssey infection marker lines cleanly."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        if any(token in line for token in LEGACY_MARKER_SUBSTRINGS) or is_odyssey_comment(line):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip("\n")


def resolve_cipher(content: str, manifest_entry: dict[str, Any] | None) -> Cipher:
    """Instantiate the cipher recorded in manifest metadata or embedded footer comments."""
    if manifest_entry:
        meta = manifest_entry.get("cipher_metadata")
        if isinstance(meta, dict):
            return create_cipher_from_metadata(meta)
        if "encryption_algorithm" in manifest_entry:
            return create_cipher(str(manifest_entry["encryption_algorithm"]))
    match = CIPHER_META_RE.search(content)
    if match:
        return create_cipher_from_metadata(json.loads(match.group(1)))
    return create_cipher("rot13")


def is_confined_original_present(directory: Path, current: Path, orig_name: str) -> bool:
    """Check whether a manifest-referenced original file exists inside `directory`."""
    if not orig_name:
        return False
    rel = Path(orig_name)
    if rel.is_absolute() or ".." in rel.parts:
        return False
    for base in (directory, current):
        candidate = (base / rel).resolve()
        if candidate.is_relative_to(directory) and candidate.is_file():
            return True
    return False


def build_recovered_text_path(
    guard: SandboxGuard,
    encrypted_path: Path,
    raw: str,
    info: dict[str, Any] | None,
) -> Path:
    """Compute a confined, collision-safe output path for decrypted text recovery."""
    orig_match = ORIGINAL_FILE_RE.search(raw)
    orig_name = (
        str(info.get("original_filename"))
        if info and info.get("original_filename")
        else (orig_match.group(1).strip() if orig_match else encrypted_path.name)
    )
    orig_stem = Path(orig_name).stem.replace(ENCRYPTED_SUFFIX, "")
    orig_ext = Path(orig_name).suffix.lower() or ".txt"
    out_ext = orig_ext if orig_ext not in _BINARY_EXTS else ".txt"
    enc_base = encrypted_path.stem.replace(ENCRYPTED_SUFFIX, "")
    ext_tag = orig_ext.lstrip(".")
    if orig_ext in _BINARY_EXTS and enc_base.endswith(f"_{ext_tag}"):
        out_stem = enc_base
    else:
        out_stem = orig_stem
    out_path = encrypted_path.parent / f"{out_stem}{RECOVERED_SUFFIX}{out_ext}"
    if out_path.exists() and orig_ext in _BINARY_EXTS and not out_stem.endswith(f"_{ext_tag}"):
        out_path = encrypted_path.parent / f"{orig_stem}_{ext_tag}{RECOVERED_SUFFIX}{out_ext}"
    return guard.assert_confined(out_path)


def load_json_dict(path: Path) -> dict[str, Any]:
    """Load a JSON object file safely, returning `{}` on missing or invalid data."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def unlock_sandbox_files(
    guard: SandboxGuard,
    report: RecoveryReport,
    prune_dirs: Callable[[Path, list[str]], list[str]],
) -> None:
    """Restore any lingering `ODYSSEY_LOCKED_*` files cleanly within `guard`."""
    for dirpath, dirnames, filenames in os.walk(guard.root):
        current = Path(dirpath)
        dirnames[:] = prune_dirs(current, dirnames)
        for name in filenames:
            if not name.startswith(LOCKED_PREFIX):
                continue
            locked_path = current / name
            if locked_path.is_symlink():
                continue
            unlocked_name = name[len(LOCKED_PREFIX) :]
            unlocked_path = current / unlocked_name
            if unlocked_path.is_symlink():
                report.errors.append(f"Refusing to unlock over symlink: {unlocked_name}")
                continue
            try:
                confined_dest = guard.assert_confined(unlocked_path)
                if not confined_dest.exists():
                    os.replace(locked_path, confined_dest)
                    report.locked_files_restored += 1
                else:
                    locked_path.unlink()
            except (OSError, SandboxSecurityError) as exc:
                report.errors.append(f"Failed unlocking {name}: {exc}")


def restore_sandbox_snapshots(
    directory: Path,
    report: RecoveryReport,
    logger: EventLogger,
) -> None:
    """Verify and restore pre-run SHA-256 sandbox snapshots before artifact cleanup."""
    try:
        has_marker = (directory / SANDBOX_MARKER_FILE).is_file()
        guard = SandboxGuard(directory, require_marker=has_marker)
        manager = SnapshotManager(guard)
        snapshots = manager.list_snapshots()
        if not snapshots:
            return
        for snap_id in snapshots:
            expected = manager.snapshot_entry_count(snap_id)
            restored, verified = manager.restore_snapshot(snap_id)
            report.snapshot_files_restored += restored
            report.verified_hashes += verified
            if expected > 0 and restored == expected and verified == expected:
                shutil.rmtree(manager.base_dir / snap_id, ignore_errors=True)
                logger.log(
                    f"Restored {restored} original file(s) from snapshot '{snap_id}' "
                    f"({verified} hash-verified)",
                    "SUCCESS",
                )
            else:
                report.errors.append(
                    f"Snapshot '{snap_id}' integrity mismatch: "
                    f"restored {restored}/{expected}, verified {verified}/{expected} "
                    "(snapshot preserved)"
                )
        if not manager.list_snapshots():
            shutil.rmtree(manager.base_dir, ignore_errors=True)
    except Exception as exc:
        report.errors.append(f"Snapshot restore error: {exc}")
