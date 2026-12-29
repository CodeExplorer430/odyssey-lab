"""About Odyssey view: Homer's Odyssey origin, full attribution, and shortcuts."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from odyssey.assets import get_icon_png_path
from odyssey.constants import APP_NAME, APP_VERSION, COURSE_NAME, INSTITUTION
from odyssey.gui.controls import ThemedText
from odyssey.gui.theme import ThemePalette

_ABOUT_BODY = f"""{APP_NAME} v{APP_VERSION}
{INSTITUTION} — {COURSE_NAME}

Why "Odyssey"?
Named by Rhence Bryan G. Tavera after Homer's ancient Greek epic, The Odyssey.
In classical mythology, Odysseus devised the Trojan Horse—the historical origin
of the term "Trojan" in cybersecurity. Our Trojan-Shield emblem pairs the wooden
horse silhouette inside a Greek Hoplite defense shield to reflect both halves of
Information Assurance: understanding threat mechanics to build resilient defense.

Credits & Attribution
  Student / Project Owner : Rhence Bryan G. Tavera (BSIT, National Teachers College)
  Engineering Contributor : Miguel Harvey N. Velasco
  License                 : MIT License (Academic & Authorized Lab Use Only)

Safety Guarantees
  - SandboxGuard limits simulator writes to verified sandbox folders and blocks symlinks.
  - Non-Destructive mode keeps originals intact; Reversible Replace captures SHA-256 snapshots.
  - Classical classroom ciphers only (Caesar/ROT13, Atbash, Baconian, Substitution, Vigenere).
  - Offline by design: zero OS persistence, zero network/C2 traffic, zero privilege escalation.

Keyboard Shortcuts
  Ctrl+1 .. Ctrl+7   Switch sidebar workspace views
  Ctrl+S             Scan the active sandbox directory
  Ctrl+R             Recover and clean detected threats
  Ctrl+T             Cycle through all 6 visual themes
  Ctrl+= / Ctrl+-    Increase or decrease UI text scale (90% - 140%)
  Ctrl+0             Reset text scale to 100%
  Escape             Dismiss any open dropdown menu or tooltip
  F1                 Open About & Shortcuts
"""


class AboutTab(ttk.Frame):
    """Project backstory, credits, safety overview, and keyboard shortcuts."""

    def __init__(self, parent: tk.Misc, *, palette: ThemePalette) -> None:
        super().__init__(parent, padding=14)
        self._logo_image: tk.PhotoImage | None = None

        hero = ttk.Frame(self, style="Surface.TFrame", padding=14)
        hero.pack(fill=tk.X, pady=(0, 12))

        icon_path = get_icon_png_path(size=64)
        if icon_path.is_file():
            try:
                self._logo_image = tk.PhotoImage(file=str(icon_path))
                ttk.Label(hero, image=self._logo_image, style="Surface.TLabel").pack(
                    side=tk.LEFT, padx=(0, 14)
                )
            except tk.TclError:
                self._logo_image = None

        text_box = ttk.Frame(hero, style="Surface.TFrame")
        text_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Label(text_box, text=f"{APP_NAME} v{APP_VERSION}", style="Title.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            text_box,
            text=f"{INSTITUTION} — {COURSE_NAME}",
            style="Muted.TLabel",
        ).pack(anchor=tk.W, pady=(2, 0))

        self._details = ThemedText(
            self, palette=palette, height=18, monospace=False, read_only=True
        )
        self._details.pack(fill=tk.BOTH, expand=True)
        self._details.set_content(_ABOUT_BODY.strip())

        self.apply_theme(palette, 1.0)

    def apply_theme(self, palette: ThemePalette, font_scale: float) -> None:
        self._details.apply_palette(palette, font_scale)
