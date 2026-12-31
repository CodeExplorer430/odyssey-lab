"""Tests for OdysseySimulator (non-destructive & reversible-replace modes)."""

from __future__ import annotations

from pathlib import Path

from odyssey.constants import (
    ENCRYPTED_PAYLOAD_FILE,
    ENCRYPTED_SUFFIX,
    INFECTION_MARKER_FILE,
    LOCKED_PREFIX,
)
from odyssey.models import SimulationConfig, SimulationMode
from odyssey.safety.sandbox import SandboxGuard, SnapshotManager
from odyssey.simulator import OdysseySimulator


def test_non_destructive_mode_preserves_originals_and_no_double_pollution(
    sandbox_dir: Path,
) -> None:
    original_notes = (sandbox_dir / "notes.txt").read_text(encoding="utf-8")
    guard = SandboxGuard(sandbox_dir)
    config = SimulationConfig(
        target_dir=sandbox_dir,
        cipher_name="rot13",
        mode=SimulationMode.NON_DESTRUCTIVE,
        lock_duration_seconds=0.0,
        require_consent=False,
        allow_non_vm=True,
    )
    report = OdysseySimulator(config).run(guard)

    assert report.files_discovered == 2
    assert report.files_encrypted == 2
    assert report.files_infected == 2
    assert report.files_locked_and_restored == 2
    assert report.snapshot_id is None

    # Originals MUST remain byte-for-byte untouched
    assert (sandbox_dir / "notes.txt").read_text(encoding="utf-8") == original_notes

    # Encrypted files must NOT contain injected infection markers (fixes legacy Phase 2/3 bug)
    encrypted_notes = (sandbox_dir / f"notes{ENCRYPTED_SUFFIX}.txt").read_text(encoding="utf-8")
    assert "INFECTION START" not in encrypted_notes

    # No lingering locked files
    assert not any(p.name.startswith(LOCKED_PREFIX) for p in sandbox_dir.iterdir())
    assert (sandbox_dir / ENCRYPTED_PAYLOAD_FILE).is_file()
    assert (sandbox_dir / INFECTION_MARKER_FILE).is_file()


def test_reversible_replace_mode_creates_snapshot_and_replaces_safely(sandbox_dir: Path) -> None:
    original_notes = (sandbox_dir / "notes.txt").read_text(encoding="utf-8")
    guard = SandboxGuard(sandbox_dir)
    config = SimulationConfig(
        target_dir=sandbox_dir,
        cipher_name="baconian",
        mode=SimulationMode.REVERSIBLE_REPLACE,
        lock_duration_seconds=0.0,
        require_consent=False,
        allow_non_vm=True,
    )
    report = OdysseySimulator(config).run(guard)

    assert report.snapshot_id is not None
    assert not (sandbox_dir / "notes.txt").exists()
    assert (sandbox_dir / f"notes{ENCRYPTED_SUFFIX}.txt").is_file()

    # Snapshot restores byte-identical original
    restored, verified = SnapshotManager(guard).restore_snapshot(report.snapshot_id)
    assert restored == 2
    assert verified == 2
    assert (sandbox_dir / "notes.txt").read_text(encoding="utf-8") == original_notes


def test_recursive_mode_processes_nested_subfolders_and_skips_symlinks(
    sandbox_dir: Path, tmp_path: Path
) -> None:
    import contextlib
    import os

    from odyssey.antivirus import AntivirusRemediator, AntivirusScanner

    nested = sandbox_dir / "nested_folder"
    nested.mkdir()
    nested_file = nested / "deep_note.txt"
    nested_file.write_text("Deep nested educational content.", encoding="utf-8")

    outside = tmp_path / "outside_secret.txt"
    outside.write_text("must never be touched", encoding="utf-8")
    with contextlib.suppress(OSError):
        os.symlink(outside, nested / "escape_link.txt")

    guard = SandboxGuard(sandbox_dir)
    report = OdysseySimulator(
        SimulationConfig(
            target_dir=sandbox_dir,
            cipher_name="vigenere",
            cipher_key="ODYSSEY",
            mode=SimulationMode.REVERSIBLE_REPLACE,
            lock_duration_seconds=0.0,
            require_consent=False,
            allow_non_vm=True,
            recursive=True,
        )
    ).run(guard)

    assert report.files_encrypted == 3
    assert outside.read_text(encoding="utf-8") == "must never be touched"
    assert (nested / f"deep_note{ENCRYPTED_SUFFIX}.txt").is_file()

    # Full recovery restores nested file verbatim and cleans encrypted/infected nested copies
    rec = AntivirusRemediator().recover(sandbox_dir)
    assert rec.snapshot_files_restored == 3
    assert nested_file.read_text(encoding="utf-8") == "Deep nested educational content."
    clean_scan = AntivirusScanner().scan([sandbox_dir])
    assert clean_scan.threats_detected == 0


def test_same_stem_files_disambiguate_without_overwriting(tmp_path: Path) -> None:
    sandbox = tmp_path / "stem_box"
    guard = SandboxGuard.initialize(sandbox)
    (sandbox / "notes.txt").write_text("Plain text notes", encoding="utf-8")
    (sandbox / "notes.md").write_text("# Markdown notes", encoding="utf-8")

    report = OdysseySimulator(
        SimulationConfig(
            target_dir=sandbox,
            cipher_name="rot13",
            mode=SimulationMode.NON_DESTRUCTIVE,
            lock_duration_seconds=0.0,
            require_consent=False,
            allow_non_vm=True,
        )
    ).run(guard)

    assert report.files_encrypted == 2
    assert (sandbox / f"notes_txt{ENCRYPTED_SUFFIX}.txt").is_file()
    assert (sandbox / f"notes_md{ENCRYPTED_SUFFIX}.txt").is_file()


def test_simulator_streaming_progress_and_safe_cancellation(tmp_path: Path) -> None:
    import threading

    sandbox = tmp_path / "sim_cancel_box"
    guard = SandboxGuard.initialize(sandbox)
    for idx in range(4):
        (sandbox / f"file_{idx}.txt").write_text(f"Sample text {idx}", encoding="utf-8")

    progress: list[int] = []
    cancel_ev = threading.Event()

    def _on_progress(pct: int, _msg: str) -> None:
        progress.append(pct)
        if pct >= 30:
            cancel_ev.set()

    report = OdysseySimulator(
        SimulationConfig(
            target_dir=sandbox,
            cipher_name="rot13",
            mode=SimulationMode.NON_DESTRUCTIVE,
            lock_duration_seconds=0.0,
            require_consent=False,
            allow_non_vm=True,
        )
    ).run(guard, progress_cb=_on_progress, cancel_event=cancel_ev)

    assert report.cancelled is True
    assert progress and progress[0] >= 10
    assert not any(p.name.startswith(LOCKED_PREFIX) for p in sandbox.iterdir())
