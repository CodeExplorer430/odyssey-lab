"""Order-safe antivirus remediation, decryption, disinfection, and snapshot recovery."""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.constants import (
    ARTIFACT_FILENAMES,
    DEFAULT_QUARANTINE_DIR,
    ENCRYPTED_SUFFIX,
    ENCRYPTION_MANIFEST_FILE,
    INFECTED_SUFFIX,
    INFECTION_MANIFEST_FILE,
    LEGACY_VIRUS_SIGNATURE,
    LOCKED_PREFIX,
    RECOVERED_SUFFIX,
    SANDBOX_MARKER_FILE,
    SNAPSHOT_DIR_NAME,
    VIRUS_SIGNATURE,
)
from odyssey.crypto.base import Cipher
from odyssey.crypto.registry import create_cipher, create_cipher_from_metadata
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger
from odyssey.models import RecoveryReport
from odyssey.safety.sandbox import SandboxGuard, SnapshotManager

_CIPHER_META_RE = re.compile(r"Cipher-Metadata:\s*(\{.*?\})")
_ORIGINAL_FILE_RE = re.compile(r"^Original File:\s*(.+)$", re.MULTILINE)
_DIVIDER = "=" * 50

_LEGACY_MARKER_SUBSTRINGS: tuple[str, ...] = (
    f"{VIRUS_SIGNATURE} INFECTION START",
    f"{VIRUS_SIGNATURE} INFECTION END",
    f"{LEGACY_VIRUS_SIGNATURE} INFECTION MARKER",
    f"INFECTED BY {LEGACY_VIRUS_SIGNATURE}",
    "Educational Malware Simulation | Timestamp:",
    "Educational Virus Injection",
    "Educational Malware Injection",
    "Educational Malware Simulation",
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


def strip_infection_markers(text: str) -> str:
    """Remove v3 and legacy v2.x Odyssey infection marker lines cleanly."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if any(token in line for token in _LEGACY_MARKER_SUBSTRINGS):
            continue
        if (
            (stripped.startswith("<!--") and "ODYSSEY" in stripped)
            or (stripped.startswith("#") and "ODYSSEY" in stripped)
            or (stripped.startswith("/*") and "ODYSSEY" in stripped)
            or (stripped.startswith("//") and "ODYSSEY" in stripped)
        ):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip("\n")


class AntivirusRemediator:
    """Performs ordered recovery, decryption, disinfection, and artifact cleanup."""

    def __init__(
        self,
        quarantine: QuarantineManager | None = None,
        logger: EventLogger | None = None,
    ) -> None:
        self._quarantine = quarantine or QuarantineManager(Path(DEFAULT_QUARANTINE_DIR))
        self._logger = logger or EventLogger("odyssey.remediation")
        self._documents = DocumentProcessor()

    def recover(
        self,
        target_dir: Path,
        *,
        restore_snapshot: bool = True,
        remove_artifacts: bool = True,
        quarantine_threats: bool = False,
    ) -> RecoveryReport:
        """Execute full order-safe recovery on target_dir."""
        resolved_dir = target_dir.resolve()
        report = RecoveryReport(target_dir=str(resolved_dir))
        start_mono = time.monotonic()

        if not resolved_dir.is_dir():
            report.errors.append(f"Target directory does not exist: {resolved_dir}")
            return report

        # Step 1: Unlock any lingering ODYSSEY_LOCKED_* files
        self._unlock_files(resolved_dir, report)

        # Step 2: Restore byte-identical snapshot first if available (for reversible-replace)
        if restore_snapshot and (resolved_dir / SNAPSHOT_DIR_NAME).is_dir():
            self._restore_snapshot(resolved_dir, report)

        # Step 3: Decrypt/recover encrypted files (manifest-guided + orphan fallback)
        manifest_entries = self._load_encryption_manifest(resolved_dir)
        self._process_encrypted_files(
            resolved_dir,
            manifest_entries,
            report,
            quarantine_threats=quarantine_threats,
        )

        # Step 4: Remove infected copies and disinfect any in-place infected files
        self._process_infected_files(
            resolved_dir,
            report,
            quarantine_threats=quarantine_threats,
        )

        # Step 5: Remove simulator artifacts (manifests, markers, payloads, logs)
        if remove_artifacts:
            self._cleanup_artifacts(resolved_dir, report)

        report.duration_seconds = time.monotonic() - start_mono
        self._logger.log(
            f"Recovery complete in {report.duration_seconds:.2f}s: "
            f"decrypted={report.files_decrypted}, disinfected={report.files_disinfected}, "
            f"snapshot_restored={report.snapshot_files_restored}, "
            f"artifacts_removed={report.artifacts_removed}",
            "SUCCESS",
        )
        return report

    def _unlock_files(self, directory: Path, report: RecoveryReport) -> None:
        for dirpath, dirnames, filenames in os.walk(directory):
            dirnames[:] = [d for d in dirnames if d != SNAPSHOT_DIR_NAME]
            current = Path(dirpath)
            for name in filenames:
                if not name.startswith(LOCKED_PREFIX):
                    continue
                locked_path = current / name
                unlocked_name = name[len(LOCKED_PREFIX) :]
                unlocked_path = current / unlocked_name
                try:
                    if not unlocked_path.exists():
                        locked_path.rename(unlocked_path)
                        report.locked_files_restored += 1
                    else:
                        locked_path.unlink()
                except OSError as exc:
                    report.errors.append(f"Failed unlocking {name}: {exc}")

    def _restore_snapshot(self, directory: Path, report: RecoveryReport) -> None:
        try:
            has_marker = (directory / SANDBOX_MARKER_FILE).is_file()
            guard = SandboxGuard(directory, require_marker=has_marker)
            manager = SnapshotManager(guard)
            restored, verified = manager.restore_snapshot()
            report.snapshot_files_restored += restored
            report.verified_hashes += verified
            if restored > 0:
                shutil.rmtree(manager.base_dir, ignore_errors=True)
                self._logger.log(
                    f"Restored {restored} original file(s) from snapshot "
                    f"({verified} hash-verified)",
                    "SUCCESS",
                )
        except Exception as exc:
            report.errors.append(f"Snapshot restore error: {exc}")

    def _load_encryption_manifest(self, directory: Path) -> dict[str, dict[str, Any]]:
        manifest_path = directory / ENCRYPTION_MANIFEST_FILE
        if not manifest_path.is_file():
            return {}
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except (OSError, ValueError):
            return {}

    def _resolve_cipher(self, content: str, manifest_entry: dict[str, Any] | None) -> Cipher:
        if manifest_entry:
            meta = manifest_entry.get("cipher_metadata")
            if isinstance(meta, dict):
                return create_cipher_from_metadata(meta)
            if "encryption_algorithm" in manifest_entry:
                return create_cipher(str(manifest_entry["encryption_algorithm"]))
        match = _CIPHER_META_RE.search(content)
        if match:
            return create_cipher_from_metadata(json.loads(match.group(1)))
        return create_cipher("rot13")

    def _process_encrypted_files(
        self,
        directory: Path,
        manifest: dict[str, dict[str, Any]],
        report: RecoveryReport,
        *,
        quarantine_threats: bool,
    ) -> None:
        for dirpath, dirnames, filenames in os.walk(directory):
            dirnames[:] = [d for d in sorted(dirnames) if d != SNAPSHOT_DIR_NAME]
            current = Path(dirpath)
            for fname in sorted(filenames):
                if ENCRYPTED_SUFFIX not in fname:
                    continue
                entry = current / fname
                rel_key = entry.relative_to(directory).as_posix()
                info = manifest.get(rel_key) or manifest.get(entry.name)
                orig_name = str(info.get("original_filename", "")) if info else ""

                # Original is already intact or restored from snapshot; dispose of encrypted copy
                original_exists = bool(orig_name) and (
                    (directory / orig_name).is_file() or (current / orig_name).is_file()
                )
                if not original_exists:
                    if entry.suffix.lower() == ".docx":
                        self._recover_docx(entry, info, report)
                    else:
                        self._recover_text(entry, info, report)

                self._dispose_threat(
                    entry, "Odyssey encrypted artifact", report, quarantine_threats
                )

    def _recover_docx(
        self,
        encrypted_path: Path,
        info: dict[str, Any] | None,
        report: RecoveryReport,
    ) -> None:
        text, err = self._documents.extract_text(encrypted_path)
        if err or text is None:
            report.errors.append(f"DOCX recovery failed for {encrypted_path.name}: {err}")
            return

        cipher = self._resolve_cipher(text, info)
        body_lines = [
            line
            for line in text.splitlines()
            if not (
                line.strip().startswith("<!--")
                or line.startswith("Encrypted Document -")
                or line.startswith("Encrypted Content:")
                or line.startswith("Educational Note:")
                or line.startswith("This document was encrypted")
                or line.startswith("This document has been encrypted")
                or line.startswith("ROT13 is a simple Caesar cipher")
                or line.startswith("This is part of a cybersecurity")
            )
        ]
        decrypted = strip_infection_markers(cipher.decrypt("\n".join(body_lines)))
        stem = encrypted_path.stem.replace(ENCRYPTED_SUFFIX, "")
        out_path = encrypted_path.parent / f"{stem}{RECOVERED_SUFFIX}.docx"
        ok, write_err = self._documents.write_recovered_docx(
            source_name=encrypted_path.name,
            decrypted_text=decrypted,
            output_path=out_path,
        )
        if ok:
            report.word_docs_recovered += 1
            report.files_decrypted += 1
        else:
            report.errors.append(f"DOCX write failed for {out_path.name}: {write_err}")

    def _recover_text(
        self,
        encrypted_path: Path,
        info: dict[str, Any] | None,
        report: RecoveryReport,
    ) -> None:
        try:
            raw = encrypted_path.read_text(encoding="utf-8", errors="replace")
            cipher = self._resolve_cipher(raw, info)
            lines = raw.splitlines()
            start_idx = 0
            for idx, line in enumerate(lines):
                if _DIVIDER in line:
                    start_idx = idx + 1
                    break

            body = [line for line in lines[start_idx:] if not line.strip().startswith("<!--")]
            decrypted = strip_infection_markers(cipher.decrypt("\n".join(body).strip()))

            # Determine clean output filename preserving original extension where safe
            orig_match = _ORIGINAL_FILE_RE.search(raw)
            orig_name = (
                str(info.get("original_filename"))
                if info and info.get("original_filename")
                else (orig_match.group(1).strip() if orig_match else encrypted_path.name)
            )
            orig_stem = Path(orig_name).stem.replace(ENCRYPTED_SUFFIX, "")
            orig_ext = Path(orig_name).suffix.lower() or ".txt"
            # Binary Office/PDF/OpenDocument extracted text is recovered as .txt safely
            binary_exts = {".pdf", ".xlsx", ".pptx", ".docx", ".odt", ".ods", ".odp"}
            out_ext = orig_ext if orig_ext not in binary_exts else ".txt"
            out_path = encrypted_path.parent / f"{orig_stem}{RECOVERED_SUFFIX}{out_ext}"
            out_path.write_text(f"{decrypted}\n", encoding="utf-8")
            report.files_decrypted += 1
        except Exception as exc:
            report.errors.append(f"Text decryption failed for {encrypted_path.name}: {exc}")

    def _process_infected_files(
        self,
        directory: Path,
        report: RecoveryReport,
        *,
        quarantine_threats: bool,
    ) -> None:
        manifest_path = directory / INFECTION_MANIFEST_FILE
        manifest_files: set[str] = set()
        if manifest_path.is_file():
            try:
                data = json.loads(manifest_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    manifest_files.update(data.keys())
            except (OSError, ValueError):
                pass

        for dirpath, dirnames, filenames in os.walk(directory):
            dirnames[:] = [d for d in sorted(dirnames) if d != SNAPSHOT_DIR_NAME]
            current = Path(dirpath)
            for fname in sorted(filenames):
                entry = current / fname
                if INFECTED_SUFFIX in fname:
                    self._dispose_threat(entry, "Odyssey infected copy", report, quarantine_threats)
                    report.files_disinfected += 1
                    continue
                if fname in ARTIFACT_FILENAMES or fname == SANDBOX_MARKER_FILE:
                    continue
                if entry.suffix.lower() in {
                    ".docx",
                    ".pdf",
                    ".xlsx",
                    ".pptx",
                    ".odt",
                    ".ods",
                    ".odp",
                }:
                    continue
                try:
                    content = entry.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                rel_key = entry.relative_to(directory).as_posix()
                has_marker = any(tok in content for tok in _LEGACY_MARKER_SUBSTRINGS)
                if has_marker or fname in manifest_files or rel_key in manifest_files:
                    cleaned = strip_infection_markers(content)
                    entry.write_text(f"{cleaned}\n", encoding="utf-8")
                    report.files_disinfected += 1

    def _cleanup_artifacts(self, directory: Path, report: RecoveryReport) -> None:
        for name in sorted(ARTIFACT_FILENAMES):
            path = directory / name
            if path.is_file():
                try:
                    path.unlink()
                    report.artifacts_removed += 1
                except OSError as exc:
                    report.errors.append(f"Failed removing artifact {name}: {exc}")

    def _dispose_threat(
        self,
        file_path: Path,
        reason: str,
        report: RecoveryReport,
        quarantine_threats: bool,
    ) -> None:
        try:
            if quarantine_threats:
                self._quarantine.quarantine_file(file_path, reason=reason)
                report.files_quarantined += 1
            elif file_path.exists():
                file_path.unlink()
        except OSError as exc:
            report.errors.append(f"Failed disposing {file_path.name}: {exc}")
