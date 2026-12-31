"""Thread-safe background controller with streaming progress and cooperative cancel."""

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
        self._cancel_event = threading.Event()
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

    def cancel_active(self) -> bool:
        """Request cooperative cancellation of the currently running background job."""
        with self._lock:
            if not self._busy:
                return False
            self._cancel_event.set()
        self._emit_progress(99, "Cancelling at next safe boundary...")
        return True

    def _on_log(self, category: str, message: str) -> None:
        if not self._shutting_down:
            self._events.put(GuiEvent(kind="log", payload=(category, message)))

    def shutdown(self) -> None:
        """Cancel active work, stop watcher, and unsubscribe logger on teardown."""
        with self._lock:
            self._shutting_down = True
            self._cancel_event.set()
        self._logger.unsubscribe(self._on_log)
        self.stop_watch()

    def _emit_progress(self, percent: int, status: str) -> None:
        if self._shutting_down:
            return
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
        """Start an asynchronous scan with streaming determinate progress."""
        with self._lock:
            if self._busy or self._shutting_down:
                return False
            self._busy = True
            cancel_ev = threading.Event()
            self._cancel_event = cancel_ev
            scanner = self._scanner

        def _worker() -> None:
            try:
                self._emit_progress(5, "Resolving target directories...")
                report = scanner.scan(
                    directories,
                    progress_cb=self._emit_progress,
                    cancel_event=cancel_ev,
                )
                status = (
                    f"Scan cancelled after {report.files_scanned} file(s)"
                    if report.cancelled
                    else f"Scan complete — {report.threats_detected} finding(s)"
                )
                self._emit_progress(100, status)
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
        """Start an asynchronous recovery job with streaming determinate progress."""
        with self._lock:
            if self._busy or self._shutting_down:
                return False
            self._busy = True
            cancel_ev = threading.Event()
            self._cancel_event = cancel_ev
            remediator = self._remediator

        def _worker() -> None:
            try:
                self._emit_progress(5, "Starting order-safe recovery...")
                report = remediator.recover(
                    target_dir,
                    restore_snapshot=True,
                    remove_artifacts=True,
                    quarantine_threats=quarantine_threats,
                    progress_cb=self._emit_progress,
                    cancel_event=cancel_ev,
                )
                status = "Recovery cancelled cleanly" if report.cancelled else "Recovery complete"
                self._emit_progress(100, status)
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
        """Run a sandboxed simulation asynchronously with streaming determinate progress."""
        with self._lock:
            if self._busy or self._shutting_down:
                return False
            self._busy = True
            cancel_ev = threading.Event()
            self._cancel_event = cancel_ev

        def _worker() -> None:
            try:
                self._emit_progress(5, "Verifying sandbox confinement...")
                guard = (
                    SandboxGuard.initialize(config.target_dir)
                    if init_sandbox
                    else SandboxGuard(config.target_dir, require_marker=True)
                )
                sim = OdysseySimulator(config, logger=self._logger)
                report = sim.run(
                    guard,
                    progress_cb=self._emit_progress,
                    cancel_event=cancel_ev,
                )
                status = (
                    f"Simulation {report.run_id} cancelled"
                    if report.cancelled
                    else f"Simulation {report.run_id} finished"
                )
                self._emit_progress(100, status)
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
            if self._watcher is not None or self._shutting_down:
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
            with self._lock:
                active = self._watch_token == my_token and not self._shutting_down
            if active:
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
            self._watcher = None
            if watcher is not None:
                self._watch_token += 1
        if watcher is not None:
            watcher.stop()
            if not self._shutting_down:
                self._events.put(GuiEvent(kind="watch_stopped", payload=None))
