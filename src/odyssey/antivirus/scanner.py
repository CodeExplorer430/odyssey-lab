"""Deduplicated, multi-layer antivirus scanner for Odyssey Security Lab."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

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
from odyssey.crypto.registry import create_cipher, create_cipher_from_metadata
from odyssey.documents.processor import DocumentProcessor
from odyssey.logging_utils import EventLogger, calculate_sha256, utc_now_iso
from odyssey.models import ScanReport, ThreatFinding, ThreatSeverity

_CIPHER_META_RE = re.compile(r"Cipher-Metadata:\s*(\{.*?\})")
_CODE_EXTENSIONS: frozenset[str] = frozenset(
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

    def scan(self, directories: list[Path]) -> ScanReport:
        """Scan one or more directories without duplicate traversal or stale stats."""
        roots = deduplicate_roots(directories)
        report = ScanReport(
            scanned_roots=[str(r) for r in roots],
            started_at=utc_now_iso(),
        )
        start_mono = time.monotonic()

        self._logger.log(f"Starting scan across {len(roots)} root(s)", "INFO")
        seen_files: set[Path] = set()

        for root in roots:
            self._walk_root(root, seen_files, report)

        report.duration_seconds = time.monotonic() - start_mono
        self._logger.log(
            f"Scan finished in {report.duration_seconds:.2f}s: "
            f"files={report.files_scanned}, findings={report.threats_detected}",
            "SUCCESS",
        )
        return report

    def _walk_root(self, root: Path, seen_files: set[Path], report: ScanReport) -> None:
        for dirpath, dirnames, filenames in os.walk(root):
            current = Path(dirpath).resolve()
            # Prune quarantine and internal snapshot directories cleanly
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
                if resolved in seen_files:
                    continue
                seen_files.add(resolved)
                self._scan_file(resolved, report)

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
                # Merge content indicators into existing infected_copy finding (no duplicate count)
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
            skip_ioc_on_code = ext in _CODE_EXTENSIONS and heuristic.cipher_name in {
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
        marker_path = directory / INFECTION_MARKER_FILE
        if not marker_path.is_file():
            return None
        try:
            if marker_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                return None
            data = json.loads(marker_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return None
            self._logger.log(f"Analyzed infection marker in {directory.name}", "DETECTION")
            return data
        except (OSError, ValueError) as exc:
            self._logger.log(f"Failed parsing infection marker: {exc}", "WARNING")
            return None

    def analyze_encrypted_payload(self, directory: Path) -> dict[str, Any] | None:
        """Decrypt and parse `odyssey_encrypted_payload.dat` across all supported ciphers."""
        payload_path = directory / ENCRYPTED_PAYLOAD_FILE
        if not payload_path.is_file():
            return None
        try:
            if payload_path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                return None
            raw = payload_path.read_text(encoding="utf-8", errors="replace")
            meta_match = _CIPHER_META_RE.search(raw)
            if meta_match:
                cipher = create_cipher_from_metadata(json.loads(meta_match.group(1)))
            else:
                cipher = create_cipher("rot13")

            body_lines = [line for line in raw.splitlines() if not line.strip().startswith("<!--")]
            decrypted = cipher.decrypt("\n".join(body_lines).strip())
            parsed = json.loads(decrypted)
            if not isinstance(parsed, dict):
                return None
            self._logger.log(
                f"Decrypted payload using {cipher.name.upper()} in {directory.name}",
                "CRYPTO",
            )
            return parsed
        except Exception as exc:
            self._logger.log(f"Failed decrypting payload: {exc}", "WARNING")
            return None
