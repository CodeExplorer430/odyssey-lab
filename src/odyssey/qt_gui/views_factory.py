"""View assembly helper keeping OdysseyQtWindow concise and modular."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtWidgets import QWidget

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.config import UserPreferences
from odyssey.gui.palettes import ThemePalette
from odyssey.models import SimulationConfig
from odyssey.qt_gui.view_about import AboutView
from odyssey.qt_gui.view_cipher_lab import CipherLabView
from odyssey.qt_gui.view_inspector import InspectorView
from odyssey.qt_gui.view_quarantine import QuarantineView
from odyssey.qt_gui.view_scanner import ScannerView
from odyssey.qt_gui.view_settings import SettingsView
from odyssey.qt_gui.view_simulator import SimulatorView


@dataclass(frozen=True)
class QtWorkbenchViews:
    """Typed container holding all 7 Qt 6 workbench views."""

    scanner: ScannerView
    quarantine: QuarantineView
    simulator: SimulatorView
    cipher: CipherLabView
    inspector: InspectorView
    settings: SettingsView
    about: AboutView

    def as_map(self) -> dict[str, QWidget]:
        return {
            "scanner": self.scanner,
            "quarantine": self.quarantine,
            "simulator": self.simulator,
            "cipher_lab": self.cipher,
            "inspector": self.inspector,
            "settings": self.settings,
            "about": self.about,
        }


def build_qt_views(
    *,
    palette: ThemePalette,
    prefs: UserPreferences,
    quarantine: QuarantineManager,
    config_path: Path | None,
    get_target: Callable[[], Path],
    on_scan: Callable[[], None],
    on_recover: Callable[[], None],
    on_toggle_watch: Callable[[], None],
    on_run_sim: Callable[[SimulationConfig, bool], None],
    on_preview_theme: Callable[[str], None],
    on_preview_scale: Callable[[float], None],
    on_save_settings: Callable[[UserPreferences], None],
    on_reset_settings: Callable[[], None],
    on_notify: Callable[[str, str, str], None],
) -> QtWorkbenchViews:
    """Instantiate all 7 Qt 6 workbench views with current preferences."""
    scanner = ScannerView(
        palette=palette,
        default_view_mode=prefs.report_view_mode,
        on_scan=on_scan,
        on_recover=on_recover,
        on_toggle_watch=on_toggle_watch,
        on_notify=on_notify,
    )
    scanner.reduce_motion = prefs.reduce_motion
    quarantine_view = QuarantineView(palette=palette, quarantine=quarantine, on_notify=on_notify)
    simulator = SimulatorView(
        palette=palette,
        default_cipher=prefs.default_cipher,
        default_mode=prefs.default_mode,
        default_recursive=prefs.recursive_default,
        default_view_mode=prefs.report_view_mode,
        get_target=get_target,
        on_run=on_run_sim,
        on_notify=on_notify,
    )
    cipher = CipherLabView(palette=palette, on_notify=on_notify, reduce_motion=prefs.reduce_motion)
    inspector = InspectorView(palette=palette, get_target=get_target, on_notify=on_notify)
    settings = SettingsView(
        palette=palette,
        prefs=prefs,
        on_preview_theme=on_preview_theme,
        on_preview_scale=on_preview_scale,
        on_save=on_save_settings,
        on_reset=on_reset_settings,
        config_path=config_path,
    )
    return QtWorkbenchViews(
        scanner=scanner,
        quarantine=quarantine_view,
        simulator=simulator,
        cipher=cipher,
        inspector=inspector,
        settings=settings,
        about=AboutView(palette=palette),
    )
