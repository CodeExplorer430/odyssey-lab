"""Phased, sandbox-confined educational malware behavior simulator."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from odyssey.constants import (
    APP_NAME,
    ENCRYPTED_PAYLOAD_FILE,
    ENCRYPTED_SUFFIX,
    ENCRYPTION_MANIFEST_FILE,
    INFECTED_SUFFIX,
    INFECTION_MANIFEST_FILE,
    INFECTION_MARKER_FILE,
    LOCKED_PREFIX,
    MAX_CONTENT_SCAN_BYTES,
    SIMULATOR_LOG_FILE,
    TEXT_EXTENSIONS,
    VIRUS_SIGNATURE,
)
from odyssey.crypto.base import Cipher
from odyssey.crypto.registry import create_cipher
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger, calculate_sha256, utc_now_iso
from odyssey.models import SimulationConfig, SimulationMode, SimulationReport
from odyssey.safety.sandbox import SandboxGuard, SnapshotManager
from odyssey.simulator._discovery import (
    discover_target_files,
    display_educational_messages,
    load_confined_manifest,
)
from odyssey.simulator.artifacts import (
    format_encrypted_text_file,
    inject_educational_marker,
    seed_sample_files,
    write_encrypted_payload,
    write_infection_marker,
)

ProgressCallback = Callable[[int, str], None]


class OdysseySimulator:
    """Executes bounded, strictly sandboxed educational virus behaviors."""

    def __init__(self, config: SimulationConfig, logger: EventLogger | None = None) -> None:
        self._config = config
        self._cipher: Cipher = create_cipher(
            config.cipher_name,
            shift=config.cipher_shift,
            key=config.cipher_key,
        )
        self._processor = DocumentProcessor(signature=VIRUS_SIGNATURE)
        self._custom_logger = logger is not None
        self._logger = logger or EventLogger("odyssey.simulator")

    @property
    def cipher(self) -> Cipher:
        """Return active classical cipher instance."""
        return self._cipher

    def _encrypt_files(
        self,
        guard: SandboxGuard,
        targets: list[Path],
        report: SimulationReport,
        *,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> list[Path]:
        manifest_path = guard.assert_confined(guard.root / ENCRYPTION_MANIFEST_FILE)
        manifest = load_confined_manifest(guard, manifest_path)

        stem_counts: dict[tuple[Path, str], int] = {}
        for fp in targets:
            key = (fp.parent, fp.stem)
            stem_counts[key] = stem_counts.get(key, 0) + 1

        created_encrypted: list[Path] = []
        total = max(1, len(targets))
        for idx, file_path in enumerate(targets, 1):
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                break
            ext = file_path.suffix.lower()
            try:
                original_size = file_path.stat().st_size
            except OSError as exc:
                report.warnings.append(f"Skipped {file_path.name}: {exc}")
                continue
            if original_size > MAX_CONTENT_SCAN_BYTES:
                msg = f"Skipped {file_path.name}: exceeds {MAX_CONTENT_SCAN_BYTES} B safety cap"
                report.warnings.append(msg)
                self._logger.log(msg, "WARNING")
                continue

            text, error = self._processor.extract_text(file_path)
            if error or text is None:
                msg = f"Skipped {file_path.name}: {error or 'empty text'}"
                report.warnings.append(msg)
                self._logger.log(msg, "WARNING")
                continue

            original_hash = calculate_sha256(file_path)
            encrypted_text = self._cipher.encrypt(text)
            has_stem_collision = stem_counts.get((file_path.parent, file_path.stem), 0) > 1
            base_stem = (
                f"{file_path.stem}_{ext.lstrip('.')}" if has_stem_collision else file_path.stem
            )

            if ext == ".docx" and self._processor.capabilities.docx:
                out_name = f"{base_stem}{ENCRYPTED_SUFFIX}.docx"
                out_path = guard.assert_confined(file_path.parent / out_name)
                ok, err = self._processor.write_encrypted_docx(
                    original_name=file_path.name,
                    encrypted_text=encrypted_text,
                    algorithm=self._cipher.name,
                    output_path=out_path,
                    cipher_metadata=self._cipher.metadata(),
                )
                if not ok:
                    report.warnings.append(f"Failed writing {out_name}: {err}")
                    continue
            else:
                out_name = f"{base_stem}{ENCRYPTED_SUFFIX}.txt"
                out_path = guard.assert_confined(file_path.parent / out_name)
                formatted = format_encrypted_text_file(
                    original_name=file_path.name,
                    original_ext=ext,
                    encrypted_text=encrypted_text,
                    cipher=self._cipher,
                )
                out_path.write_text(formatted, encoding="utf-8")

            replaced_original = False
            if self._config.mode == SimulationMode.REVERSIBLE_REPLACE:
                file_path.unlink()
                replaced_original = True
                self._logger.log(
                    f"Reversibly replaced {file_path.name} -> {out_name} (snapshot preserved)",
                    "CRYPTO",
                )
            else:
                self._logger.log(
                    f"Created non-destructive encrypted copy: {out_name}",
                    "CRYPTO",
                )

            manifest_key = out_path.relative_to(guard.root).as_posix()
            manifest[manifest_key] = {
                "original_filename": file_path.relative_to(guard.root).as_posix(),
                "original_type": ext,
                "encryption_algorithm": self._cipher.name,
                "cipher_metadata": self._cipher.metadata(),
                "encryption_timestamp": utc_now_iso(),
                "file_size_original": original_size,
                "file_size_encrypted": out_path.stat().st_size,
                "original_file_hash": original_hash,
                "virus_signature": VIRUS_SIGNATURE,
                "original_file_deleted": replaced_original,
                "snapshot_id": report.snapshot_id,
            }
            created_encrypted.append(out_path)
            report.files_encrypted += 1
            report.document_types_processed[ext] = report.document_types_processed.get(ext, 0) + 1
            if progress_cb is not None:
                pct = 45 + int((idx / total) * 35)
                progress_cb(pct, f"Encrypting {idx}/{total}: {file_path.name}")

        if manifest or not report.cancelled:
            manifest_path = guard.assert_confined(guard.root / ENCRYPTION_MANIFEST_FILE)
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            report.generated_artifacts.append(ENCRYPTION_MANIFEST_FILE)
        return created_encrypted

    def _create_infected_copies(
        self,
        guard: SandboxGuard,
        targets: list[Path],
        report: SimulationReport,
        *,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        """Create cleanly separated marker-injected copies (never polluting encryption inputs)."""
        if not self._config.infect_text_files:
            return
        manifest_path = guard.assert_confined(guard.root / INFECTION_MANIFEST_FILE)
        manifest = load_confined_manifest(guard, manifest_path)
        total = max(1, len(targets))
        for idx, file_path in enumerate(targets, 1):
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                break
            ext = file_path.suffix.lower()
            if ext not in TEXT_EXTENSIONS or not file_path.exists():
                continue
            try:
                if file_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                    continue
            except OSError:
                continue
            original_text = file_path.read_text(encoding="utf-8", errors="replace")
            infected_name = f"{file_path.stem}{INFECTED_SUFFIX}{ext}"
            infected_path = guard.assert_confined(file_path.parent / infected_name)
            marked = inject_educational_marker(
                original_content=original_text,
                file_extension=ext,
                signature=VIRUS_SIGNATURE,
            )
            infected_path.write_text(marked, encoding="utf-8")
            inf_key = infected_path.relative_to(guard.root).as_posix()
            manifest[inf_key] = {
                "source_filename": file_path.relative_to(guard.root).as_posix(),
                "file_type": ext,
                "infection_timestamp": utc_now_iso(),
                "virus_signature": VIRUS_SIGNATURE,
                "infection_type": "non_destructive_copy_injection",
            }
            report.files_infected += 1
            self._logger.log(f"Created educational marker copy: {infected_name}", "CRYPTO")
            if progress_cb is not None:
                pct = 25 + int((idx / total) * 20)
                progress_cb(pct, f"Marking copy {idx}/{total}: {file_path.name}")

        if manifest:
            manifest_path = guard.assert_confined(guard.root / INFECTION_MANIFEST_FILE)
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            report.generated_artifacts.append(INFECTION_MANIFEST_FILE)

    def _simulate_temporary_locks(
        self,
        guard: SandboxGuard,
        encrypted_files: list[Path],
        report: SimulationReport,
        *,
        cancel_event: threading.Event | None = None,
    ) -> None:
        """Temporarily rename generated encrypted artifacts and guarantee unlock in finally."""
        locked_pairs: list[tuple[Path, Path]] = []
        try:
            for enc_path in encrypted_files:
                if cancel_event is not None and cancel_event.is_set():
                    report.cancelled = True
                    break
                if not enc_path.exists():
                    continue
                locked_path = guard.assert_confined(
                    enc_path.parent / f"{LOCKED_PREFIX}{enc_path.name}"
                )
                os.replace(enc_path, locked_path)
                locked_pairs.append((locked_path, enc_path))
                self._logger.log(f"Temporarily locked: {enc_path.name}", "INFO")

            if locked_pairs and self._config.lock_duration_seconds > 0 and not report.cancelled:
                if cancel_event is not None:
                    if cancel_event.wait(timeout=self._config.lock_duration_seconds):
                        report.cancelled = True
                else:
                    time.sleep(self._config.lock_duration_seconds)
        finally:
            for locked_path, orig_path in locked_pairs:
                if locked_path.exists():
                    try:
                        os.replace(locked_path, orig_path)
                        report.files_locked_and_restored += 1
                        self._logger.log(f"Unlocked: {orig_path.name}", "INFO")
                    except OSError as exc:
                        msg = f"Failed unlocking {locked_path.name}: {exc}"
                        report.warnings.append(msg)
                        self._logger.log(msg, "WARNING")

    def run(
        self,
        guard: SandboxGuard,
        *,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> SimulationReport:
        """Execute all bounded simulation phases inside the verified sandbox."""
        if not self._custom_logger:
            self._logger = EventLogger(
                "odyssey.simulator",
                log_file=guard.assert_confined(guard.root / SIMULATOR_LOG_FILE),
            )
        utc_stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        run_id = f"run_{utc_stamp}_{uuid.uuid4().hex[:6]}"
        started_at = utc_now_iso()
        start_mono = time.monotonic()

        report = SimulationReport(
            run_id=run_id,
            mode=self._config.mode,
            cipher_name=self._cipher.name,
            cipher_params=self._cipher.metadata(),
            target_dir=str(guard.root),
            started_at=started_at,
            completed_at=started_at,
            duration_seconds=0.0,
        )

        self._logger.log(
            f"Starting {APP_NAME} simulation {run_id} (mode={self._config.mode.value}, "
            f"cipher={self._cipher.name})",
            "INFO",
        )
        if progress_cb is not None:
            progress_cb(10, "Discovering eligible sandbox targets...")

        if self._config.seed_samples:
            seeded = seed_sample_files(guard)
            if seeded:
                self._logger.log(f"Seeded {len(seeded)} sample files in sandbox", "INFO")

        targets = discover_target_files(
            guard, recursive=self._config.recursive, logger=self._logger
        )
        report.files_discovered = len(targets)
        if not targets:
            msg = "No supported user files found in sandbox. Use --seed-samples or add test files."
            report.warnings.append(msg)
            self._logger.log(msg, "WARNING")

        if self._config.mode == SimulationMode.REVERSIBLE_REPLACE and targets:
            if progress_cb is not None:
                progress_cb(20, "Capturing SHA-256 pre-run snapshot...")
            eligible_for_snap: list[Path] = []
            for fp in targets:
                try:
                    if fp.stat().st_size <= MAX_CONTENT_SCAN_BYTES:
                        eligible_for_snap.append(fp)
                except OSError:
                    continue
            if eligible_for_snap:
                snapshots = SnapshotManager(guard)
                snapshots.create_snapshot(run_id, eligible_for_snap)
                report.snapshot_id = run_id
                self._logger.log(
                    f"Captured SHA-256 pre-run snapshot '{run_id}' "
                    f"for {len(eligible_for_snap)} files",
                    "INFO",
                )

        self._create_infected_copies(
            guard, targets, report, progress_cb=progress_cb, cancel_event=cancel_event
        )
        encrypted_files = (
            []
            if report.cancelled
            else self._encrypt_files(
                guard, targets, report, progress_cb=progress_cb, cancel_event=cancel_event
            )
        )

        if not report.cancelled:
            if progress_cb is not None:
                progress_cb(85, "Simulating educational messages & temporary locks...")
            display_educational_messages(self._config, self._cipher, report, self._logger)
            self._simulate_temporary_locks(
                guard, encrypted_files, report, cancel_event=cancel_event
            )

        if not report.cancelled:
            if progress_cb is not None:
                progress_cb(94, "Writing forensic payload & infection marker...")
            write_encrypted_payload(guard=guard, cipher=self._cipher, report=report)
            report.generated_artifacts.append(ENCRYPTED_PAYLOAD_FILE)

        report.duration_seconds = time.monotonic() - start_mono
        report.completed_at = utc_now_iso()

        if not report.cancelled:
            write_infection_marker(guard=guard, cipher=self._cipher, report=report)
            report.generated_artifacts.append(INFECTION_MARKER_FILE)
            self._logger.log(
                f"Simulation {run_id} complete: encrypted={report.files_encrypted}, "
                f"infected_copies={report.files_infected}, duration={report.duration_seconds:.2f}s",
                "INFO",
            )
        else:
            self._logger.log(f"Simulation {run_id} cancelled cleanly.", "WARNING")
        return report
