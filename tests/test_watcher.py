"""Tests for real-time cross-platform SandboxWatcher."""

from __future__ import annotations

from pathlib import Path

from odyssey.antivirus import SandboxWatcher, WatchEvent
from odyssey.constants import ENCRYPTED_SUFFIX, VIRUS_SIGNATURE


def test_sandbox_watcher_detects_create_modify_and_delete(
    sandbox_dir: Path, tmp_path: Path
) -> None:
    watcher = SandboxWatcher(sandbox_dir, quarantine_dir=tmp_path / "q", poll_interval=0.25)
    initial_count = watcher.seed_baseline()
    assert initial_count == 2

    # Clean file creation
    clean_file = sandbox_dir / "fresh.txt"
    clean_file.write_text("Ordinary clean student text", encoding="utf-8")
    events1 = watcher.poll_once()
    assert len(events1) == 1
    assert events1[0].event_type == "created"
    assert events1[0].threats_found == 0

    # Odyssey encrypted threat creation
    threat = sandbox_dir / f"sample{ENCRYPTED_SUFFIX}.txt"
    threat.write_text(
        f"=== ENCRYPTED .TXT CONTENT ===\n<!-- {VIRUS_SIGNATURE} -->", encoding="utf-8"
    )
    events2 = watcher.poll_once()
    assert len(events2) == 1
    assert events2[0].event_type == "created"
    assert events2[0].threats_found >= 1

    # File modification
    clean_file.write_text("Updated clean student text with extra bytes", encoding="utf-8")
    events3 = watcher.poll_once()
    assert any(e.event_type == "modified" and e.file_path.endswith("fresh.txt") for e in events3)

    # File deletion
    threat.unlink()
    events4 = watcher.poll_once()
    assert any(e.event_type == "deleted" and ENCRYPTED_SUFFIX in e.file_path for e in events4)


def test_sandbox_watcher_duration_loop_exits_cleanly(sandbox_dir: Path, tmp_path: Path) -> None:
    watcher = SandboxWatcher(sandbox_dir, quarantine_dir=tmp_path / "q", poll_interval=0.25)
    seen: list[WatchEvent] = []
    watcher.watch(seen.append, duration_seconds=0.3)
    assert isinstance(seen, list)
