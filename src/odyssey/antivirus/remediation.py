"""Order-safe antivirus remediation, decryption, disinfection, and snapshot recovery."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from odyssey.antivirus._recovery_helpers import (
    DIVIDER,
    DOCX_BOILERPLATE_PREFIXES,
    LEGACY_MARKER_SUBSTRINGS,
    build_recovered_text_path,
    is_confined_original_present,
    is_odyssey_comment,
    load_json_dict,
    resolve_cipher,
    restore_sandbox_snapshots,
    strip_infection_markers,
    unlock_sandbox_files,
)
from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.constants import (
    ARTIFACT_FILENAMES,
    DEFAULT_QUARANTINE_DIR,
    ENCRYPTED_SUFFIX,
    ENCRYPTION_MANIFEST_FILE,
    INFECTED_SUFFIX,
    INFECTION_MANIFEST_FILE,
    MAX_CONTENT_SCAN_BYTES,
    RECOVERED_SUFFIX,
    SANDBOX_MARKER_FILE,
    SNAPSHOT_DIR_NAME,
    TEXT_EXTENSIONS,
)
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger
from odyssey.models import RecoveryReport
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError

__all__ = ["AntivirusRemediator", "strip_infection_markers"]

ProgressCallback = Callable[[int, str], None]


@dataclass
class _SandboxBuckets:
    encrypted: list[Path] = field(default_factory=list)
    infected_copies: list[Path] = field(default_factory=list)
    text_candidates: list[Path] = field(default_factory=list)
    artifacts: list[Path] = field(default_factory=list)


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
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> RecoveryReport:
        """Execute full order-safe recovery on target_dir."""
        resolved_dir = target_dir.resolve()
        report = RecoveryReport(target_dir=str(resolved_dir))
        start_mono = time.monotonic()

        try:
            guard = SandboxGuard(target_dir, require_marker=False)
        except SandboxSecurityError as exc:
            report.errors.append(str(exc))
            return report
        resolved_dir = guard.root
        report.target_dir = str(resolved_dir)

        # Step 1: Unlock lingering ODYSSEY_LOCKED_* files (always runs for safety)
        if progress_cb is not None:
            progress_cb(10, "Unlocking temporary lock artifacts...")
        unlock_sandbox_files(guard, report, self._prune_dirs)

        # Step 2: Restore byte-identical snapshot first if available
        if restore_snapshot and (resolved_dir / SNAPSHOT_DIR_NAME).is_dir():
            if progress_cb is not None:
                progress_cb(25, "Verifying & restoring SHA-256 snapshot...")
            restore_sandbox_snapshots(resolved_dir, report, self._logger)

        if cancel_event is not None and cancel_event.is_set():
            report.cancelled = True
            report.duration_seconds = time.monotonic() - start_mono
            self._logger.log("Recovery cancelled after safe snapshot stage.", "WARNING")
            return report

        # Single walk classifying encrypted, infected, text-disinfect, and artifact files
        if progress_cb is not None:
            progress_cb(40, "Classifying sandbox artifacts...")
        manifest_entries = load_json_dict(resolved_dir / ENCRYPTION_MANIFEST_FILE)
        infection_manifest = set(load_json_dict(resolved_dir / INFECTION_MANIFEST_FILE))
        buckets = self._classify_sandbox_files(resolved_dir)

        # Step 3: Decrypt/recover encrypted files
        self._process_encrypted_files(
            guard,
            buckets.encrypted,
            manifest_entries,
            report,
            quarantine_threats=quarantine_threats,
            progress_cb=progress_cb,
            cancel_event=cancel_event,
        )

        # Step 4: Remove infected copies and disinfect in-place infected text files
        if not report.cancelled:
            self._process_infected_files(
                resolved_dir,
                buckets.infected_copies,
                buckets.text_candidates,
                infection_manifest,
                report,
                quarantine_threats=quarantine_threats,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )

        # Step 5: Remove simulator artifacts (manifests, markers, payloads, logs)
        if remove_artifacts and not report.cancelled:
            if progress_cb is not None:
                progress_cb(90, "Cleaning simulator artifacts...")
            self._cleanup_artifacts(buckets.artifacts, report, cancel_event=cancel_event)

        report.duration_seconds = time.monotonic() - start_mono
        if not report.cancelled:
            self._logger.log(
                f"Recovery complete in {report.duration_seconds:.2f}s: "
                f"decrypted={report.files_decrypted}, disinfected={report.files_disinfected}, "
                f"snapshot_restored={report.snapshot_files_restored}, "
                f"artifacts_removed={report.artifacts_removed}",
                "SUCCESS",
            )
        return report

    def _prune_dirs(self, current: Path, dirnames: list[str]) -> list[str]:
        q_dir = self._quarantine.quarantine_dir
        return [
            d
            for d in sorted(dirnames)
            if d != SNAPSHOT_DIR_NAME
            and not (current / d).is_symlink()
            and (current / d).resolve() != q_dir
        ]

    def _classify_sandbox_files(self, directory: Path) -> _SandboxBuckets:
        buckets = _SandboxBuckets()
        for dirpath, dirnames, filenames in os.walk(directory):
            current = Path(dirpath)
            dirnames[:] = self._prune_dirs(current, dirnames)
            for fname in sorted(filenames):
                entry = current / fname
                if entry.is_symlink():
                    continue
                if ENCRYPTED_SUFFIX in fname:
                    buckets.encrypted.append(entry)
                elif INFECTED_SUFFIX in fname:
                    buckets.infected_copies.append(entry)
                elif fname in ARTIFACT_FILENAMES:
                    buckets.artifacts.append(entry)
                elif fname != SANDBOX_MARKER_FILE and entry.suffix.lower() in TEXT_EXTENSIONS:
                    buckets.text_candidates.append(entry)
        return buckets

    def _process_encrypted_files(
        self,
        guard: SandboxGuard,
        entries: list[Path],
        manifest: dict[str, Any],
        report: RecoveryReport,
        *,
        quarantine_threats: bool,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        directory = guard.root
        total = max(1, len(entries))
        for idx, entry in enumerate(entries, 1):
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                return
            rel_key = entry.relative_to(directory).as_posix()
            raw_info = manifest.get(rel_key) or manifest.get(entry.name)
            info = raw_info if isinstance(raw_info, dict) else None
            orig_name = str(info.get("original_filename", "")) if info else ""

            original_exists = is_confined_original_present(directory, entry.parent, orig_name)
            recovered_ok = True
            if not original_exists:
                if entry.suffix.lower() == ".docx":
                    recovered_ok = self._recover_docx(guard, entry, info, report)
                else:
                    recovered_ok = self._recover_text(guard, entry, info, report)

            if original_exists or recovered_ok:
                self._dispose_threat(
                    entry, "Odyssey encrypted artifact", report, quarantine_threats
                )
            if progress_cb is not None:
                pct = 45 + int((idx / total) * 25)
                progress_cb(pct, f"Recovering encrypted file {idx}/{total}: {entry.name}")

    def _recover_docx(
        self,
        guard: SandboxGuard,
        encrypted_path: Path,
        info: dict[str, Any] | None,
        report: RecoveryReport,
    ) -> bool:
        try:
            if encrypted_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                report.errors.append(f"Encrypted DOCX exceeds size cap: {encrypted_path.name}")
                return False
            text, err = self._documents.extract_text(encrypted_path)
            if err or text is None:
                report.errors.append(f"DOCX recovery failed for {encrypted_path.name}: {err}")
                return False

            cipher = resolve_cipher(text, info)
            body_lines = [
                line
                for line in text.splitlines()
                if not (is_odyssey_comment(line) or line.startswith(DOCX_BOILERPLATE_PREFIXES))
            ]
            decrypted = strip_infection_markers(cipher.decrypt("\n".join(body_lines)))
            stem = encrypted_path.stem.replace(ENCRYPTED_SUFFIX, "")
            out_path = guard.assert_confined(
                encrypted_path.parent / f"{stem}{RECOVERED_SUFFIX}.docx"
            )
            ok, write_err = self._documents.write_recovered_docx(
                source_name=encrypted_path.name,
                decrypted_text=decrypted,
                output_path=out_path,
            )
            if ok:
                report.word_docs_recovered += 1
                report.files_decrypted += 1
                return True
            report.errors.append(f"DOCX write failed for {out_path.name}: {write_err}")
            return False
        except Exception as exc:
            report.errors.append(f"DOCX decryption failed for {encrypted_path.name}: {exc}")
            return False

    def _recover_text(
        self,
        guard: SandboxGuard,
        encrypted_path: Path,
        info: dict[str, Any] | None,
        report: RecoveryReport,
    ) -> bool:
        try:
            if encrypted_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                report.errors.append(f"Encrypted file exceeds size cap: {encrypted_path.name}")
                return False
            raw = encrypted_path.read_text(encoding="utf-8", errors="replace")
            cipher = resolve_cipher(raw, info)
            lines = raw.splitlines()
            start_idx = 0
            for idx, line in enumerate(lines):
                if DIVIDER in line:
                    start_idx = idx + 1
                    break

            body = [line for line in lines[start_idx:] if not is_odyssey_comment(line)]
            while body and body[-1] == "":
                body.pop()
            decrypted = strip_infection_markers(cipher.decrypt("\n".join(body)))
            out_path = build_recovered_text_path(guard, encrypted_path, raw, info)
            out_path.write_text(f"{decrypted}\n", encoding="utf-8")
            report.files_decrypted += 1
            return True
        except Exception as exc:
            report.errors.append(f"Text decryption failed for {encrypted_path.name}: {exc}")
            return False

    def _process_infected_files(
        self,
        directory: Path,
        infected_copies: list[Path],
        text_candidates: list[Path],
        manifest_files: set[str],
        report: RecoveryReport,
        *,
        quarantine_threats: bool,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        if progress_cb is not None:
            progress_cb(72, "Disinfecting marked files & infected copies...")
        for entry in infected_copies:
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                return
            if self._dispose_threat(entry, "Odyssey infected copy", report, quarantine_threats):
                report.files_disinfected += 1

        for entry in text_candidates:
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                return
            try:
                if entry.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                    continue
                content = entry.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel_key = entry.relative_to(directory).as_posix()
            has_marker = any(tok in content for tok in LEGACY_MARKER_SUBSTRINGS)
            if has_marker or entry.name in manifest_files or rel_key in manifest_files:
                cleaned = strip_infection_markers(content)
                try:
                    entry.write_text(f"{cleaned}\n", encoding="utf-8")
                    report.files_disinfected += 1
                except OSError as exc:
                    report.errors.append(f"Failed disinfecting {entry.name}: {exc}")

    def _cleanup_artifacts(
        self,
        artifacts: list[Path],
        report: RecoveryReport,
        *,
        cancel_event: threading.Event | None = None,
    ) -> None:
        for path in artifacts:
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                return
            if path.is_symlink() or not path.is_file():
                continue
            try:
                path.unlink()
                report.artifacts_removed += 1
            except OSError as exc:
                report.errors.append(f"Failed removing artifact {path.name}: {exc}")

    def _dispose_threat(
        self,
        file_path: Path,
        reason: str,
        report: RecoveryReport,
        quarantine_threats: bool,
    ) -> bool:
        try:
            if quarantine_threats:
                self._quarantine.quarantine_file(file_path, reason=reason)
                report.files_quarantined += 1
                return True
            if file_path.exists():
                file_path.unlink()
                return True
            return False
        except (OSError, ValueError) as exc:
            report.errors.append(f"Failed disposing {file_path.name}: {exc}")
            return False
