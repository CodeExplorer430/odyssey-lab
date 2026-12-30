"""Tests for AntivirusScanner, QuarantineManager, and AntivirusRemediator."""

from __future__ import annotations

from pathlib import Path

import pytest

from odyssey.antivirus import AntivirusRemediator, AntivirusScanner, QuarantineManager
from odyssey.constants import LEGACY_VIRUS_SIGNATURE
from odyssey.crypto import ROT13Cipher
from odyssey.models import SimulationConfig, SimulationMode
from odyssey.safety.sandbox import SandboxGuard
from odyssey.simulator import OdysseySimulator


def test_scanner_deduplicates_overlapping_roots_and_resets_stats(
    sandbox_dir: Path, tmp_path: Path
) -> None:
    guard = SandboxGuard(sandbox_dir)
    sim = OdysseySimulator(
        SimulationConfig(
            target_dir=sandbox_dir,
            cipher_name="atbash",
            mode=SimulationMode.NON_DESTRUCTIVE,
            lock_duration_seconds=0.0,
            require_consent=False,
            allow_non_vm=True,
        )
    )
    sim.run(guard)

    scanner = AntivirusScanner(quarantine_dir=tmp_path / "quarantine")
    # Pass overlapping parent + child roots (fixes legacy '.' + 'odyssey_test_environment' bug)
    r1 = scanner.scan([tmp_path, sandbox_dir])
    r2 = scanner.scan([sandbox_dir])

    assert r1.files_scanned == r2.files_scanned
    assert r1.threats_detected == r2.threats_detected
    assert (
        r1.threats_detected
        == r1.encrypted_files_found + r1.infected_files_found + r1.artifacts_found
    )
    assert r1.threats_detected > 0
    assert r1.document_types_scanned.get(".txt", 0) > 0
    assert r1.decrypted_payload is not None
    assert r1.decrypted_payload["cryptographic_implementation"]["algorithm"] == "atbash"


def test_legacy_v22_encrypted_file_detection_and_clean_recovery(tmp_path: Path) -> None:
    """Regression test: recover legacy v2.2 ROT13 file with polluted infection markers."""
    target = tmp_path / "legacy_dir"
    target.mkdir()
    polluted_plain = (
        f"<!-- {LEGACY_VIRUS_SIGNATURE} INFECTION MARKER -->\n"
        "Hello Legacy Student Notes\n"
        f"# INFECTED BY {LEGACY_VIRUS_SIGNATURE} #\n"
        "NO BACKUP FILE WAS CREATED\n"
    )
    encrypted_body = ROT13Cipher().encrypt(polluted_plain)
    legacy_file = target / "legacy_ODYSSEY_ENCRYPTED.txt"
    legacy_file.write_text(
        "=== ENCRYPTED .TXT CONTENT ===\n"
        "Original File: legacy.txt\n"
        "Encryption: ROT13\n"
        f"{'=' * 50}\n"
        f"{encrypted_body}\n"
        f"<!-- {LEGACY_VIRUS_SIGNATURE} -->\n",
        encoding="utf-8",
    )

    scanner = AntivirusScanner(quarantine_dir=tmp_path / "q")
    scan_report = scanner.scan([target])
    assert scan_report.encrypted_files_found == 1

    remediator = AntivirusRemediator(quarantine=QuarantineManager(tmp_path / "q"))
    rec = remediator.recover(target)
    assert rec.files_decrypted == 1
    assert not legacy_file.exists()

    recovered = (target / "legacy_RECOVERED.txt").read_text(encoding="utf-8").strip()
    assert recovered == "Hello Legacy Student Notes"
    assert LEGACY_VIRUS_SIGNATURE not in recovered


def test_quarantine_move_restore_tamper_check_and_purge(tmp_path: Path) -> None:
    quarantine = QuarantineManager(tmp_path / "quarantine")
    threat = tmp_path / "suspect_ODYSSEY_ENCRYPTED.txt"
    threat.write_text("quarantine payload", encoding="utf-8")

    rec = quarantine.quarantine_file(threat, reason="test threat")
    assert not threat.exists()
    assert len(quarantine.list_records()) == 1

    # Tamper detection on restore
    q_path = Path(rec.quarantined_path)
    q_path.write_text("tampered!", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        quarantine.restore_item(rec.quarantine_id, verify_hash=True)

    # Restore original content and verify clean restore
    q_path.write_text("quarantine payload", encoding="utf-8")
    restored = quarantine.restore_item(rec.quarantine_id, verify_hash=True)
    assert restored == threat.resolve()
    assert threat.read_text(encoding="utf-8") == "quarantine payload"
    assert quarantine.list_records() == []

    # Re-quarantine and verify restore refuses silent overwrite unless overwrite=True
    rec2 = quarantine.quarantine_file(threat, reason="overwrite check")
    threat.write_text("fresh clean file", encoding="utf-8")
    with pytest.raises(FileExistsError):
        quarantine.restore_item(rec2.quarantine_id, verify_hash=True)
    assert threat.read_text(encoding="utf-8") == "fresh clean file"
    quarantine.restore_item(rec2.quarantine_id, verify_hash=True, overwrite=True)
    assert threat.read_text(encoding="utf-8") == "quarantine payload"

    # Re-quarantine and purge
    rec3 = quarantine.quarantine_file(threat, reason="purge test")
    assert quarantine.purge_item(rec3.quarantine_id) is True
    assert quarantine.list_records() == []


def test_scanner_skips_content_scan_for_oversized_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import odyssey.antivirus.scanner as scanner_mod

    monkeypatch.setattr(scanner_mod, "MAX_CONTENT_SCAN_BYTES", 64)
    big = tmp_path / "huge_clean.txt"
    big.write_text("ODYSSEY_LAB_V3_NTC " * 20, encoding="utf-8")

    report = AntivirusScanner(quarantine_dir=tmp_path / "q").scan([tmp_path])
    assert report.files_scanned == 1
    assert report.threats_detected == 0
