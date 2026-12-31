"""Phased, sandbox-confined educational malware behavior simulator."""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from odyssey.constants import (
    APP_NAME,
    ARTIFACT_FILENAMES,
    EDUCATIONAL_MESSAGES,
    ENCRYPTED_PAYLOAD_FILE,
    ENCRYPTED_SUFFIX,
    ENCRYPTION_MANIFEST_FILE,
    INFECTED_SUFFIX,
    INFECTION_MANIFEST_FILE,
    INFECTION_MARKER_FILE,
    LOCKED_PREFIX,
    MAX_CONTENT_SCAN_BYTES,
    RECOVERED_SUFFIX,
    SANDBOX_MARKER_FILE,
    SIMULATOR_LOG_FILE,
    SNAPSHOT_DIR_NAME,
    SUPPORTED_EXTENSIONS,
    TEXT_EXTENSIONS,
    VIRUS_SIGNATURE,
)
from odyssey.crypto.base import Cipher
from odyssey.crypto.registry import create_cipher
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger, calculate_sha256, utc_now_iso
from odyssey.models import SimulationConfig, SimulationMode, SimulationReport
from odyssey.safety.sandbox import SandboxGuard, SnapshotManager
from odyssey.simulator.artifacts import (
    format_encrypted_text_file,
    inject_educational_marker,
    seed_sample_files,
    write_encrypted_payload,
    write_infection_marker,
)


def _is_generated_name(name: str) -> bool:
    return (
        name.startswith(".")
        or name.startswith(LOCKED_PREFIX)
        or name in ARTIFACT_FILENAMES
        or ENCRYPTED_SUFFIX in name
        or INFECTED_SUFFIX in name
        or RECOVERED_SUFFIX in name
    )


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

    def _discover_target_files(self, guard: SandboxGuard) -> list[Path]:
        """Find eligible non-symlink user files inside the sandbox."""
        targets: list[Path] = []
        if not self._config.recursive:
            for entry in sorted(guard.root.iterdir()):
                if entry.name in {SANDBOX_MARKER_FILE, SNAPSHOT_DIR_NAME}:
                    continue
                if entry.is_symlink():
                    self._logger.log(f"Skipping symlink for safety: {entry.name}", "WARNING")
                    continue
                if not entry.is_file() or _is_generated_name(entry.name):
                    continue
                if entry.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue
                targets.append(guard.assert_confined(entry))
            return targets

        for dirpath, dirnames, filenames in os.walk(guard.root):
            current = Path(dirpath)
            safe_dirs: list[str] = []
            for dname in sorted(dirnames):
                child_dir = current / dname
                if dname == SNAPSHOT_DIR_NAME or dname.startswith("."):
                    continue
                if child_dir.is_symlink():
                    self._logger.log(f"Skipping symlink dir for safety: {dname}", "WARNING")
                    continue
                guard.assert_confined(child_dir)
                safe_dirs.append(dname)
            dirnames[:] = safe_dirs

            for fname in sorted(filenames):
                if fname == SANDBOX_MARKER_FILE or _is_generated_name(fname):
                    continue
                fpath = current / fname
                if fpath.is_symlink():
                    self._logger.log(f"Skipping symlink for safety: {fname}", "WARNING")
                    continue
                if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue
                targets.append(guard.assert_confined(fpath))
        return targets

    @staticmethod
    def _load_confined_manifest(guard: SandboxGuard, manifest_path: Path) -> dict[str, Any]:
        if not manifest_path.is_file():
            return {}
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(existing, dict):
            return {}
        cleaned: dict[str, Any] = {}
        for k, v in existing.items():
            if not isinstance(k, str):
                continue
            rel = Path(k)
            if rel.is_absolute() or ".." in rel.parts:
                continue
            candidate = (guard.root / rel).resolve()
            if candidate.is_relative_to(guard.root) and candidate.is_file():
                cleaned[k] = v
        return cleaned

    def _encrypt_files(
        self,
        guard: SandboxGuard,
        targets: list[Path],
        report: SimulationReport,
    ) -> list[Path]:
        manifest_path = guard.assert_confined(guard.root / ENCRYPTION_MANIFEST_FILE)
        manifest = self._load_confined_manifest(guard, manifest_path)

        # Detect same-stem collisions within the same directory (e.g. notes.txt & notes.md)
        stem_counts: dict[tuple[Path, str], int] = {}
        for fp in targets:
            key = (fp.parent, fp.stem)
            stem_counts[key] = stem_counts.get(key, 0) + 1

        created_encrypted: list[Path] = []
        for file_path in targets:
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
                # Snapshot was already verified before entering this phase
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

        manifest_path = guard.assert_confined(guard.root / ENCRYPTION_MANIFEST_FILE)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        report.generated_artifacts.append(ENCRYPTION_MANIFEST_FILE)
        return created_encrypted

    def _create_infected_copies(
        self,
        guard: SandboxGuard,
        targets: list[Path],
        report: SimulationReport,
    ) -> None:
        """Create cleanly separated marker-injected copies (never polluting encryption inputs)."""
        if not self._config.infect_text_files:
            return
        manifest_path = guard.assert_confined(guard.root / INFECTION_MANIFEST_FILE)
        manifest = self._load_confined_manifest(guard, manifest_path)
        for file_path in targets:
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

        if manifest:
            manifest_path = guard.assert_confined(guard.root / INFECTION_MANIFEST_FILE)
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            report.generated_artifacts.append(INFECTION_MANIFEST_FILE)

    def _simulate_temporary_locks(
        self,
        guard: SandboxGuard,
        encrypted_files: list[Path],
        report: SimulationReport,
    ) -> None:
        """Temporarily rename generated encrypted artifacts and guarantee unlock in finally."""
        locked_pairs: list[tuple[Path, Path]] = []
        try:
            for enc_path in encrypted_files:
                if not enc_path.exists():
                    continue
                locked_path = guard.assert_confined(
                    enc_path.parent / f"{LOCKED_PREFIX}{enc_path.name}"
                )
                os.replace(enc_path, locked_path)
                locked_pairs.append((locked_path, enc_path))
                self._logger.log(f"Temporarily locked: {enc_path.name}", "INFO")

            if locked_pairs and self._config.lock_duration_seconds > 0:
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

    def _display_educational_messages(self, report: SimulationReport) -> None:
        """Display bounded educational popup loop (or headless console messages)."""
        count = max(0, min(self._config.max_popups, len(EDUCATIONAL_MESSAGES)))
        messages = EDUCATIONAL_MESSAGES[:count]
        if not messages:
            return

        can_tk = self._config.show_popups and not (
            sys.platform.startswith("linux")
            and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
        )
        if can_tk:
            try:
                import tkinter as tk
                from tkinter import messagebox

                root = tk.Tk()
                root.withdraw()
                try:
                    for idx, plain in enumerate(messages, 1):
                        enc = self._cipher.encrypt(plain)
                        body = (
                            f"{APP_NAME} — Educational Message {idx}/{len(messages)}\n\n"
                            f"Cipher ({self._cipher.name.upper()}):\n{enc}\n\n"
                            f"Decrypted:\n{plain}\n\n"
                            f"Mode: {self._config.mode.value}"
                        )
                        messagebox.showinfo(f"{APP_NAME} ({idx}/{len(messages)})", body)
                        report.messages_displayed += 1
                finally:
                    root.destroy()
                return
            except Exception as exc:
                self._logger.log(f"GUI popup fallback to log: {exc}", "WARNING")

        for idx, plain in enumerate(messages, 1):
            enc = self._cipher.encrypt(plain)
            self._logger.log(
                f"Educational Message {idx}/{len(messages)} [{self._cipher.name}]: "
                f"{enc[:60]} -> {plain}",
                "INFO",
            )
            report.messages_displayed += 1

    def run(self, guard: SandboxGuard) -> SimulationReport:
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

        if self._config.seed_samples:
            seeded = seed_sample_files(guard)
            if seeded:
                self._logger.log(f"Seeded {len(seeded)} sample files in sandbox", "INFO")

        targets = self._discover_target_files(guard)
        report.files_discovered = len(targets)
        if not targets:
            msg = "No supported user files found in sandbox. Use --seed-samples or add test files."
            report.warnings.append(msg)
            self._logger.log(msg, "WARNING")

        if self._config.mode == SimulationMode.REVERSIBLE_REPLACE and targets:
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

        # Create marker-injected copies first while originals still exist (disjoint from encryption)
        self._create_infected_copies(guard, targets, report)

        # Encrypt target files (non-destructive copies OR snapshot-backed reversible replacement)
        encrypted_files = self._encrypt_files(guard, targets, report)

        # Bounded educational messages + temporary rename/lock simulation
        self._display_educational_messages(report)
        self._simulate_temporary_locks(guard, encrypted_files, report)

        # Final forensic artifacts
        write_encrypted_payload(guard=guard, cipher=self._cipher, report=report)
        report.generated_artifacts.append(ENCRYPTED_PAYLOAD_FILE)

        report.duration_seconds = time.monotonic() - start_mono
        report.completed_at = utc_now_iso()

        write_infection_marker(guard=guard, cipher=self._cipher, report=report)
        report.generated_artifacts.append(INFECTION_MARKER_FILE)

        self._logger.log(
            f"Simulation {run_id} complete: encrypted={report.files_encrypted}, "
            f"infected_copies={report.files_infected}, duration={report.duration_seconds:.2f}s",
            "INFO",
        )
        return report
