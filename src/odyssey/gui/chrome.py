"""Reusable dashboard chrome: StatusBar (ArcSpinner + determinate progress) & ContextBar."""

from __future__ import annotations

import contextlib
import sys
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk

from odyssey.assets import get_ico_path, get_icon_png_path
from odyssey.gui.controls import PopupRegistry, SafeDropdown
from odyssey.gui.feedback import ArcSpinner
from odyssey.gui.theme import ThemePalette


class StatusBar(ttk.Frame):
    """Pinned bottom status bar with ArcSpinner, human status text, and determinate progress."""

    def __init__(self, parent: tk.Misc, *, palette: ThemePalette) -> None:
        super().__init__(parent, style="Surface.TFrame", padding=(12, 6))
        self._status_var = tk.StringVar(value="Ready — Ctrl+S to Scan, Ctrl+T for Theme")
        self._progress_var = tk.IntVar(value=0)
        self._pct_var = tk.StringVar(value="")

        self._spinner = ArcSpinner(self, palette=palette, size=18)
        self._spinner.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(self, textvariable=self._status_var, style="Surface.TLabel").pack(side=tk.LEFT)
        ttk.Label(self, textvariable=self._pct_var, style="Muted.TLabel", width=5).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        self._progress = ttk.Progressbar(
            self,
            mode="determinate",
            maximum=100,
            variable=self._progress_var,
            length=180,
        )
        self._progress.pack(side=tk.RIGHT)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._spinner.apply_palette(palette)

    def set_status(self, message: str) -> None:
        self._status_var.set(message)

    def set_progress(self, percent: int, message: str | None = None) -> None:
        clamped = max(0, min(100, percent))
        self._progress_var.set(clamped)
        self._pct_var.set(f"{clamped}%" if clamped > 0 else "")
        if message is not None:
            self._status_var.set(message)

    def set_active(self, active: bool, *, reduce_motion: bool = False) -> None:
        self._spinner.set_active(active, reduce_motion=reduce_motion)
        if not active:
            self._pct_var.set("")


class ContextHeaderBar(ttk.Frame):
    """Top workspace title bar with contextual Sandbox selector and Recent Paths dropdown."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        registry: PopupRegistry,
        target_var: tk.StringVar,
        recent_options: list[tuple[str, str]],
        on_select_recent: Callable[[str], None],
        on_browse: Callable[[], None],
    ) -> None:
        super().__init__(parent, padding=(14, 12, 14, 8))
        self._title_var = tk.StringVar(value="Scanner & Monitor")
        ttk.Label(self, textvariable=self._title_var, style="ViewTitle.TLabel").pack(side=tk.LEFT)

        self._sandbox_bar = ttk.Frame(self)
        ttk.Label(self._sandbox_bar, text="Sandbox:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Entry(self._sandbox_bar, textvariable=target_var, width=36).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        self._recent_dd = SafeDropdown(
            self._sandbox_bar,
            options=recent_options,
            initial=target_var.get(),
            palette=palette,
            registry=registry,
            on_change=on_select_recent,
            width=14,
        )
        self._recent_dd.pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(self._sandbox_bar, text="Browse...", command=on_browse).pack(side=tk.LEFT)

    def set_title(self, title: str, *, show_sandbox: bool) -> None:
        self._title_var.set(title)
        if show_sandbox:
            self._sandbox_bar.pack(side=tk.RIGHT)
        else:
            self._sandbox_bar.pack_forget()

    def set_recent_options(self, options: list[tuple[str, str]], selected: str) -> None:
        self._recent_dd.set_options(options, selected=selected)

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._recent_dd.apply_palette(palette, font_scale)


def install_tk_window_icon(root: tk.Tk) -> tuple[tk.PhotoImage | None, tk.PhotoImage | None]:
    """Attach bundled Odyssey PNG/ICO icons to a Tk root and return retained PhotoImages."""
    window_icon: tk.PhotoImage | None = None
    header_icon: tk.PhotoImage | None = None
    png_64 = get_icon_png_path(size=64)
    if png_64.is_file():
        with contextlib.suppress(tk.TclError):
            window_icon = tk.PhotoImage(file=str(png_64))
            root.iconphoto(True, window_icon)
            header_icon = window_icon.subsample(2, 2)
    if sys.platform.startswith("win"):
        ico = get_ico_path()
        if ico.is_file():
            with contextlib.suppress(tk.TclError):
                root.tk.call("wm", "iconbitmap", str(root), "-default", str(ico))
    return window_icon, header_icon


def build_recent_options(preferred: str, recents: list[str]) -> list[tuple[str, str]]:
    """Build deduplicated `(path, friendly_label)` tuples for Recent Sandboxes menu."""
    paths = list(dict.fromkeys([preferred, *recents]))
    return [(p, f"Recent: {Path(p).name or p}") for p in paths if p.strip()]


def bind_tk_shortcuts(
    root: tk.Tk,
    view_order: tuple[str, ...],
    *,
    select_view: Callable[[str], None],
    on_scan: Callable[[], None],
    on_recover: Callable[[], None],
    on_cycle_theme: Callable[[], None],
    on_scale_delta: Callable[[float], None],
    on_scale_reset: Callable[[], None],
) -> None:
    """Bind cross-platform Control/Command workbench shortcuts on a Tk root."""

    def _nav(key: str) -> Callable[[tk.Event[tk.Misc]], None]:
        return lambda _e: select_view(key)

    def _wrap(cb: Callable[[], None]) -> Callable[[tk.Event[tk.Misc]], None]:
        return lambda _e: cb()

    mods = ("Control", "Command") if sys.platform == "darwin" else ("Control",)
    for mod in mods:
        for idx, view_key in enumerate(view_order, 1):
            root.bind(f"<{mod}-Key-{idx}>", _nav(view_key))
        for key, fn in (
            ("s", on_scan),
            ("S", on_scan),
            ("r", on_recover),
            ("R", on_recover),
            ("t", on_cycle_theme),
            ("T", on_cycle_theme),
            ("equal", lambda: on_scale_delta(0.1)),
            ("plus", lambda: on_scale_delta(0.1)),
            ("minus", lambda: on_scale_delta(-0.1)),
            ("0", on_scale_reset),
        ):
            root.bind(f"<{mod}-{key}>", _wrap(fn))
    root.bind("<F1>", _nav("about"))
