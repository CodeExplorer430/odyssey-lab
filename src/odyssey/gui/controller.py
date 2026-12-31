"""Thread-safe background controller with determinate progress events."""

from __future__ import annotations

import queue
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.antivirus.remediation import AntivirusRemediator
from odyssey.antivirus.scanner import AntivirusScanner
from odyssey.antivirus.watcher import SandboxWatcher, WatchEvent
from odyssey.logging_utils import EventLogger
from odyssey.models import SimulationConfig
from odyssey.safety.sandbox import SandboxGuard
from odyssey.simulator.engine import OdysseySimulator


@dataclass(frozen=True)
class GuiEvent:
    """Typed event passed safely from worker threads to the Tk main thread."""

    kind: str
    payload: Any


class GuiController:
    """Dispatches async scan, recovery, simulation, and watch jobs safely."""

    def __init__(self, quarantine_dir: Path) -> None:
        self._events: queue.Queue[GuiEvent] = queue.Queue()
        self._logger = EventLogger("odyssey.gui")
        self._logger.subscribe(self._on_log)
        self._quarantine = QuarantineManager(quarantine_dir=quarantine_dir, logger=self._logger)
        self._scanner = AntivirusScanner(quarantine_dir=quarantine_dir, logger=self._logger)
        self._remediator = AntivirusRemediator(quarantine=self._quarantine, logger=self._logger)
        self._busy = False
        self._lock = threading.Lock()
        self._watcher: SandboxWatcher | None = None
        self._watch_token = 0
        self._shutting_down = False

    @property
    def quarantine(self) -> QuarantineManager:
        with self._lock:
            return self._quarantine

    def set_quarantine_dir(self, quarantine_dir: Path) -> None:
        """Update quarantine vault directory cleanly when user changes settings."""
        with self._lock:
            self._quarantine = QuarantineManager(quarantine_dir=quarantine_dir, logger=self._logger)
            self._scanner = AntivirusScanner(quarantine_dir=quarantine_dir, logger=self._logger)
            self._remediator = AntivirusRemediator(quarantine=self._quarantine, logger=self._logger)

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    @property
    def is_watching(self) -> bool:
        with self._lock:
            return self._watcher is not None

    def _on_log(self, category: str, message: str) -> None:
        if not self._shutting_down:
            self._events.put(GuiEvent(kind="log", payload=(category, message)))

    def shutdown(self) -> None:
        """Stop active watcher and unsubscribe logger during window teardown."""
        self._shutting_down = True
        self._logger.unsubscribe(self._on_log)
        self.stop_watch()

    def _emit_progress(self, percent: int, status: str) -> None:
        clamped = max(0, min(100, percent))
        self._events.put(GuiEvent(kind="progress", payload=(clamped, status)))

    def drain_events(self) -> list[GuiEvent]:
        """Non-blockingly drain all pending worker events on the UI thread."""
        drained: list[GuiEvent] = []
        while True:
            try:
                drained.append(self._events.get_nowait())
            except queue.Empty:
                break
        return drained

    def start_scan(self, directories: list[Path]) -> bool:
        """Start an asynchronous scan with phased determinate progress."""
        with self._lock:
            if self._busy:
                return False
            self._busy = True
            scanner = self._scanner

        def _worker() -> None:
            try:
                self._emit_progress(15, "Resolving target directories...")
                self._emit_progress(45, "Scanning files, signatures, and cipher heuristics...")
                report = scanner.scan(directories)
                self._emit_progress(100, f"Scan complete — {report.threats_detected} finding(s)")
                self._events.put(GuiEvent(kind="scan_complete", payload=report))
            except Exception as exc:
                self._emit_progress(0, "Scan failed")
                self._events.put(GuiEvent(kind="error", payload=str(exc)))
            finally:
                with self._lock:
                    self._busy = False
                self._events.put(GuiEvent(kind="idle", payload=None))

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def start_recovery(self, target_dir: Path, *, quarantine_threats: bool = True) -> bool:
        """Start an asynchronous recovery job with determinate progress."""
        with self._lock:
            if self._busy:
                return False
            self._busy = True
            remediator = self._remediator

        def _worker() -> None:
            try:
                self._emit_progress(20, "Unlocking files and checking sandbox snapshots...")
                self._emit_progress(60, "Decrypting, disinfecting, and cleaning artifacts...")
                report = remediator.recover(
                    target_dir,
                    restore_snapshot=True,
                    remove_artifacts=True,
                    quarantine_threats=quarantine_threats,
                )
                self._emit_progress(100, "Recovery complete")
                self._events.put(GuiEvent(kind="recovery_complete", payload=report))
            except Exception as exc:
                self._emit_progress(0, "Recovery failed")
                self._events.put(GuiEvent(kind="error", payload=str(exc)))
            finally:
                with self._lock:
                    self._busy = False
                self._events.put(GuiEvent(kind="idle", payload=None))

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def start_simulation(self, config: SimulationConfig, *, init_sandbox: bool = False) -> bool:
        """Run a sandboxed simulation asynchronously with determinate progress."""
        with self._lock:
            if self._busy:
                return False
            self._busy = True

        def _worker() -> None:
            try:
                self._emit_progress(15, "Verifying sandbox confinement...")
                guard = (
                    SandboxGuard.initialize(config.target_dir)
                    if init_sandbox
                    else SandboxGuard(config.target_dir, require_marker=True)
                )
                self._emit_progress(50, f"Running {config.cipher_name.upper()} simulation...")
                sim = OdysseySimulator(config, logger=self._logger)
                report = sim.run(guard)
                self._emit_progress(100, f"Simulation {report.run_id} finished")
                self._events.put(GuiEvent(kind="sim_complete", payload=report))
            except Exception as exc:
                self._emit_progress(0, "Simulation failed")
                self._events.put(GuiEvent(kind="error", payload=str(exc)))
            finally:
                with self._lock:
                    self._busy = False
                self._events.put(GuiEvent(kind="idle", payload=None))

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def start_watch(self, target_dir: Path, *, poll_interval: float = 0.75) -> bool:
        """Start real-time background polling watch on `target_dir`."""
        with self._lock:
            if self._watcher is not None:
                return False
            self._watch_token += 1
            my_token = self._watch_token
            watcher = SandboxWatcher(
                target_dir,
                quarantine_dir=self._quarantine.quarantine_dir,
                poll_interval=poll_interval,
            )
            self._watcher = watcher

        def _on_event(event: WatchEvent) -> None:
            self._events.put(GuiEvent(kind="watch_event", payload=event))

        def _worker() -> None:
            try:
                self._events.put(GuiEvent(kind="status", payload=f"Watching {target_dir.name}..."))
                watcher.watch(_on_event)
            except Exception as exc:
                self._events.put(GuiEvent(kind="error", payload=str(exc)))
            finally:
                emit_stop = False
                with self._lock:
                    if self._watcher is watcher and self._watch_token == my_token:
                        self._watcher = None
                        emit_stop = True
                if emit_stop:
                    self._events.put(GuiEvent(kind="watch_stopped", payload=None))

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def stop_watch(self) -> None:
        """Stop the active background sandbox watcher if running."""
        with self._lock:
            watcher = self._watcher
        if watcher is not None:
            watcher.stop()
