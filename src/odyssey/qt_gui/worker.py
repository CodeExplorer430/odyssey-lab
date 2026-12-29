"""Qt-native thread-safe background job controller using QObject signals."""

from __future__ import annotations

import threading
from pathlib import Path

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
        self._watcher: SandboxWatcher | None = None

    @property
    def quarantine(self) -> QuarantineManager:
        return self._quarantine

    @property
    def is_watching(self) -> bool:
        return self._watcher is not None

    def set_quarantine_dir(self, quarantine_dir: Path) -> None:
        self._quarantine = QuarantineManager(quarantine_dir=quarantine_dir, logger=self._logger)
        self._scanner = AntivirusScanner(quarantine_dir=quarantine_dir, logger=self._logger)
        self._remediator = AntivirusRemediator(quarantine=self._quarantine, logger=self._logger)

    def _on_log(self, category: str, message: str) -> None:
        self.log_emitted.emit(category, message)

    def _acquire_busy(self) -> bool:
        with self._lock:
            if self._busy:
                return False
            self._busy = True
        self.busy_changed.emit(True)
        return True

    def _release_busy(self) -> None:
        with self._lock:
            self._busy = False
        self.busy_changed.emit(False)

    def start_scan(self, directories: list[Path]) -> bool:
        if not self._acquire_busy():
            return False

        def _run() -> None:
            try:
                self.progress_changed.emit(15, "Resolving target directories...")
                self.progress_changed.emit(45, "Scanning files, signatures & cipher heuristics...")
                report = self._scanner.scan(directories)
                self.progress_changed.emit(
                    100, f"Scan complete — {report.threats_detected} finding(s)"
                )
                self.scan_completed.emit(report)
            except Exception as exc:
                self.error_occurred.emit(str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_recovery(self, target_dir: Path, *, quarantine_threats: bool = True) -> bool:
        if not self._acquire_busy():
            return False

        def _run() -> None:
            try:
                self.progress_changed.emit(20, "Unlocking files & verifying snapshots...")
                self.progress_changed.emit(65, "Decrypting, disinfecting & cleaning artifacts...")
                report = self._remediator.recover(
                    target_dir,
                    restore_snapshot=True,
                    remove_artifacts=True,
                    quarantine_threats=quarantine_threats,
                )
                self.progress_changed.emit(100, "Recovery complete")
                self.recovery_completed.emit(report)
            except Exception as exc:
                self.error_occurred.emit(str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_simulation(self, config: SimulationConfig, *, init_sandbox: bool = False) -> bool:
        if not self._acquire_busy():
            return False

        def _run() -> None:
            try:
                self.progress_changed.emit(15, "Checking sandbox confinement...")
                guard = (
                    SandboxGuard.initialize(config.target_dir)
                    if init_sandbox
                    else SandboxGuard(config.target_dir, require_marker=True)
                )
                self.progress_changed.emit(
                    55, f"Running {config.cipher_name.upper()} simulation..."
                )
                report = OdysseySimulator(config, logger=self._logger).run(guard)
                self.progress_changed.emit(100, f"Simulation {report.run_id} finished")
                self.simulation_completed.emit(report)
            except Exception as exc:
                self.error_occurred.emit(str(exc))
            finally:
                self._release_busy()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def start_watch(self, target_dir: Path, *, poll_interval: float = 0.75) -> bool:
        if self._watcher is not None:
            return False
        watcher = SandboxWatcher(
            target_dir,
            quarantine_dir=self._quarantine.quarantine_dir,
            poll_interval=poll_interval,
        )
        self._watcher = watcher

        def _on_event(event: WatchEvent) -> None:
            self.watch_event_received.emit(event)

        def _run() -> None:
            try:
                watcher.watch(_on_event)
            except Exception as exc:
                self.error_occurred.emit(str(exc))
            finally:
                self._watcher = None
                self.watch_stopped.emit()

        threading.Thread(target=_run, daemon=True).start()
        return True

    def stop_watch(self) -> None:
        if self._watcher is not None:
            self._watcher.stop()
