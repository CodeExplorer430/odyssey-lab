"""Factory wiring all 7 Tkinter workbench views cleanly."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.config import UserPreferences
from odyssey.gui.animations import MotionManager
from odyssey.gui.controls import PopupRegistry
from odyssey.gui.tab_about import AboutTab
from odyssey.gui.tab_cipher_lab import CipherLabTab
from odyssey.gui.tab_inspector import InspectorTab
from odyssey.gui.tab_quarantine import QuarantineTab
from odyssey.gui.tab_scanner import ScannerTab
from odyssey.gui.tab_settings import SettingsView
from odyssey.gui.tab_simulator import SimulatorTab
from odyssey.gui.theme import ThemePalette
from odyssey.models import SimulationConfig


@dataclass(frozen=True)
class BuiltTkViews:
    """Typed container holding all 7 constructed Tkinter views."""

    scanner: ScannerTab
    quarantine: QuarantineTab
    simulator: SimulatorTab
    cipher: CipherLabTab
    inspector: InspectorTab
    settings: SettingsView
    about: AboutTab

    def as_map(self) -> dict[str, ttk.Frame]:
        return {
            "scanner": self.scanner,
            "quarantine": self.quarantine,
            "simulator": self.simulator,
            "cipher_lab": self.cipher,
            "inspector": self.inspector,
            "settings": self.settings,
            "about": self.about,
        }


def build_tk_views(
    host: tk.Misc,
    *,
    palette: ThemePalette,
    prefs: UserPreferences,
    motion: MotionManager,
    registry: PopupRegistry,
    quarantine: QuarantineManager,
    config_path: Path | None,
    get_target: Callable[[], Path],
    on_scan: Callable[[], None],
    on_recover: Callable[[], None],
    on_toggle_watch: Callable[[], None],
    on_inspect_cipher: Callable[[str, str], None],
    on_run_sim: Callable[[SimulationConfig, bool], None],
    on_sandbox_initialized: Callable[[], None],
    on_preview_theme: Callable[[str], None],
    on_preview_scale: Callable[[float], None],
    on_save_settings: Callable[[UserPreferences], None],
    on_reset_settings: Callable[[], None],
    on_notify: Callable[[str, str, str], None],
) -> BuiltTkViews:
    """Construct and return all 7 Tkinter workbench views."""
    return BuiltTkViews(
        scanner=ScannerTab(
            host,
            palette=palette,
            motion=motion,
            registry=registry,
            default_view_mode=prefs.report_view_mode,
            on_scan=on_scan,
            on_recover=on_recover,
            on_toggle_watch=on_toggle_watch,
            on_notify=on_notify,
            on_inspect_cipher=on_inspect_cipher,
        ),
        quarantine=QuarantineTab(
            host,
            palette=palette,
            quarantine=quarantine,
            on_notify=on_notify,
        ),
        simulator=SimulatorTab(
            host,
            palette=palette,
            registry=registry,
            default_cipher=prefs.default_cipher,
            default_mode=prefs.default_mode,
            default_recursive=prefs.recursive_default,
            default_view_mode=prefs.report_view_mode,
            get_target=get_target,
            on_run_simulation=on_run_sim,
            on_notify=on_notify,
            on_sandbox_initialized=on_sandbox_initialized,
        ),
        cipher=CipherLabTab(
            host,
            palette=palette,
            motion=motion,
            registry=registry,
            on_notify=on_notify,
        ),
        inspector=InspectorTab(
            host,
            palette=palette,
            get_target=get_target,
            on_notify=on_notify,
        ),
        settings=SettingsView(
            host,
            palette=palette,
            prefs=prefs,
            registry=registry,
            on_preview_theme=on_preview_theme,
            on_preview_scale=on_preview_scale,
            on_save=on_save_settings,
            on_reset=on_reset_settings,
            config_path=config_path,
        ),
        about=AboutTab(host, palette=palette),
    )
