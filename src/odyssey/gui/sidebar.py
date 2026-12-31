"""Left navigation sidebar component for Odyssey Security Lab Dashboard."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from odyssey.constants import APP_VERSION

NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("DEFENSE", (("scanner", "Scanner & Monitor"), ("quarantine", "Quarantine Vault"))),
    (
        "LAB TOOLS",
        (
            ("simulator", "Simulator Studio"),
            ("cipher_lab", "Cipher Lab"),
            ("inspector", "Inspector & Snapshots"),
        ),
    ),
    ("SYSTEM", (("settings", "Settings"), ("about", "About Odyssey"))),
)

VIEW_ORDER: tuple[str, ...] = (
    "scanner",
    "quarantine",
    "simulator",
    "cipher_lab",
    "inspector",
    "settings",
    "about",
)

VIEW_TITLES: dict[str, str] = {k: lbl for _group, items in NAV_GROUPS for k, lbl in items}


class NavigationSidebar(ttk.Frame):
    """Grouped vertical sidebar with Odyssey emblem, 3 nav groups, and theme footer."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        logo_image: tk.PhotoImage | None,
        initial_theme_label: str,
        on_select: Callable[[str], None],
        on_cycle_theme: Callable[[], None],
    ) -> None:
        super().__init__(parent, style="Surface.TFrame", width=224, padding=(12, 14))
        self.pack_propagate(False)
        self._on_select = on_select
        self._buttons: dict[str, ttk.Button] = {}
        self._theme_var = tk.StringVar(value=initial_theme_label)

        brand = ttk.Frame(self, style="Surface.TFrame")
        brand.pack(fill=tk.X, pady=(0, 14))
        if logo_image is not None:
            ttk.Label(brand, image=logo_image, style="Surface.TLabel").pack(
                side=tk.LEFT, padx=(0, 10)
            )
        btext = ttk.Frame(brand, style="Surface.TFrame")
        btext.pack(side=tk.LEFT, fill=tk.X)
        ttk.Label(btext, text="Odyssey Lab", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(btext, text=f"v{APP_VERSION} • NTC PC7", style="Muted.TLabel").pack(anchor=tk.W)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=(0, 10))

        for group_name, items in NAV_GROUPS:
            ttk.Label(self, text=group_name, style="SidebarGroup.TLabel").pack(
                anchor=tk.W, padx=6, pady=(8, 4)
            )
            for view_key, label in items:
                btn = ttk.Button(
                    self,
                    text=label,
                    style="Nav.TButton",
                    command=self._make_cmd(view_key),
                )
                btn.pack(fill=tk.X, pady=2)
                self._buttons[view_key] = btn

        footer = ttk.Frame(self, style="Surface.TFrame")
        footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        ttk.Separator(footer, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=(0, 8))
        ttk.Label(footer, textvariable=self._theme_var, style="Muted.TLabel").pack(
            anchor=tk.W, padx=4, pady=(0, 4)
        )
        ttk.Button(footer, text="Cycle Theme (Ctrl+T)", command=on_cycle_theme).pack(fill=tk.X)

    def _make_cmd(self, key: str) -> Callable[[], None]:
        def _cmd() -> None:
            self._on_select(key)

        return _cmd

    def set_active(self, active_key: str) -> None:
        for key, btn in self._buttons.items():
            btn.configure(style="NavActive.TButton" if key == active_key else "Nav.TButton")

    def set_theme_label(self, display_name: str) -> None:
        self._theme_var.set(display_name)

    def set_font_scale(self, font_scale: float) -> None:
        self.configure(width=int(round(224 * max(1.0, font_scale))))
