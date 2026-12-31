"""Cross-platform real-time sandbox directory monitor (defensive polling)."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from odyssey.antivirus.scanner import AntivirusScanner
from odyssey.constants import DEFAULT_QUARANTINE_DIR, SANDBOX_MARKER_FILE, SNAPSHOT_DIR_NAME
from odyssey.logging_utils import utc_now_iso


@dataclass(frozen=True)
class WatchEvent:
    """Represents a filesystem change detected inside a monitored sandbox."""

    timestamp: str
    event_type: str
    file_path: str
    threats_found: int = 0
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


WatchCallback = Callable[[WatchEvent], None]


class SandboxWatcher:
    """Pure-Python cross-platform polling watcher for real-time Odyssey monitoring."""

    def __init__(
        self,
        target_dir: Path,
        *,
        quarantine_dir: Path | None = None,
        poll_interval: float = 0.75,
        scanner: AntivirusScanner | None = None,
    ) -> None:
        self._target = target_dir.resolve()
        self._quarantine_dir = (quarantine_dir or Path(DEFAULT_QUARANTINE_DIR)).resolve()
        self._poll_interval = max(0.25, poll_interval)
        self._scanner = scanner or AntivirusScanner(quarantine_dir=self._quarantine_dir)
        self._snapshot: dict[Path, tuple[int, int]] = {}
        self._stop_event = threading.Event()

    @property
    def target_dir(self) -> Path:
        return self._target

    def stop(self) -> None:
        """Signal the watcher loop to terminate cleanly."""
        self._stop_event.set()

    def reset(self) -> None:
        """Clear a previous stop signal before explicitly reusing a watcher."""
        self._stop_event.clear()

    def _capture_state(self) -> dict[Path, tuple[int, int]]:
        state: dict[Path, tuple[int, int]] = {}
        if not self._target.is_dir():
            return state
        stack: list[Path] = [self._target]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    entries = sorted(it, key=lambda e: e.name)
            except OSError:
                continue
            subdirs: list[Path] = []
            for entry in entries:
                name = entry.name
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if name == SNAPSHOT_DIR_NAME:
                            continue
                        sub_path = Path(entry.path).resolve()
                        if sub_path != self._quarantine_dir:
                            subdirs.append(sub_path)
                        continue
                    if name == SANDBOX_MARKER_FILE or not entry.is_file(follow_symlinks=False):
                        continue
                    stat = entry.stat(follow_symlinks=False)
                    state[Path(entry.path)] = (stat.st_mtime_ns, stat.st_size)
                except OSError:
                    continue
            stack.extend(reversed(subdirs))
        return state

    def seed_baseline(self) -> int:
        """Record initial directory state so only subsequent changes emit events."""
        self._snapshot = self._capture_state()
        return len(self._snapshot)

    def poll_once(self) -> list[WatchEvent]:
        """Compare current state against previous snapshot and return new events."""
        current = self._capture_state()
        events: list[WatchEvent] = []
        now = utc_now_iso()

        for path, sig in current.items():
            if path not in self._snapshot:
                events.append(self._inspect_change(now, "created", path))
            elif self._snapshot[path] != sig:
                events.append(self._inspect_change(now, "modified", path))

        for old_path in self._snapshot:
            if old_path not in current:
                events.append(
                    WatchEvent(
                        timestamp=now,
                        event_type="deleted",
                        file_path=str(old_path),
                        threats_found=0,
                        summary="File removed from monitored directory",
                    )
                )

        self._snapshot = current
        return events

    def _inspect_change(self, timestamp: str, event_type: str, file_path: Path) -> WatchEvent:
        """Inspect a newly created or modified file for Odyssey indicators."""
        from odyssey.models import ScanReport

        mini_report = ScanReport(scanned_roots=[str(self._target)], started_at=timestamp)
        self._scanner.scan_single_file(file_path, mini_report)
        if mini_report.findings:
            descriptions = "; ".join(f.description for f in mini_report.findings[:2])
            return WatchEvent(
                timestamp=timestamp,
                event_type=event_type,
                file_path=str(file_path),
                threats_found=len(mini_report.findings),
                summary=descriptions,
            )
        return WatchEvent(
            timestamp=timestamp,
            event_type=event_type,
            file_path=str(file_path),
            threats_found=0,
            summary="Clean file change",
        )

    def watch(
        self,
        callback: WatchCallback,
        *,
        duration_seconds: float | None = None,
    ) -> list[WatchEvent]:
        """Poll continuously until `stop()` is called or `duration_seconds` elapses."""
        if self._stop_event.is_set():
            return []
        self.seed_baseline()
        collected: list[WatchEvent] = []
        deadline = time.monotonic() + duration_seconds if duration_seconds is not None else None

        while not self._stop_event.is_set():
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                wait_time = min(self._poll_interval, remaining)
            else:
                wait_time = self._poll_interval
            if self._stop_event.wait(timeout=wait_time):
                break
            for event in self.poll_once():
                if len(collected) < 500:
                    collected.append(event)
                callback(event)
        return collected
