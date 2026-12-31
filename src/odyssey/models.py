"""Typed domain models for Odyssey Security Lab."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class SimulationMode(str, Enum):
    """Allowed educational simulation modes."""

    NON_DESTRUCTIVE = "non-destructive"
    REVERSIBLE_REPLACE = "reversible-replace"


class ThreatSeverity(str, Enum):
    """Confidence/severity classification for antivirus findings."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass(frozen=True)
class EnvironmentStatus:
    """Result of cross-platform read-only VM/sandbox environment detection."""

    os_name: str
    platform_summary: str
    is_virtualized: bool
    indicators: tuple[str, ...] = ()
    detection_method: str = "passive"

    def to_dict(self) -> dict[str, Any]:
        """Serialize environment status to a JSON-compatible dictionary."""
        return {
            "os_name": self.os_name,
            "platform_summary": self.platform_summary,
            "is_virtualized": self.is_virtualized,
            "indicators": list(self.indicators),
            "detection_method": self.detection_method,
        }


@dataclass(frozen=True)
class CipherDetectionResult:
    """Heuristic analysis outcome for suspected classical ciphertexts."""

    detected: bool
    cipher_name: str | None = None
    confidence: float = 0.0
    suggested_params: dict[str, Any] = field(default_factory=dict)
    sample_preview: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize detection result."""
        return asdict(self)


@dataclass(frozen=True)
class SimulationConfig:
    """Configuration for a sandboxed Odyssey simulation run."""

    target_dir: Path
    cipher_name: str = "rot13"
    cipher_shift: int = 13
    cipher_key: str | None = None
    mode: SimulationMode = SimulationMode.NON_DESTRUCTIVE
    show_popups: bool = False
    max_popups: int = 3
    lock_duration_seconds: float = 0.5
    seed_samples: bool = False
    require_consent: bool = True
    allow_non_vm: bool = False
    infect_text_files: bool = True
    recursive: bool = False


@dataclass
class SimulationReport:
    """Outcome summary returned after executing the educational simulator."""

    run_id: str
    mode: SimulationMode
    cipher_name: str
    cipher_params: dict[str, Any]
    target_dir: str
    started_at: str
    completed_at: str
    duration_seconds: float
    files_discovered: int = 0
    files_encrypted: int = 0
    files_infected: int = 0
    files_locked_and_restored: int = 0
    messages_displayed: int = 0
    snapshot_id: str | None = None
    document_types_processed: dict[str, int] = field(default_factory=dict)
    generated_artifacts: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    cancelled: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize simulation report to dictionary."""
        data = asdict(self)
        data["mode"] = self.mode.value
        return data


@dataclass(frozen=True)
class ThreatFinding:
    """A single antivirus detection finding."""

    finding_type: str
    file_path: str
    severity: ThreatSeverity
    description: str
    file_hash: str | None = None
    document_type: str | None = None
    indicators: tuple[str, ...] = ()
    cipher_hint: str | None = None
    detected_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize threat finding to dictionary."""
        return {
            "finding_type": self.finding_type,
            "file_path": self.file_path,
            "severity": self.severity.value,
            "description": self.description,
            "file_hash": self.file_hash,
            "document_type": self.document_type,
            "indicators": list(self.indicators),
            "cipher_hint": self.cipher_hint,
            "detected_at": self.detected_at,
        }


@dataclass
class ScanReport:
    """Aggregated results from a single antivirus scan."""

    scanned_roots: list[str]
    started_at: str
    duration_seconds: float = 0.0
    files_scanned: int = 0
    encrypted_files_found: int = 0
    infected_files_found: int = 0
    artifacts_found: int = 0
    document_types_scanned: dict[str, int] = field(default_factory=dict)
    findings: list[ThreatFinding] = field(default_factory=list)
    marker_metadata: dict[str, Any] | None = None
    decrypted_payload: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False

    @property
    def threats_detected(self) -> int:
        """Total number of findings."""
        return len(self.findings)

    def to_dict(self) -> dict[str, Any]:
        """Serialize scan report to JSON-compatible dictionary."""
        return {
            "scanned_roots": self.scanned_roots,
            "started_at": self.started_at,
            "duration_seconds": round(self.duration_seconds, 4),
            "files_scanned": self.files_scanned,
            "encrypted_files_found": self.encrypted_files_found,
            "infected_files_found": self.infected_files_found,
            "artifacts_found": self.artifacts_found,
            "threats_detected": self.threats_detected,
            "document_types_scanned": self.document_types_scanned,
            "findings": [f.to_dict() for f in self.findings],
            "marker_metadata": self.marker_metadata,
            "decrypted_payload": self.decrypted_payload,
            "errors": self.errors,
            "cancelled": self.cancelled,
        }


@dataclass(frozen=True)
class QuarantineRecord:
    """Metadata stored alongside each quarantined file."""

    quarantine_id: str
    original_path: str
    quarantined_path: str
    quarantined_at: str
    reason: str
    sha256: str
    file_size: int
    encrypted_file: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize quarantine record."""
        return asdict(self)


@dataclass
class RecoveryReport:
    """Outcome summary from antivirus remediation and recovery."""

    target_dir: str
    duration_seconds: float = 0.0
    locked_files_restored: int = 0
    files_decrypted: int = 0
    word_docs_recovered: int = 0
    files_disinfected: int = 0
    snapshot_files_restored: int = 0
    artifacts_removed: int = 0
    files_quarantined: int = 0
    verified_hashes: int = 0
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize recovery report."""
        return asdict(self)
