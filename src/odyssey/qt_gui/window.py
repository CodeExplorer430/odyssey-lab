"""Main PySide6 (Qt 6) Sidebar Dashboard window for Odyssey Security Lab."""

from __future__ import annotations

import contextlib
from pathlib import Path

from PySide6.QtGui import QCloseEvent, QIcon, QResizeEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from odyssey.antivirus.watcher import WatchEvent
from odyssey.assets import get_icon_png_path
from odyssey.config import UserPreferences, load_preferences, save_preferences
from odyssey.constants import APP_NAME, APP_VERSION
from odyssey.gui.palettes import THEME_ORDER, THEMES, ThemePalette
from odyssey.models import RecoveryReport, ScanReport, SimulationConfig, SimulationReport
from odyssey.qt_gui.chrome import VIEW_ORDER, SidebarWidget, StatusBarWidget, TopBarWidget
from odyssey.qt_gui.command_palette import (
    CommandPaletteDialog,
    bind_workbench_shortcuts,
    build_workbench_commands,
)
from odyssey.qt_gui.feedback import FadeStackedWidget, QtToastOverlay
from odyssey.qt_gui.stylesheet import build_qss
from odyssey.qt_gui.view_about import AboutView
from odyssey.qt_gui.view_cipher_lab import CipherLabView
from odyssey.qt_gui.view_inspector import InspectorView
from odyssey.qt_gui.view_quarantine import QuarantineView
from odyssey.qt_gui.view_scanner import ScannerView
from odyssey.qt_gui.view_settings import SettingsView
from odyssey.qt_gui.view_simulator import SimulatorView
from odyssey.qt_gui.worker import QtLabWorker


class OdysseyQtWindow(QMainWindow):
    """Flagship 2026 PySide6 (Qt 6) native desktop workbench."""

    def __init__(
        self,
        *,
        initial_target: Path | None = None,
        quarantine_dir: Path | None = None,
        initial_theme: str | None = None,
        reduce_motion: bool | None = None,
        font_scale: float | None = None,
        config_path: Path | None = None,
    ) -> None:
        super().__init__()
        self._config_path = config_path
        self._prefs = load_preferences(config_path)
        self._prefs.apply_overrides(
            initial_target=initial_target,
            quarantine_dir=quarantine_dir,
            initial_theme=initial_theme,
            reduce_motion=reduce_motion,
            font_scale=font_scale,
        )

        self._theme_key = self._prefs.theme if self._prefs.theme in THEMES else "dark"
        self._font_scale = self._prefs.font_scale
        self._active_view = "scanner"
        self._last_finding_count = 0
        self._palette_dlg: CommandPaletteDialog | None = None
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1300, 840)
        self.setMinimumSize(1000, 680)
        icon_path = get_icon_png_path(size=256)
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self._worker = QtLabWorker(Path(self._prefs.quarantine_dir), parent=self)
        self._connect_worker()
        self._views: dict[str, QWidget] = {}
        self._build_ui()
        self.toasts = QtToastOverlay(self, self._palette)
        self.toasts.enabled = self._prefs.notifications_enabled
        self.toasts.reduce_motion = self._prefs.reduce_motion
        self._bind_shortcuts()
        self.apply_theme(self._theme_key)
        self.select_view("scanner")
        self.sidebar.set_badge("quarantine", self.quarantine_view.item_count())

    @property
    def _palette(self) -> ThemePalette:
        return THEMES[self._theme_key]

    @property
    def active_view(self) -> str:
        return self._active_view

    @property
    def theme_key(self) -> str:
        return self._theme_key

    def _connect_worker(self) -> None:
        w = self._worker
        w.log_emitted.connect(lambda lvl, msg: self.scanner_view.append_log(lvl, msg))
        w.progress_changed.connect(lambda pct, msg: self._status_bar.set_progress(pct, msg))
        w.scan_completed.connect(self._on_scan_done)
        w.recovery_completed.connect(self._on_recovery_done)
        w.simulation_completed.connect(self._on_sim_done)
        w.watch_event_received.connect(self._on_watch_event)
        w.watch_stopped.connect(self._on_watch_stopped)
        w.error_occurred.connect(lambda m: self._notify("Operation Error", m, "error"))
        w.busy_changed.connect(self._on_busy)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = SidebarWidget(
            self._palette,
            collapsed=self._prefs.sidebar_collapsed,
            font_scale=self._font_scale,
            reduce_motion=self._prefs.reduce_motion,
        )
        self.sidebar.view_selected.connect(self.select_view)
        self.sidebar.cycle_theme_requested.connect(self._cycle_theme)
        self.sidebar.collapse_toggled.connect(self._on_sidebar_toggled)
        body.addWidget(self.sidebar)

        right = QWidget()
        r_col = QVBoxLayout(right)
        r_col.setContentsMargins(0, 0, 0, 0)
        r_col.setSpacing(0)

        self.top_bar = TopBarWidget(self._prefs.preferred_sandbox_dir, self._palette)
        self.top_bar.browse_requested.connect(self._browse_sandbox)
        self.top_bar.recent_selected.connect(self._on_recent_selected)
        r_col.addWidget(self.top_bar)

        self._stack = FadeStackedWidget()
        self._stack.reduce_motion = self._prefs.reduce_motion
        self._build_views()
        r_col.addWidget(self._stack, 1)
        body.addWidget(right, 1)
        outer.addLayout(body, 1)

        self._status_bar = StatusBarWidget(self._palette)
        self._status_bar.command_palette_requested.connect(self.open_command_palette)
        outer.addWidget(self._status_bar)
        self._refresh_recent_combo()

    def _build_views(self) -> None:
        self.scanner_view = ScannerView(
            palette=self._palette,
            default_view_mode=self._prefs.report_view_mode,
            on_scan=self._on_scan,
            on_recover=self._on_recover,
            on_toggle_watch=self._on_toggle_watch,
            on_notify=self._notify,
        )
        self.scanner_view.reduce_motion = self._prefs.reduce_motion
        self.scanner_view.inspect_in_cipher_lab.connect(self._open_in_cipher_lab)
        self.quarantine_view = QuarantineView(
            palette=self._palette, quarantine=self._worker.quarantine, on_notify=self._notify
        )
        self.quarantine_view.vault_changed.connect(
            lambda cnt: self.sidebar.set_badge("quarantine", cnt)
        )
        self.simulator_view = SimulatorView(
            palette=self._palette,
            default_cipher=self._prefs.default_cipher,
            default_mode=self._prefs.default_mode,
            default_recursive=self._prefs.recursive_default,
            default_view_mode=self._prefs.report_view_mode,
            get_target=self._get_target,
            on_run=self._on_run_sim,
            on_notify=self._notify,
        )
        self.simulator_view.sandbox_initialized.connect(self.top_bar.refresh_sandbox_status)
        self.cipher_view = CipherLabView(
            palette=self._palette, on_notify=self._notify, reduce_motion=self._prefs.reduce_motion
        )
        self.inspector_view = InspectorView(
            palette=self._palette, get_target=self._get_target, on_notify=self._notify
        )
        self.settings_view = SettingsView(
            palette=self._palette,
            prefs=self._prefs,
            on_preview_theme=self.apply_theme,
            on_preview_scale=self._set_font_scale,
            on_save=self._save_settings,
            on_reset=self._reset_settings,
            config_path=self._config_path,
        )
        self._views = {
            "scanner": self.scanner_view,
            "quarantine": self.quarantine_view,
            "simulator": self.simulator_view,
            "cipher_lab": self.cipher_view,
            "inspector": self.inspector_view,
            "settings": self.settings_view,
            "about": AboutView(palette=self._palette),
        }
        for key in VIEW_ORDER:
            self._stack.addWidget(self._views[key])

    def _bind_shortcuts(self) -> None:
        bind_workbench_shortcuts(
            self,
            select_view=self.select_view,
            on_scan=self._on_scan,
            on_recover=self._on_recover,
            on_cycle_theme=self._cycle_theme,
            on_toggle_sidebar=self.sidebar.toggle_collapsed,
            on_open_palette=self.open_command_palette,
            on_scale_delta=lambda d: self._set_font_scale(self._font_scale + d),
            on_scale_reset=lambda: self._set_font_scale(1.0),
        )

    def open_command_palette(self) -> CommandPaletteDialog:
        if self._palette_dlg is not None:
            with contextlib.suppress(RuntimeError):
                self._palette_dlg.close()
            self._palette_dlg = None
        cmds = build_workbench_commands(
            select_view=self.select_view,
            apply_theme=self._commit_theme,
            on_scan=self._on_scan,
            on_recover=self._on_recover,
            on_toggle_watch=self._on_toggle_watch,
            on_toggle_sidebar=self.sidebar.toggle_collapsed,
            on_reset_scale=lambda: self._set_font_scale(1.0),
        )
        dlg = CommandPaletteDialog(
            cmds, palette=self._palette, font_scale=self._font_scale, parent=self
        )
        dlg.destroyed.connect(lambda _o=None, d=dlg: self._clear_palette_dlg(d))
        self._palette_dlg = dlg
        dlg.open_centered()
        return dlg

    def _clear_palette_dlg(self, dlg: CommandPaletteDialog) -> None:
        if self._palette_dlg is dlg:
            self._palette_dlg = None

    def _commit_theme(self, theme_key: str) -> None:
        self.apply_theme(theme_key)
        self._prefs.theme = self._theme_key
        save_preferences(self._prefs, self._config_path)
        self._notify("Theme Changed", f"Switched to {self._palette.display_name}.", "info")

    def select_view(self, key: str) -> None:
        if key not in self._views:
            return
        self._active_view = key
        self.sidebar.set_active(key)
        self.top_bar.set_view(key)
        self._stack.set_current_smooth(self._views[key])
        if key == "inspector":
            self.inspector_view.refresh()
        elif key == "quarantine":
            self.quarantine_view.refresh()

    def apply_theme(self, theme_key: str) -> None:
        if theme_key not in THEMES:
            return
        self._theme_key = theme_key
        pal = self._palette
        self.setStyleSheet(build_qss(pal, self._font_scale))
        self.sidebar.apply_palette(pal)
        self.top_bar.apply_palette(pal)
        self._status_bar.apply_palette(pal)
        self.toasts.apply_palette(pal)

        for view in self._views.values():
            if hasattr(view, "apply_palette"):
                view.apply_palette(pal)
        self._status_bar.set_status(f"Active theme: {pal.display_name}")

    def _open_in_cipher_lab(self, ciphertext: str, source_name: str) -> None:
        self.select_view("cipher_lab")
        self.cipher_view.load_ciphertext(ciphertext, source_name)

    def _cycle_theme(self) -> None:
        idx = (THEME_ORDER.index(self._theme_key) + 1) % len(THEME_ORDER)
        self._commit_theme(THEME_ORDER[idx])

    def _on_sidebar_toggled(self, collapsed: bool) -> None:
        self._prefs.sidebar_collapsed = collapsed
        save_preferences(self._prefs, self._config_path)

    def _set_font_scale(self, scale: float) -> None:
        self._font_scale = round(max(0.9, min(1.4, scale)), 2)
        self._prefs.font_scale = self._font_scale
        save_preferences(self._prefs, self._config_path)
        self.sidebar.set_font_scale(self._font_scale)
        self.settings_view.sync_font_scale(self._font_scale)
        self.apply_theme(self._theme_key)
        self._status_bar.set_status(f"Text scale: {int(self._font_scale * 100)}%")

    def _refresh_recent_combo(self) -> None:
        paths = list(
            dict.fromkeys([self._prefs.preferred_sandbox_dir, *self._prefs.recent_sandbox_dirs])
        )
        self.top_bar.set_recent_paths(paths)

    def _record_sandbox_path(self, path: Path | str) -> None:
        self._prefs.record_sandbox(path)
        save_preferences(self._prefs, self._config_path)
        self._refresh_recent_combo()
        self.settings_view.sync_sandbox_dir(self._prefs.preferred_sandbox_dir)

    def _on_recent_selected(self, chosen: str) -> None:
        self.top_bar.set_target_text(chosen)
        self._record_sandbox_path(chosen)
        self.inspector_view.refresh()
        self._notify("Sandbox Selected", f"Active sandbox: {Path(chosen).name}", "info")

    def _get_target(self) -> Path:
        raw = self.top_bar.target_text()
        return Path(raw) if raw else Path(self._prefs.preferred_sandbox_dir)

    def _browse_sandbox(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select Sandbox Directory", str(self._get_target())
        )
        if chosen:
            self.top_bar.set_target_text(chosen)
            self._record_sandbox_path(chosen)
            self.inspector_view.refresh()
            self._notify("Sandbox Saved", f"Remembered {Path(chosen).name}.", "success")

    def _apply_motion_prefs(self) -> None:
        rm = self._prefs.reduce_motion
        self._stack.reduce_motion = self.sidebar.reduce_motion = self.scanner_view.reduce_motion = (
            rm
        )
        self.cipher_view.set_reduce_motion(rm)
        self.settings_view.set_reduce_motion(rm)
        self.toasts.enabled, self.toasts.reduce_motion = self._prefs.notifications_enabled, rm
        self._status_bar.set_spinning(
            self._worker.is_busy or self._worker.is_watching, reduce_motion=rm
        )

    def _save_settings(self, updated: UserPreferences, *, notify: bool = True) -> None:
        updated.recent_sandbox_dirs = list(self._prefs.recent_sandbox_dirs)
        updated.sidebar_collapsed = self._prefs.sidebar_collapsed
        updated.record_sandbox(updated.preferred_sandbox_dir)
        self._prefs = updated
        save_preferences(self._prefs, self._config_path)
        self.top_bar.set_target_text(self._prefs.preferred_sandbox_dir)
        self._refresh_recent_combo()
        self._apply_motion_prefs()
        self._font_scale = self._prefs.font_scale
        self.sidebar.set_font_scale(self._font_scale)
        self.apply_theme(self._prefs.theme)
        self._worker.set_quarantine_dir(Path(self._prefs.quarantine_dir))
        self.quarantine_view.set_quarantine(self._worker.quarantine)
        self.scanner_view.set_default_view_mode(self._prefs.report_view_mode)
        self.simulator_view.set_defaults(
            cipher=self._prefs.default_cipher,
            mode=self._prefs.default_mode,
            recursive=self._prefs.recursive_default,
            view_mode=self._prefs.report_view_mode,
        )
        if notify:
            self._notify("Settings Saved", "Preferences persisted for future sessions.", "success")

    def _reset_settings(self) -> None:
        self._prefs = UserPreferences()
        self.sidebar.set_collapsed(False, animate=False)
        self.settings_view.load_from_prefs(self._prefs)
        self._save_settings(self._prefs, notify=False)
        self._notify("Settings Reset", "Restored default Odyssey preferences.", "info")

    def _notify(self, title: str, message: str, level: str = "info") -> None:
        self.toasts.show_toast(title, message, level=level)
        self._status_bar.set_status(f"{title}: {message}")

    def _guard_busy(self) -> bool:
        if not self._worker.is_busy:
            return False
        self._notify("Busy", "Wait for the active operation to complete.", "info")
        return True

    def _on_scan(self) -> None:
        if self._guard_busy():
            return
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        self._record_sandbox_path(target)
        self._worker.start_scan([target])

    def _on_recover(self) -> None:
        if self._guard_busy():
            return
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        reply = QMessageBox.question(
            self, "Confirm Recovery", f"Recover, decrypt, disinfect, and clean:\n{target}?"
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._worker.start_recovery(target, quarantine_threats=True)

    def _on_run_sim(self, config: SimulationConfig, init_sandbox: bool) -> None:
        if self._guard_busy():
            return
        self._record_sandbox_path(config.target_dir)
        self._worker.start_simulation(config, init_sandbox=init_sandbox)

    def _on_toggle_watch(self) -> None:
        if self._worker.is_watching:
            self._worker.stop_watch()
            self.scanner_view.set_watching(False)
            self._notify("Monitor Stopping", "Stopping live sandbox watcher...", "info")
            return
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        if self._worker.start_watch(target, poll_interval=self._prefs.watch_interval):
            self.scanner_view.set_watching(True)
            self.sidebar.set_badge("scanner", live=True)
            self._status_bar.set_spinning(True, reduce_motion=self._prefs.reduce_motion)
            self._notify("Watch Active", f"Monitoring {target.name} in real time.", "info")

    def _on_busy(self, busy: bool) -> None:
        self.scanner_view.set_busy(busy)
        self.simulator_view.set_busy(busy)
        self._status_bar.set_spinning(
            busy or self._worker.is_watching, reduce_motion=self._prefs.reduce_motion
        )

    def _on_scan_done(self, report: ScanReport) -> None:
        self._last_finding_count = report.threats_detected
        self.scanner_view.display_report(report)
        self.sidebar.set_badge("scanner", report.threats_detected, live=self._worker.is_watching)
        self.top_bar.refresh_sandbox_status()
        self.inspector_view.refresh()
        lvl = "warning" if report.threats_detected > 0 else "success"
        msg = f"Scanned {report.files_scanned} file(s); {report.threats_detected} finding(s)."
        self._notify("Scan Complete", msg, lvl)

    def _on_recovery_done(self, rec: RecoveryReport) -> None:
        self._last_finding_count = 0
        self.scanner_view.clear_results()
        self.sidebar.set_badge("scanner", 0, live=self._worker.is_watching)
        self.quarantine_view.refresh()
        self.top_bar.refresh_sandbox_status()
        self.inspector_view.refresh()
        snap = rec.snapshot_files_restored
        quar = rec.files_quarantined
        self._notify(
            "Recovery Complete", f"Restored {snap} snapshot(s), quarantined {quar}.", "success"
        )

    def _on_sim_done(self, sim_rep: SimulationReport) -> None:
        self.simulator_view.display_report(sim_rep)
        self.top_bar.refresh_sandbox_status()
        self.inspector_view.refresh()
        cnt = sim_rep.files_encrypted
        self._notify(
            "Simulation Complete",
            f"Created {cnt} encrypted artifact(s) ({sim_rep.cipher_name.upper()}).",
            "success",
        )

    def _on_watch_event(self, event: WatchEvent) -> None:
        self.scanner_view.append_watch_event(event)
        if event.threats_found > 0:
            name = Path(event.file_path).name
            self._notify("Threat Detected", f"{name}: {event.summary}", "warning")

    def _on_watch_stopped(self) -> None:
        self.scanner_view.set_watching(False)
        self.sidebar.set_badge("scanner", self._last_finding_count, live=False)
        self._status_bar.set_spinning(self._worker.is_busy, reduce_motion=self._prefs.reduce_motion)
        self._status_bar.set_status("Ready")

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toasts"):
            self.toasts.reposition()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._status_bar.set_spinning(False)
        self._worker.blockSignals(True)
        self._worker.shutdown()
        super().closeEvent(event)
