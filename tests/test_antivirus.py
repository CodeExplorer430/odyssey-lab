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


def test_remediator_blocks_forbidden_roots_and_preserves_partial_tamper_snapshot(
    sandbox_dir: Path, tmp_path: Path
) -> None:
    remediator = AntivirusRemediator(quarantine=QuarantineManager(tmp_path / "q"))

    # Forbidden home/root directories must be rejected before any filesystem mutation
    home_rep = remediator.recover(Path.home())
    assert home_rep.errors and "dangerous sandbox root" in home_rep.errors[0]
    root_rep = remediator.recover(Path("/"))
    assert root_rep.errors and "dangerous sandbox root" in root_rep.errors[0]

    # Partial snapshot tampering must preserve snapshot and report an integrity error
    from odyssey.safety.sandbox import SnapshotManager

    guard = SandboxGuard(sandbox_dir)
    manager = SnapshotManager(guard)
    f1 = sandbox_dir / "notes.txt"
    f2 = sandbox_dir / "extra.txt"
    f2.write_text("Second original file", encoding="utf-8")
    manager.create_snapshot("run_tamper_01", [f1, f2])

    tampered_backup = manager.base_dir / "run_tamper_01" / "files" / "extra.txt"
    tampered_backup.write_text("CORRUPTED BACKUP", encoding="utf-8")

    rep = remediator.recover(sandbox_dir, remove_artifacts=False)
    assert rep.snapshot_files_restored == 1
    assert rep.verified_hashes == 1
    assert any("integrity mismatch" in err for err in rep.errors)
    assert (manager.base_dir / "run_tamper_01").is_dir()


def test_remediator_hardening_docx_orphan_stem_collision_and_in_place_disinfect(
    tmp_path: Path,
) -> None:
    target = tmp_path / "rec_box"
    target.mkdir()
    remediator = AntivirusRemediator(quarantine=QuarantineManager(tmp_path / "q"))

    # 1. Corrupt encrypted DOCX must record error, preserve encrypted file, and not abort recovery
    corrupt_docx = target / "broken_ODYSSEY_ENCRYPTED.docx"
    corrupt_docx.write_bytes(b"NOT_A_VALID_DOCX_ZIP")

    # 2. Same-stem binary encrypted copies (.pdf & .xlsx) must recover without clobbering
    cipher = ROT13Cipher()
    for ext, plain in ((".pdf", "    Indented PDF content"), (".xlsx", "Sheet cell value")):
        enc_file = target / f"report_{ext.lstrip('.')}_ODYSSEY_ENCRYPTED.txt"
        enc_file.write_text(
            f"=== ENCRYPTED {ext.upper()} CONTENT ===\n"
            f"Original File: report{ext}\n"
            "Encryption: ROT13\n"
            f"{'=' * 50}\n"
            f"{cipher.encrypt(plain)}\n\n"
            "<!-- ODYSSEY_LAB_V3_NTC -->\n",
            encoding="utf-8",
        )

    # 3. In-place infected file with legacy "Virus Code Injection" & "Script Infection" markers
    infected_py = target / "script.py"
    infected_py.write_text(
        "# Virus Code Injection\n# Script Infection\nprint('clean')\n", encoding="utf-8"
    )

    # 4. Lingering locked file unlocked cleanly
    locked = target / "ODYSSEY_LOCKED_doc.txt"
    locked.write_text("locked content", encoding="utf-8")

    rep = remediator.recover(target)
    assert corrupt_docx.exists()  # Preserved because DOCX recovery failed
    assert any("DOCX" in err for err in rep.errors)
    assert rep.files_decrypted == 2
    assert rep.locked_files_restored == 1
    assert rep.files_disinfected == 1
    assert (target / "report_pdf_RECOVERED.txt").read_text(encoding="utf-8").startswith("    Ind")
    assert "Sheet cell value" in (target / "report_xlsx_RECOVERED.txt").read_text(encoding="utf-8")
    assert (target / "doc.txt").read_text(encoding="utf-8") == "locked content"
    cleaned_py = infected_py.read_text(encoding="utf-8")
    assert "Virus Code Injection" not in cleaned_py
    assert "Script Infection" not in cleaned_py
    assert "print('clean')" in cleaned_py


def test_quarantine_security_guards_symlinks_vault_escape_and_corrupt_meta(tmp_path: Path) -> None:
    import json
    import os

    qm = QuarantineManager(tmp_path / "vault")
    qm.initialize()

    # Corrupt metadata file is skipped gracefully
    (qm.quarantine_dir / "bad.metadata.json").write_text("{invalid json", encoding="utf-8")
    assert qm.list_records() == []

    # Unknown ID raises KeyError
    with pytest.raises(KeyError):
        qm.purge_item("nonexistent_id")

    # Vault escape in forged metadata is blocked on restore & purge
    outside = tmp_path / "outside.txt"
    outside.write_text("keep me safe", encoding="utf-8")
    forged_meta = {
        "quarantine_id": "forged_01",
        "original_path": str(tmp_path / "dest.txt"),
        "quarantined_path": str(outside),
        "quarantined_at": "2026-12-31T00:00:00+00:00",
        "reason": "forged",
        "sha256": "0" * 64,
        "file_size": 12,
        "encrypted_file": False,
    }
    (qm.quarantine_dir / "forged_01.metadata.json").write_text(
        json.dumps(forged_meta), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="escapes vault"):
        qm.restore_item("forged_01", verify_hash=False)
    with pytest.raises(ValueError, match="escapes vault"):
        qm.purge_item("forged_01")
    assert outside.exists()

    # Restore refuses overwriting a directory
    real_file = tmp_path / "item.txt"
    real_file.write_text("payload", encoding="utf-8")
    rec = qm.quarantine_file(real_file, reason="dir check")
    dest_dir = tmp_path / "existing_dir"
    dest_dir.mkdir()
    with pytest.raises(ValueError, match="over directory"):
        qm.restore_item(rec.quarantine_id, destination=dest_dir, overwrite=True)

    # Quarantine refuses symlinks
    link = tmp_path / "sym.txt"
    try:
        os.symlink(outside, link)
    except OSError:
        pytest.skip("Symlinks require elevated privileges")
    with pytest.raises(ValueError, match="symlink"):
        qm.quarantine_file(link, reason="symlink test")


def test_remediator_blocks_symlink_recovered_output_and_unlock_and_purge_all(
    tmp_path: Path,
) -> None:
    import os

    # 1. QuarantineManager.purge_all cleanly removes multiple records in one pass
    qm = QuarantineManager(tmp_path / "bulk_q")
    for idx in range(3):
        fp = tmp_path / f"bulk_{idx}.txt"
        fp.write_text(f"payload {idx}", encoding="utf-8")
        qm.quarantine_file(fp, reason="bulk purge test")
    assert qm.purge_all() == 3
    assert qm.list_records() == []

    # 2. Pre-existing symlinks at *_RECOVERED.* or unlock destination must not be followed
    target = tmp_path / "sym_box"
    target.mkdir()
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("DO_NOT_OVERWRITE", encoding="utf-8")

    enc = target / "notes_ODYSSEY_ENCRYPTED.txt"
    enc.write_text(
        "=== ENCRYPTED .TXT CONTENT ===\n"
        "Original File: notes.txt\n"
        "Encryption: ROT13\n"
        f"{'=' * 50}\n"
        f"{ROT13Cipher().encrypt('overwritten')}\n\n"
        "<!-- ODYSSEY_LAB_V3_NTC -->\n",
        encoding="utf-8",
    )
    locked = target / "ODYSSEY_LOCKED_doc.txt"
    locked.write_text("locked data", encoding="utf-8")

    rec_link = target / "notes_RECOVERED.txt"
    unlock_link = target / "doc.txt"
    try:
        os.symlink(outside, rec_link)
        os.symlink(outside, unlock_link)
    except OSError:
        pytest.skip("Symlinks require elevated privileges")

    rep = AntivirusRemediator(quarantine=qm).recover(target)
    assert outside.read_text(encoding="utf-8") == "DO_NOT_OVERWRITE"
    assert enc.exists()  # Preserved because recovery write was blocked
    assert len(rep.errors) >= 2


def test_scanner_remediator_progress_cancellation_and_scandir_watcher(tmp_path: Path) -> None:
    import threading

    from odyssey.antivirus.watcher import SandboxWatcher
    from odyssey.models import SimulationConfig, SimulationMode
    from odyssey.safety.sandbox import SandboxGuard
    from odyssey.simulator import OdysseySimulator

    sandbox = tmp_path / "cancel_box"
    guard = SandboxGuard.initialize(sandbox)
    for idx in range(5):
        (sandbox / f"doc_{idx}.txt").write_text(f"Academic document {idx}\n", encoding="utf-8")

    # 1. Scanner streams monotonic progress and stops cleanly on cancel_event
    scanner = AntivirusScanner(quarantine_dir=tmp_path / "q")
    progress_seen: list[int] = []
    full_report = scanner.scan([sandbox], progress_cb=lambda p, _m: progress_seen.append(p))
    assert full_report.cancelled is False
    assert full_report.files_scanned == 5
    assert progress_seen and progress_seen == sorted(progress_seen)

    cancel_ev = threading.Event()

    def _cancel_after_first(pct: int, _msg: str) -> None:
        if pct >= 10:
            cancel_ev.set()

    cancelled_scan = scanner.scan(
        [sandbox], progress_cb=_cancel_after_first, cancel_event=cancel_ev
    )
    assert cancelled_scan.cancelled is True
    assert cancelled_scan.files_scanned < 5

    # 2. Single-walk remediator supports streaming progress and safe post-snapshot cancel
    OdysseySimulator(
        SimulationConfig(
            target_dir=sandbox,
            cipher_name="rot13",
            mode=SimulationMode.REVERSIBLE_REPLACE,
            lock_duration_seconds=0.0,
            require_consent=False,
            allow_non_vm=True,
        )
    ).run(guard)
    rec_cancel = threading.Event()
    rec_cancel.set()
    rec_rep = AntivirusRemediator(quarantine=QuarantineManager(tmp_path / "q")).recover(
        sandbox, cancel_event=rec_cancel
    )
    # Unlock + snapshot restore still ran before cancelling at the safe boundary
    assert rec_rep.cancelled is True
    assert rec_rep.snapshot_files_restored == 5

    # 3. os.scandir-based SandboxWatcher detects create/modify/delete cleanly
    watcher = SandboxWatcher(sandbox, quarantine_dir=tmp_path / "q")
    assert watcher.seed_baseline() >= 5
    new_file = sandbox / "watch_new.txt"
    new_file.write_text("fresh content", encoding="utf-8")
    created_events = watcher.poll_once()
    assert any(e.event_type == "created" and "watch_new.txt" in e.file_path for e in created_events)
    new_file.unlink()
    deleted_events = watcher.poll_once()
    assert any(e.event_type == "deleted" and "watch_new.txt" in e.file_path for e in deleted_events)
