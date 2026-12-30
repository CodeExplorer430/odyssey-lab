"""Artifact formatting, marker injection, and sample file seeding for OdysseySimulator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from odyssey.constants import (
    APP_NAME,
    APP_VERSION,
    ENCRYPTED_PAYLOAD_FILE,
    INFECTION_MARKER_FILE,
    INSTITUTION,
    VIRUS_SIGNATURE,
)
from odyssey.crypto.base import Cipher
from odyssey.logging_utils import utc_now_iso
from odyssey.models import SimulationMode, SimulationReport
from odyssey.safety.sandbox import SandboxGuard

HEADER_DIVIDER = "=" * 50

_SAMPLE_FILES: dict[str, str] = {
    "student_notes.txt": (
        "National Teachers College - PC7 Information Assurance and Security 1\n"
        "Topic: Classical Cryptography and Antivirus Detection Principles\n"
        "Notes: Understanding substitution, transposition, and signature scanning.\n"
    ),
    "lab_report.md": (
        "# Cybersecurity Lab Report\n\n"
        "This sample Markdown document verifies non-destructive simulation and recovery.\n"
    ),
    "sample_data.csv": (
        "module,cipher,reversible\n"
        "crypto,caesar,true\n"
        "crypto,atbash,true\n"
        "crypto,baconian,true\n"
        "crypto,substitution,true\n"
        "crypto,vigenere,true\n"
    ),
    "hello_demo.py": (
        '"""Sample Python file for educational antivirus marker testing."""\n\n'
        "def greet(name: str) -> str:\n"
        '    return f"Hello, {name}!"\n'
    ),
}


def seed_sample_files(guard: SandboxGuard) -> list[Path]:
    """Create benign educational sample files inside the guarded sandbox."""
    created: list[Path] = []
    for filename, content in _SAMPLE_FILES.items():
        path = guard.assert_confined(guard.root / filename)
        if not path.exists():
            path.write_text(content, encoding="utf-8")
            created.append(path)
    return created


def format_encrypted_text_file(
    *,
    original_name: str,
    original_ext: str,
    encrypted_text: str,
    cipher: Cipher,
    signature: str = VIRUS_SIGNATURE,
) -> str:
    """Wrap ciphered text with structured educational headers and metadata."""
    meta_json = json.dumps(cipher.metadata(), sort_keys=True)
    timestamp = utc_now_iso()
    return (
        f"=== ENCRYPTED {original_ext.upper()} CONTENT ===\n"
        f"Original File: {original_name}\n"
        f"Encryption: {cipher.name.upper()}\n"
        f"Cipher-Metadata: {meta_json}\n"
        f"Timestamp: {timestamp}\n"
        f"{HEADER_DIVIDER}\n"
        f"{encrypted_text}\n"
        f"\n<!-- {signature} -->\n"
        f"<!-- Encryption: {cipher.name.upper()} -->\n"
        f"<!-- Cipher-Metadata: {meta_json} -->\n"
        f"<!-- Original: {original_name} -->\n"
        f"<!-- Document Type: {original_ext} -->\n"
        f"<!-- Timestamp: {timestamp} -->\n"
    )


def inject_educational_marker(
    *,
    original_content: str,
    file_extension: str,
    signature: str = VIRUS_SIGNATURE,
) -> str:
    """Wrap text content with clearly delimited Odyssey educational markers."""
    timestamp = utc_now_iso()
    if file_extension in {".py", ".csv"}:
        header = (
            f"# {signature} INFECTION START\n"
            f"# Educational Malware Simulation | Timestamp: {timestamp}\n"
        )
        footer = f"\n# {signature} INFECTION END\n"
    elif file_extension in {".js", ".css"}:
        header = (
            f"/* {signature} INFECTION START */\n"
            f"/* Educational Malware Simulation | Timestamp: {timestamp} */\n"
        )
        footer = f"\n/* {signature} INFECTION END */\n"
    else:
        header = (
            f"<!-- {signature} INFECTION START -->\n"
            f"<!-- Educational Malware Simulation | Timestamp: {timestamp} -->\n"
        )
        footer = f"\n<!-- {signature} INFECTION END -->\n"
    return f"{header}{original_content}{footer}"


def write_encrypted_payload(
    *,
    guard: SandboxGuard,
    cipher: Cipher,
    report: SimulationReport,
    signature: str = VIRUS_SIGNATURE,
) -> Path:
    """Write ciphered JSON forensic payload inside the guarded sandbox."""
    payload_data: dict[str, Any] = {
        "virus_identification": {
            "name": APP_NAME,
            "signature": signature,
            "version": APP_VERSION,
            "institution": INSTITUTION,
        },
        "simulation_mode": report.mode.value,
        "cryptographic_implementation": cipher.metadata(),
        "execution_metadata": {
            "run_id": report.run_id,
            "created_at": utc_now_iso(),
            "files_discovered": report.files_discovered,
            "files_encrypted": report.files_encrypted,
            "files_infected": report.files_infected,
            "snapshot_id": report.snapshot_id,
            "document_types_processed": report.document_types_processed,
        },
        "safety_guarantees": {
            "sandbox_confined": True,
            "non_destructive_default": report.mode == SimulationMode.NON_DESTRUCTIVE,
            "snapshot_created": report.snapshot_id is not None,
        },
    }
    encrypted_payload = cipher.encrypt(json.dumps(payload_data, indent=2))
    meta_json = json.dumps(cipher.metadata(), sort_keys=True)
    payload_path = guard.assert_confined(guard.root / ENCRYPTED_PAYLOAD_FILE)
    payload_path.write_text(
        f"{encrypted_payload}\n\n"
        f"<!-- {signature} -->\n"
        f"<!-- Encryption: {cipher.name.upper()} -->\n"
        f"<!-- Cipher-Metadata: {meta_json} -->\n",
        encoding="utf-8",
    )
    return payload_path


def write_infection_marker(
    *,
    guard: SandboxGuard,
    cipher: Cipher,
    report: SimulationReport,
    signature: str = VIRUS_SIGNATURE,
) -> Path:
    """Write JSON infection marker metadata file inside the guarded sandbox."""
    marker_data = {
        "infection_metadata": {
            "virus_signature": signature,
            "virus_version": APP_VERSION,
            "run_id": report.run_id,
            "simulation_mode": report.mode.value,
            "infection_timestamp": report.started_at,
            "execution_duration_seconds": round(report.duration_seconds, 4),
        },
        "cryptography": cipher.metadata(),
        "execution_statistics": {
            "files_discovered": report.files_discovered,
            "files_encrypted": report.files_encrypted,
            "files_infected": report.files_infected,
            "files_locked_and_restored": report.files_locked_and_restored,
            "document_types_processed": report.document_types_processed,
        },
        "recovery_metadata": {
            "snapshot_id": report.snapshot_id,
            "non_destructive": report.mode == SimulationMode.NON_DESTRUCTIVE,
        },
    }
    marker_path = guard.assert_confined(guard.root / INFECTION_MARKER_FILE)
    marker_path.write_text(json.dumps(marker_data, indent=2), encoding="utf-8")
    return marker_path
