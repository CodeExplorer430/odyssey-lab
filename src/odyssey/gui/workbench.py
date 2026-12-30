"""Left Sidebar Navigation Dashboard for Odyssey Security Lab."""

from __future__ import annotations

import contextlib
import sys
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from odyssey.assets import get_ico_path, get_icon_png_path
from odyssey.config import UserPreferences, load_preferences, save_preferences
from odyssey.constants import APP_NAME, APP_VERSION
from odyssey.gui.animations import MotionManager
from odyssey.gui.chrome import ContextHeaderBar, StatusBar, build_recent_options
from odyssey.gui.controller import GuiController
from odyssey.gui.controls import PopupRegistry
from odyssey.gui.feedback import ToastManager
from odyssey.gui.sidebar import VIEW_ORDER, VIEW_TITLES, NavigationSidebar
from odyssey.gui.tab_about import AboutTab
from odyssey.gui.tab_cipher_lab import CipherLabTab
from odyssey.gui.tab_inspector import InspectorTab
from odyssey.gui.tab_quarantine import QuarantineTab
from odyssey.gui.tab_scanner import ScannerTab
from odyssey.gui.tab_settings import SettingsView
from odyssey.gui.tab_simulator import SimulatorTab
from odyssey.gui.theme import THEME_ORDER, THEMES, ThemePalette, apply_ttk_theme
from odyssey.models import RecoveryReport, ScanReport, SimulationConfig, SimulationReport

_SANDBOX_AWARE_VIEWS: frozenset[str] = frozenset({"scanner", "simulator", "inspector"})


class OdysseyWorkbenchGUI:
    """Modern Left Sidebar Dashboard with persistent settings, toasts, and focus-safe popups."""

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
        self._config_path = config_path
        self._prefs = load_preferences(config_path)
        if initial_target is not None:
            self._prefs.record_sandbox(initial_target)
        if quarantine_dir is not None:
            self._prefs.quarantine_dir = str(quarantine_dir)
        if initial_theme is not None and initial_theme in THEMES:
            self._prefs.theme = initial_theme
        if reduce_motion is not None:
            self._prefs.reduce_motion = reduce_motion
        if font_scale is not None:
            self._prefs.font_scale = round(max(0.9, min(1.4, font_scale)), 2)

        self._root = tk.Tk()
        self._root.title(f"{APP_NAME} v{APP_VERSION}")
        self._root.geometry("1260x820")
        self._root.minsize(980, 660)

        self._style = ttk.Style(self._root)
        self._theme_key = self._prefs.theme if self._prefs.theme in THEMES else "dark"
        self._font_scale = self._prefs.font_scale

        self._popup_registry = PopupRegistry(self._root)
        self._motion = MotionManager(self._root, reduce_motion=self._prefs.reduce_motion)
        self._toasts = ToastManager(
            self._root, palette=self._palette, enabled=self._prefs.notifications_enabled
        )
        self._controller = GuiController(quarantine_dir=Path(self._prefs.quarantine_dir))
        self._target_var = tk.StringVar(value=self._prefs.preferred_sandbox_dir)

        self._views: dict[str, ttk.Frame] = {}
        self._header_icon: tk.PhotoImage | None = None
        self._window_icon: tk.PhotoImage | None = None

        self._install_window_icon()
        apply_ttk_theme(self._root, self._style, self._palette, self._font_scale)
        self._build_layout()
        self._bind_shortcuts()
        self.select_view("scanner")

        self._root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._root.after(50, self._poll_events)

    @property
    def _palette(self) -> ThemePalette:
        return THEMES[self._theme_key]

    @property
    def root(self) -> tk.Tk:
        return self._root

    def _install_window_icon(self) -> None:
        png_64 = get_icon_png_path(size=64)
        if png_64.is_file():
            with contextlib.suppress(tk.TclError):
                self._window_icon = tk.PhotoImage(file=str(png_64))
                self._root.iconphoto(True, self._window_icon)
                self._header_icon = self._window_icon.subsample(2, 2)
        if sys.platform.startswith("win"):
            ico = get_ico_path()
            if ico.is_file():
                with contextlib.suppress(tk.TclError):
                    self._root.tk.call("wm", "iconbitmap", str(self._root), "-default", str(ico))

    def _build_layout(self) -> None:
        self._status_bar = StatusBar(self._root, palette=self._palette)
        self._status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        shell = ttk.Frame(self._root)
        shell.pack(fill=tk.BOTH, expand=True)

        self._sidebar = NavigationSidebar(
            shell,
            logo_image=self._header_icon,
            initial_theme_label=self._palette.display_name,
            on_select=self.select_view,
            on_cycle_theme=self._cycle_theme,
        )
        self._sidebar.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Separator(shell, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y)

        workspace = ttk.Frame(shell)
        workspace.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._header_bar = ContextHeaderBar(
            workspace,
            palette=self._palette,
            registry=self._popup_registry,
            target_var=self._target_var,
            recent_options=build_recent_options(
                self._prefs.preferred_sandbox_dir, self._prefs.recent_sandbox_dirs
            ),
            on_select_recent=self._select_recent_sandbox,
            on_browse=self._browse_target,
        )
        self._header_bar.pack(fill=tk.X)
        ttk.Separator(workspace, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=12)

        self._host = ttk.Frame(workspace)
        self._host.pack(fill=tk.BOTH, expand=True)
        self._build_views()

    def _build_views(self) -> None:
        self._scanner_tab = ScannerTab(
            self._host,
            palette=self._palette,
            motion=self._motion,
            registry=self._popup_registry,
            default_view_mode=self._prefs.report_view_mode,
            on_scan=self._on_scan,
            on_recover=self._on_recover,
            on_toggle_watch=self._on_toggle_watch,
            on_notify=self._notify,
        )
        self._quarantine_tab = QuarantineTab(
            self._host,
            palette=self._palette,
            quarantine=self._controller.quarantine,
            on_notify=self._notify,
        )
        self._simulator_tab = SimulatorTab(
            self._host,
            palette=self._palette,
            registry=self._popup_registry,
            default_cipher=self._prefs.default_cipher,
            default_mode=self._prefs.default_mode,
            default_recursive=self._prefs.recursive_default,
            default_view_mode=self._prefs.report_view_mode,
            get_target=self._get_target,
            on_run_simulation=self._on_run_sim,
            on_notify=self._notify,
        )
        self._cipher_tab = CipherLabTab(
            self._host,
            palette=self._palette,
            motion=self._motion,
            registry=self._popup_registry,
            on_notify=self._notify,
        )
        self._inspector_tab = InspectorTab(
            self._host,
            palette=self._palette,
            get_target=self._get_target,
            on_notify=self._notify,
        )
        self._settings_view = SettingsView(
            self._host,
            palette=self._palette,
            prefs=self._prefs,
            registry=self._popup_registry,
            on_preview_theme=self.set_theme,
            on_preview_scale=self._set_font_scale,
            on_save=self._save_settings,
            on_reset=self._reset_settings,
        )
        self._about_tab = AboutTab(self._host, palette=self._palette)

        self._views = {
            "scanner": self._scanner_tab,
            "quarantine": self._quarantine_tab,
            "simulator": self._simulator_tab,
            "cipher_lab": self._cipher_tab,
            "inspector": self._inspector_tab,
            "settings": self._settings_view,
            "about": self._about_tab,
        }

    def _make_shortcut_nav(self, key: str) -> Callable[[tk.Event[tk.Misc]], None]:
        def _cmd(_event: tk.Event[tk.Misc]) -> None:
            self.select_view(key)

        return _cmd

    def _bind_shortcuts(self) -> None:
        def _wrap(cb: Callable[[], None]) -> Callable[[tk.Event[tk.Misc]], None]:
            return lambda _e: cb()

        mods = ("Control", "Command") if sys.platform == "darwin" else ("Control",)
        for mod in mods:
            for idx, view_key in enumerate(VIEW_ORDER, 1):
                self._root.bind(f"<{mod}-Key-{idx}>", self._make_shortcut_nav(view_key))
            for key, fn in (
                ("s", self._on_scan),
                ("S", self._on_scan),
                ("r", self._on_recover),
                ("R", self._on_recover),
                ("t", self._cycle_theme),
                ("T", self._cycle_theme),
                ("equal", lambda: self._set_font_scale(self._font_scale + 0.1)),
                ("plus", lambda: self._set_font_scale(self._font_scale + 0.1)),
                ("minus", lambda: self._set_font_scale(self._font_scale - 0.1)),
                ("0", lambda: self._set_font_scale(1.0)),
            ):
                self._root.bind(f"<{mod}-{key}>", _wrap(fn))
        self._root.bind("<F1>", self._make_shortcut_nav("about"))

    def select_view(self, view_key: str) -> None:
        if view_key not in self._views:
            return
        self._popup_registry.dismiss_all()
        for frame in self._views.values():
            frame.pack_forget()
        self._sidebar.set_active(view_key)
        self._views[view_key].pack(fill=tk.BOTH, expand=True)
        self._header_bar.set_title(
            VIEW_TITLES.get(view_key, APP_NAME),
            show_sandbox=view_key in _SANDBOX_AWARE_VIEWS,
        )
        if view_key == "inspector":
            self._inspector_tab.refresh()
        elif view_key == "quarantine":
            self._quarantine_tab.refresh()

    def _select_recent_sandbox(self, path_str: str) -> None:
        self._target_var.set(path_str)
        self._prefs.record_sandbox(path_str)
        save_preferences(self._prefs, self._config_path)
        self._inspector_tab.refresh()
        self._notify("Sandbox Selected", f"Active sandbox: {Path(path_str).name}", "info")

    def _get_target(self) -> Path:
        raw = self._target_var.get().strip()
        return Path(raw) if raw else Path(self._prefs.preferred_sandbox_dir)

    def _browse_target(self) -> None:
        chosen = filedialog.askdirectory(initialdir=str(self._get_target()))
        if chosen:
            self._target_var.set(chosen)
            self._prefs.record_sandbox(chosen)
            save_preferences(self._prefs, self._config_path)
            self._header_bar.set_recent_options(
                build_recent_options(
                    self._prefs.preferred_sandbox_dir, self._prefs.recent_sandbox_dirs
                ),
                selected=chosen,
            )
            self._settings_view.load_from_prefs(self._prefs)
            self._inspector_tab.refresh()
            self._notify("Sandbox Saved", f"Remembered {Path(chosen).name}.", "success")

    def _cycle_theme(self) -> None:
        idx = (THEME_ORDER.index(self._theme_key) + 1) % len(THEME_ORDER)
        self.set_theme(THEME_ORDER[idx])
        self._prefs.theme = self._theme_key
        save_preferences(self._prefs, self._config_path)
        self._notify("Theme Changed", f"Switched to {self._palette.display_name}", "info")

    def set_theme(self, theme_key: str) -> None:
        if theme_key not in THEMES:
            return
        self._theme_key = theme_key
        pal = self._palette
        self._sidebar.set_theme_label(pal.display_name)
        apply_ttk_theme(self._root, self._style, pal, self._font_scale)
        self._status_bar.apply_palette(pal)
        self._header_bar.apply_palette(pal, self._font_scale)
        self._toasts.apply_palette(pal, self._font_scale)

        self._scanner_tab.apply_theme(pal, self._font_scale)
        self._quarantine_tab.apply_theme(pal, self._font_scale)
        self._simulator_tab.apply_theme(pal, self._font_scale)
        self._cipher_tab.apply_theme(pal, self._font_scale)
        self._inspector_tab.apply_theme(pal, self._font_scale)
        self._settings_view.apply_theme(pal, self._font_scale)
        self._about_tab.apply_theme(pal, self._font_scale)

    def _set_font_scale(self, scale: float) -> None:
        self._font_scale = round(max(0.9, min(1.4, scale)), 2)
        self._prefs.font_scale = self._font_scale
        save_preferences(self._prefs, self._config_path)
        self.set_theme(self._theme_key)
        self._status_bar.set_status(f"Text scale: {int(self._font_scale * 100)}%")

    def _save_settings(self, updated: UserPreferences, *, notify: bool = True) -> None:
        updated.recent_sandbox_dirs = list(self._prefs.recent_sandbox_dirs)
        updated.sidebar_collapsed = self._prefs.sidebar_collapsed
        updated.record_sandbox(updated.preferred_sandbox_dir)
        self._prefs = updated
        save_preferences(self._prefs, self._config_path)

        self._target_var.set(self._prefs.preferred_sandbox_dir)
        self._header_bar.set_recent_options(
            build_recent_options(
                self._prefs.preferred_sandbox_dir, self._prefs.recent_sandbox_dirs
            ),
            selected=self._prefs.preferred_sandbox_dir,
        )
        self._motion.reduce_motion = self._prefs.reduce_motion
        self._toasts.enabled = self._prefs.notifications_enabled
        self._status_bar.set_active(
            self._controller.is_busy or self._controller.is_watching,
            reduce_motion=self._motion.reduce_motion,
        )
        self._font_scale = self._prefs.font_scale
        self.set_theme(self._prefs.theme)

        self._controller.set_quarantine_dir(Path(self._prefs.quarantine_dir))
        self._quarantine_tab.set_quarantine(self._controller.quarantine)
        self._scanner_tab.set_default_view_mode(self._prefs.report_view_mode)
        self._simulator_tab.set_defaults(
            cipher=self._prefs.default_cipher,
            mode=self._prefs.default_mode,
            recursive=self._prefs.recursive_default,
            view_mode=self._prefs.report_view_mode,
        )
        if notify:
            self._notify("Settings Saved", "Preferences persisted for future sessions.", "success")

    def _reset_settings(self) -> None:
        self._prefs = UserPreferences()
        self._settings_view.load_from_prefs(self._prefs)
        self._save_settings(self._prefs, notify=False)
        self._notify("Settings Reset", "Restored default Odyssey preferences.", "info")

    def _notify(self, title: str, message: str, level: str = "info") -> None:
        self._toasts.show(title, message, level=level)
        self._status_bar.set_status(f"{title}: {message}")

    def _set_busy(self, busy: bool) -> None:
        self._scanner_tab.set_busy(busy)
        self._simulator_tab.set_busy(busy)
        self._status_bar.set_active(
            busy or self._controller.is_watching,
            reduce_motion=self._motion.reduce_motion,
        )

    def _on_scan(self) -> None:
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        self._prefs.record_sandbox(target)
        save_preferences(self._prefs, self._config_path)
        self._status_bar.set_progress(5, "Starting scan...")
        self._set_busy(True)
        self._controller.start_scan([target])

    def _on_recover(self) -> None:
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        if not messagebox.askyesno(
            "Confirm Recovery", f"Recover, decrypt, disinfect, and clean:\n{target}?"
        ):
            return
        self._status_bar.set_progress(5, "Starting recovery...")
        self._set_busy(True)
        self._controller.start_recovery(target, quarantine_threats=True)

    def _on_run_sim(self, config: SimulationConfig, init_sandbox: bool) -> None:
        self._prefs.record_sandbox(config.target_dir)
        save_preferences(self._prefs, self._config_path)
        self._status_bar.set_progress(5, "Starting simulation...")
        self._set_busy(True)
        self._controller.start_simulation(config, init_sandbox=init_sandbox)

    def _on_toggle_watch(self) -> None:
        if self._controller.is_watching:
            self._controller.stop_watch()
            self._scanner_tab.set_watching(False)
            self._notify("Monitor Stopping", "Stopping live sandbox watcher...", "info")
            return
        target = self._get_target()
        if not target.is_dir():
            self._notify("Directory Missing", f"Sandbox not found: {target}", "warning")
            return
        if self._controller.start_watch(target, poll_interval=self._prefs.watch_interval):
            self._scanner_tab.set_watching(True)
            self._status_bar.set_active(True, reduce_motion=self._motion.reduce_motion)
            self._notify("Watch Active", f"Monitoring {target.name} in real time.", "info")

    def _poll_events(self) -> None:
        for event in self._controller.drain_events():
            if event.kind == "log":
                level, msg = event.payload
                self._scanner_tab.append_log(str(level), str(msg))
            elif event.kind == "progress":
                pct, msg = event.payload
                self._status_bar.set_progress(int(pct), str(msg))
            elif event.kind == "status":
                self._status_bar.set_status(str(event.payload))
            elif event.kind == "scan_complete":
                report: ScanReport = event.payload
                self._scanner_tab.display_report(report)
                self._inspector_tab.refresh()
                lvl = "warning" if report.threats_detected > 0 else "success"
                self._notify(
                    "Scan Complete",
                    f"Scanned {report.files_scanned} file(s); "
                    f"{report.threats_detected} finding(s).",
                    lvl,
                )
            elif event.kind == "recovery_complete":
                rec: RecoveryReport = event.payload
                self._quarantine_tab.refresh()
                self._inspector_tab.refresh()
                self._notify(
                    "Recovery Complete",
                    f"Restored {rec.snapshot_files_restored} snapshot(s), "
                    f"quarantined {rec.files_quarantined} threat(s).",
                    "success",
                )
            elif event.kind == "sim_complete":
                sim_rep: SimulationReport = event.payload
                self._simulator_tab.display_report(sim_rep)
                self._inspector_tab.refresh()
                self._notify(
                    "Simulation Complete",
                    f"Created {sim_rep.files_encrypted} encrypted artifact(s) "
                    f"({sim_rep.cipher_name.upper()}).",
                    "success",
                )
            elif event.kind == "watch_event":
                self._scanner_tab.append_watch_event(event.payload)
                if event.payload.threats_found > 0:
                    self._notify(
                        "Threat Detected",
                        f"{Path(event.payload.file_path).name}: {event.payload.summary}",
                        "warning",
                    )
            elif event.kind == "watch_stopped":
                self._scanner_tab.set_watching(False)
                self._status_bar.set_active(
                    self._controller.is_busy, reduce_motion=self._motion.reduce_motion
                )
                self._status_bar.set_status("Ready")
            elif event.kind == "error":
                self._notify("Operation Error", str(event.payload), "error")
            elif event.kind == "idle":
                self._set_busy(False)
        self._root.after(50, self._poll_events)

    def _on_close(self) -> None:
        self._popup_registry.dismiss_all()
        self._toasts.dismiss_all()
        self._controller.stop_watch()
        self._motion.cancel_all()
        self._root.destroy()

    def run(self) -> None:
        self._root.mainloop()
