"""Qt-native thread-safe background job controller using QObject signals."""

from __future__ import annotations

import contextlib
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.antivirus.remediation import AntivirusRemediator
from odyssey.antivirus.scanner import AntivirusScanner
from odyssey.antivirus.watcher import SandboxWatcher, WatchEvent
from odyssey.logging_utils import EventLogger
from odyssey.models import SimulationConfig
from odyssey.safety.sandbox import SandboxGuard
from odyssey.simulator.engine import OdysseySimulator


class QtLabWorker(QObject):
    """Runs scan, simulation, recovery, and watch jobs off the Qt main thread."""

    log_emitted = Signal(str, str)
    progress_changed = Signal(int, str)
    scan_completed = Signal(object)
    recovery_completed = Signal(object)
    simulation_completed = Signal(object)
    watch_event_received = Signal(object)
    watch_stopped = Signal()
    error_occurred = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, quarantine_dir: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._logger = EventLogger("odyssey.qt_gui")
        self._logger.subscribe(self._on_log)
        self._quarantine = QuarantineManager(quarantine_dir=quarantine_dir, logger=self._logger)
        self._scanner = AntivirusScanner(quarantine_dir=quarantine_dir, logger=self._logger)
        self._remediator = AntivirusRemediator(quarantine=self._quarantine, logger=self._logger)
        self._lock = threading.Lock()
        self._busy = False
        self._shutting_down = False
        self._watcher: SandboxWatcher | None = None
        self._watch_token = 0

    @property
    def quarantine(self) -> QuarantineManager:
        with self._lock:
            return self._quarantine

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    @property
    def is_watching(self) -> bool:
        with self._lock:
            return self._watcher is not None

    def set_quarantine_dir(self, quarantine_dir: Path) -> None:
        with self._lock:
            self._quarantine = QuarantineManager(quarantine_dir=quarantine_dir, logger=self._logger)
            self._scanner = AntivirusScanner(quarantine_dir=quarantine_dir, logger=self._logger)
            self._remediator = AntivirusRemediator(quarantine=self._quarantine, logger=self._logger)

    def shutdown(self) -> None:
        """Unsubscribe logger, stop active watcher, and suppress late signal emits."""
        with self._lock:
            self._shutting_down = True
            self._watch_token += 1
            watcher = self._watcher
            self._watcher = None
        self._logger.unsubscribe(self._on_log)
        if watcher is not None:
            watcher.stop()

    def _safe_emit(self, signal: Any, *args: object) -> None:
        if self._shutting_down:
            return
        with contextlib.suppress(RuntimeError):
            signal.emit(*args)

    def _on_log(self, category: str, message: str) -> None:
        self._safe_emit(self.log_emitted, category, message)

    def _acquire_busy(self) -> bool:
        with self._lock:
            if self._busy or self._shutting_down:
                return False
            self._busy = True
        self._safe_emit(self.busy_changed, True)
        return True

    def _release_busy(self) -> None:
        with self._lock:
            self._busy = False
        self._safe_emit(self.busy_changed, False)

    def start_scan(self, directories: list[Path]) -> bool:
        if not self._acquire_busy():
            return False
        with self._lock:
            scanner = self._scanner

        def _run() -> None:
            try:
                self._safe_emit(self.progress_changed, 15, "Resolving target directories...")
                self._safe_emit(
                    self.progress_changed, 45, "Scanning files, signatures & cipher heuristics..."
                )
                report = scanner.scan(directories)
                self._safe_emit(
                    self.progress_changed,
                    100,
                    f"Scan complete — {report.threats_detected} finding(s)",
                )
                self._safe_emit(self.scan_completed, report)
            except Exception as exc:
                self._safe_emit(self.progress_changed, 0, "Scan failed")
                self._safe_emit(self.error_occurred, str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_recovery(self, target_dir: Path, *, quarantine_threats: bool = True) -> bool:
        if not self._acquire_busy():
            return False
        with self._lock:
            remediator = self._remediator

        def _run() -> None:
            try:
                self._safe_emit(
                    self.progress_changed, 20, "Unlocking files & verifying snapshots..."
                )
                self._safe_emit(
                    self.progress_changed, 65, "Decrypting, disinfecting & cleaning artifacts..."
                )
                report = remediator.recover(
                    target_dir,
                    restore_snapshot=True,
                    remove_artifacts=True,
                    quarantine_threats=quarantine_threats,
                )
                self._safe_emit(self.progress_changed, 100, "Recovery complete")
                self._safe_emit(self.recovery_completed, report)
            except Exception as exc:
                self._safe_emit(self.progress_changed, 0, "Recovery failed")
                self._safe_emit(self.error_occurred, str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_simulation(self, config: SimulationConfig, *, init_sandbox: bool = False) -> bool:
        if not self._acquire_busy():
            return False

        def _run() -> None:
            try:
                self._safe_emit(self.progress_changed, 15, "Checking sandbox confinement...")
                guard = (
                    SandboxGuard.initialize(config.target_dir)
                    if init_sandbox
                    else SandboxGuard(config.target_dir, require_marker=True)
                )
                self._safe_emit(
                    self.progress_changed, 55, f"Running {config.cipher_name.upper()} simulation..."
                )
                report = OdysseySimulator(config, logger=self._logger).run(guard)
                self._safe_emit(self.progress_changed, 100, f"Simulation {report.run_id} finished")
                self._safe_emit(self.simulation_completed, report)
            except Exception as exc:
                self._safe_emit(self.progress_changed, 0, "Simulation failed")
                self._safe_emit(self.error_occurred, str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_watch(self, target_dir: Path, *, poll_interval: float = 0.75) -> bool:
        with self._lock:
            if self._watcher is not None or self._shutting_down:
                return False
            q_dir = self._quarantine.quarantine_dir
            watcher = SandboxWatcher(
                target_dir,
                quarantine_dir=q_dir,
                poll_interval=poll_interval,
            )
            self._watch_token += 1
            my_token = self._watch_token
            self._watcher = watcher

        def _on_event(event: WatchEvent) -> None:
            with self._lock:
                active = self._watch_token == my_token and not self._shutting_down
            if active:
                self._safe_emit(self.watch_event_received, event)

        def _run() -> None:
            try:
                watcher.watch(_on_event)
            except Exception as exc:
                self._safe_emit(self.error_occurred, str(exc))
            finally:
                should_emit = False
                with self._lock:
                    if self._watcher is watcher and self._watch_token == my_token:
                        self._watcher = None
                        should_emit = True
                if should_emit:
                    self._safe_emit(self.watch_stopped)

        threading.Thread(target=_run, daemon=True).start()
        return True

    def stop_watch(self) -> None:
        with self._lock:
            watcher = self._watcher
            self._watcher = None
            if watcher is not None:
                self._watch_token += 1
        if watcher is not None:
            watcher.stop()
            self._safe_emit(self.watch_stopped)
