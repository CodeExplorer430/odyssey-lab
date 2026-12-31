"""Deduplicated, multi-layer antivirus scanner for Odyssey Security Lab."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from odyssey.antivirus._scanner_helpers import (
    CODE_EXTENSIONS,
    decrypt_encrypted_payload,
    deduplicate_roots,
    parse_infection_marker,
)
from odyssey.antivirus.signatures import SignatureDatabase
from odyssey.constants import (
    DEFAULT_QUARANTINE_DIR,
    ENCRYPTED_PAYLOAD_FILE,
    INFECTION_MARKER_FILE,
    MAX_CONTENT_SCAN_BYTES,
    SANDBOX_MARKER_FILE,
    SNAPSHOT_DIR_NAME,
    SUPPORTED_EXTENSIONS,
)
from odyssey.crypto.detector import detect_cipher
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger, calculate_sha256, utc_now_iso
from odyssey.models import ScanReport, ThreatFinding, ThreatSeverity

__all__ = ["AntivirusScanner", "deduplicate_roots"]

ProgressCallback = Callable[[int, str], None]


class AntivirusScanner:
    """Multi-method scanner supporting signatures, documents, and cipher heuristics."""

    def __init__(
        self,
        quarantine_dir: Path | None = None,
        logger: EventLogger | None = None,
    ) -> None:
        self._quarantine_dir = (quarantine_dir or Path(DEFAULT_QUARANTINE_DIR)).resolve()
        self._logger = logger or EventLogger("odyssey.scanner")
        self._signatures = SignatureDatabase()
        self._documents = DocumentProcessor()

    @property
    def quarantine_dir(self) -> Path:
        return self._quarantine_dir

    @property
    def logger(self) -> EventLogger:
        return self._logger

    def scan(
        self,
        directories: list[Path],
        *,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ScanReport:
        """Scan one or more directories without duplicate traversal or stale stats."""
        roots = deduplicate_roots(directories)
        report = ScanReport(
            scanned_roots=[str(r) for r in roots],
            started_at=utc_now_iso(),
        )
        start_mono = time.monotonic()

        self._logger.log(f"Starting scan across {len(roots)} root(s)", "INFO")
        if progress_cb is not None:
            progress_cb(5, f"Discovering files across {len(roots)} root(s)...")

        files_to_scan = self._collect_files(roots, cancel_event)
        if cancel_event is not None and cancel_event.is_set():
            report.cancelled = True
            report.duration_seconds = time.monotonic() - start_mono
            self._logger.log("Scan cancelled during file discovery.", "WARNING")
            return report

        total = len(files_to_scan)
        step = max(1, total // 40)
        for idx, file_path in enumerate(files_to_scan, 1):
            if cancel_event is not None and cancel_event.is_set():
                report.cancelled = True
                self._logger.log(
                    f"Scan cancelled after {report.files_scanned}/{total} file(s).",
                    "WARNING",
                )
                break
            self._scan_file(file_path, report)
            if progress_cb is not None and (idx == total or idx % step == 0):
                pct = 10 + int((idx / total) * 88)
                progress_cb(pct, f"Scanning {idx}/{total}: {file_path.name}")

        report.duration_seconds = time.monotonic() - start_mono
        if not report.cancelled:
            self._logger.log(
                f"Scan finished in {report.duration_seconds:.2f}s: "
                f"files={report.files_scanned}, findings={report.threats_detected}",
                "SUCCESS",
            )
        return report

    def _collect_files(
        self,
        roots: list[Path],
        cancel_event: threading.Event | None,
    ) -> list[Path]:
        seen_files: set[Path] = set()
        ordered: list[Path] = []
        for root in roots:
            for dirpath, dirnames, filenames in os.walk(root):
                if cancel_event is not None and cancel_event.is_set():
                    return ordered
                current = Path(dirpath).resolve()
                dirnames[:] = [
                    d
                    for d in sorted(dirnames)
                    if d != SNAPSHOT_DIR_NAME
                    and not (current / d).is_symlink()
                    and (current / d).resolve() != self._quarantine_dir
                ]
                for filename in sorted(filenames):
                    if filename == SANDBOX_MARKER_FILE:
                        continue
                    file_path = current / filename
                    if file_path.is_symlink() or not file_path.is_file():
                        continue
                    resolved = file_path.resolve()
                    if resolved not in seen_files:
                        seen_files.add(resolved)
                        ordered.append(resolved)
        return ordered

    def scan_single_file(self, file_path: Path, report: ScanReport) -> None:
        """Scan a single resolved file and append findings to report."""
        self._scan_file(file_path, report)

    def _scan_file(self, file_path: Path, report: ScanReport) -> None:
        filename = file_path.name
        ext = file_path.suffix.lower() or "<none>"
        report.files_scanned += 1
        report.document_types_scanned[ext] = report.document_types_scanned.get(ext, 0) + 1

        is_enc_name = self._signatures.is_encrypted_filename(filename)
        is_inf_name = self._signatures.is_infected_filename(filename)
        is_art_name = self._signatures.is_artifact_filename(filename)

        try:
            file_size = file_path.stat().st_size
        except OSError as exc:
            report.errors.append(f"Stat failed for {file_path}: {exc}")
            return

        # Skip hashing large unsupported files (e.g. .iso/.mp4) that have no filename indicators
        needs_content = ext in SUPPORTED_EXTENSIONS and file_size <= MAX_CONTENT_SCAN_BYTES
        if not (is_enc_name or is_inf_name or is_art_name or needs_content):
            if ext in SUPPORTED_EXTENSIONS and file_size > MAX_CONTENT_SCAN_BYTES:
                self._logger.log(
                    f"Skipped deep content scan for large file ({file_size} B): {filename}",
                    "INFO",
                )
            return

        file_hash: str | None = None

        def _get_hash() -> str | None:
            nonlocal file_hash
            if file_hash is None:
                try:
                    file_hash = calculate_sha256(file_path)
                except OSError as exc:
                    report.errors.append(f"Hash failed for {file_path}: {exc}")
            return file_hash

        detected_for_file = False
        infected_copy_idx: int | None = None
        now = utc_now_iso()

        if is_enc_name:
            report.encrypted_files_found += 1
            detected_for_file = True
            report.findings.append(
                ThreatFinding(
                    finding_type="encrypted_file",
                    file_path=str(file_path),
                    severity=ThreatSeverity.HIGH,
                    description=f"Odyssey encrypted/locked artifact: {filename}",
                    file_hash=_get_hash(),
                    document_type=ext,
                    detected_at=now,
                )
            )
            self._logger.log(f"Encrypted/locked file detected: {filename}", "DETECTION")

        if is_inf_name:
            report.infected_files_found += 1
            detected_for_file = True
            infected_copy_idx = len(report.findings)
            report.findings.append(
                ThreatFinding(
                    finding_type="infected_copy",
                    file_path=str(file_path),
                    severity=ThreatSeverity.HIGH,
                    description=f"Odyssey infected copy filename: {filename}",
                    file_hash=_get_hash(),
                    document_type=ext,
                    detected_at=now,
                )
            )

        if is_art_name:
            report.artifacts_found += 1
            detected_for_file = True
            report.findings.append(
                ThreatFinding(
                    finding_type="virus_artifact",
                    file_path=str(file_path),
                    severity=ThreatSeverity.HIGH,
                    description=f"Odyssey simulator artifact: {filename}",
                    file_hash=_get_hash(),
                    document_type=ext,
                    detected_at=now,
                )
            )
            if filename == INFECTION_MARKER_FILE:
                marker = self.analyze_infection_marker(file_path.parent)
                if marker is not None:
                    report.marker_metadata = marker
            elif filename == ENCRYPTED_PAYLOAD_FILE:
                payload = self.analyze_encrypted_payload(file_path.parent)
                if payload is not None:
                    report.decrypted_payload = payload
            return

        if not needs_content:
            return

        text, error = self._documents.extract_text(file_path)
        if error or not text:
            return

        infection_markers = self._signatures.find_infection_markers(text)
        if infection_markers:
            if infected_copy_idx is not None:
                report.findings[infected_copy_idx] = replace(
                    report.findings[infected_copy_idx],
                    indicators=infection_markers,
                    description=(
                        f"Odyssey infected copy ({len(infection_markers)} marker(s)): {filename}"
                    ),
                )
            else:
                report.infected_files_found += 1
                detected_for_file = True
                report.findings.append(
                    ThreatFinding(
                        finding_type="infected_file",
                        file_path=str(file_path),
                        severity=ThreatSeverity.HIGH,
                        description=(
                            f"File contains {len(infection_markers)} Odyssey infection marker(s)"
                        ),
                        file_hash=_get_hash(),
                        document_type=ext,
                        indicators=infection_markers,
                        detected_at=now,
                    )
                )
            self._logger.log(f"Infection markers detected in {filename}", "DETECTION")

        content_sigs = self._signatures.find_content_signatures(text)
        if content_sigs and not detected_for_file:
            detected_for_file = True
            report.findings.append(
                ThreatFinding(
                    finding_type="signature_match",
                    file_path=str(file_path),
                    severity=ThreatSeverity.HIGH,
                    description=f"Odyssey content signature matched in {filename}",
                    file_hash=_get_hash(),
                    document_type=ext,
                    indicators=content_sigs,
                    detected_at=now,
                )
            )
            self._logger.log(f"Signature match in {filename}", "DETECTION")

        if not detected_for_file:
            heuristic = detect_cipher(text)
            skip_ioc_on_code = ext in CODE_EXTENSIONS and heuristic.cipher_name in {
                "substitution",
                "vigenere",
            }
            if heuristic.detected and heuristic.cipher_name is not None and not skip_ioc_on_code:
                report.findings.append(
                    ThreatFinding(
                        finding_type="heuristic_cipher",
                        file_path=str(file_path),
                        severity=ThreatSeverity.MEDIUM,
                        description=(
                            f"Suspected {heuristic.cipher_name.upper()} ciphertext "
                            f"(confidence={heuristic.confidence:.2f})"
                        ),
                        file_hash=_get_hash(),
                        document_type=ext,
                        cipher_hint=heuristic.cipher_name,
                        detected_at=now,
                    )
                )
                self._logger.log(
                    f"Heuristic {heuristic.cipher_name} ciphertext detected in {filename}",
                    "CRYPTO",
                )

    def analyze_infection_marker(self, directory: Path) -> dict[str, Any] | None:
        """Parse `.odyssey_infection_marker` JSON metadata if present."""
        return parse_infection_marker(directory, self._logger)

    def analyze_encrypted_payload(self, directory: Path) -> dict[str, Any] | None:
        """Decrypt and parse `odyssey_encrypted_payload.dat` across all supported ciphers."""
        return decrypt_encrypted_payload(directory, self._logger)
