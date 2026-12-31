"""Dedicated Settings & Configuration view with 6 live theme swatch cards."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, ttk

from odyssey.config import UserPreferences, default_config_path
from odyssey.crypto.registry import SUPPORTED_CIPHERS
from odyssey.gui.controls import PopupRegistry, SafeDropdown, SegmentedControl
from odyssey.gui.friendly_labels import cipher_label
from odyssey.gui.theme import (
    THEME_ORDER,
    THEMES,
    ThemePalette,
    default_ui_font_family,
    scaled_size,
)


class SettingsView(ttk.Frame):
    """Persistent preferences view: paths, 6 themes, accessibility, and lab defaults."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        prefs: UserPreferences,
        registry: PopupRegistry,
        on_preview_theme: Callable[[str], None],
        on_preview_scale: Callable[[float], None],
        on_save: Callable[[UserPreferences], None],
        on_reset: Callable[[], None],
        config_path: Path | None = None,
    ) -> None:
        super().__init__(parent, padding=14)
        self._palette = palette
        self._font_scale = prefs.font_scale
        self._on_preview_theme = on_preview_theme
        self._on_preview_scale = on_preview_scale
        self._on_save = on_save
        self._on_reset = on_reset

        self._selected_theme = prefs.theme if prefs.theme in THEMES else "dark"
        self._sandbox_var = tk.StringVar(value=prefs.preferred_sandbox_dir)
        self._quarantine_var = tk.StringVar(value=prefs.quarantine_dir)
        self._scale_var = tk.StringVar(value=f"{int(prefs.font_scale * 100)}%")
        self._reduce_motion_var = tk.BooleanVar(value=prefs.reduce_motion)
        self._notifications_var = tk.BooleanVar(value=prefs.notifications_enabled)
        self._recursive_var = tk.BooleanVar(value=prefs.recursive_default)
        self._watch_interval_var = tk.StringVar(value=str(prefs.watch_interval))
        self._swatch_cards: dict[str, tuple[tk.Frame, tk.Label, tk.Label]] = {}

        # Section 1: Persistent Sandbox & Vault Paths
        paths_box = ttk.Labelframe(self, text="Sandbox & Storage Paths", padding=10)
        paths_box.pack(fill=tk.X, pady=(0, 10))

        row_sb = ttk.Frame(paths_box)
        row_sb.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row_sb, text="Preferred Sandbox:", width=18).pack(side=tk.LEFT)
        ttk.Entry(row_sb, textvariable=self._sandbox_var).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=6
        )
        ttk.Button(row_sb, text="Browse...", command=self._browse_sandbox).pack(side=tk.LEFT)

        row_q = ttk.Frame(paths_box)
        row_q.pack(fill=tk.X)
        ttk.Label(row_q, text="Quarantine Vault:", width=18).pack(side=tk.LEFT)
        ttk.Entry(row_q, textvariable=self._quarantine_var).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=6
        )
        ttk.Button(row_q, text="Browse...", command=self._browse_quarantine).pack(side=tk.LEFT)

        # Section 2: 6 Visual Theme Swatch Cards
        theme_box = ttk.Labelframe(self, text="Appearance & Theme", padding=10)
        theme_box.pack(fill=tk.X, pady=(0, 10))

        grid = ttk.Frame(theme_box)
        grid.pack(fill=tk.X)
        for idx, key in enumerate(THEME_ORDER):
            pal = THEMES[key]
            r, c = divmod(idx, 3)
            card = self._build_swatch_card(grid, pal)
            card.grid(row=r, column=c, sticky="ew", padx=4, pady=4)
            grid.columnconfigure(c, weight=1)

        # Accessibility & Output Format Row
        a11y_row = ttk.Frame(theme_box)
        a11y_row.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(a11y_row, text="Text Scale:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(a11y_row, text="A-", width=3, command=lambda: self._step_scale(-0.1)).pack(
            side=tk.LEFT, padx=1
        )
        ttk.Label(a11y_row, textvariable=self._scale_var, width=6, anchor=tk.CENTER).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(a11y_row, text="A+", width=3, command=lambda: self._step_scale(0.1)).pack(
            side=tk.LEFT, padx=(1, 14)
        )
        ttk.Checkbutton(a11y_row, text="Reduce Motion", variable=self._reduce_motion_var).pack(
            side=tk.LEFT, padx=(0, 14)
        )
        ttk.Checkbutton(
            a11y_row, text="Show Toast Notifications", variable=self._notifications_var
        ).pack(side=tk.LEFT)

        view_row = ttk.Frame(theme_box)
        view_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(view_row, text="Default Report View:").pack(side=tk.LEFT, padx=(0, 8))
        self._view_mode_seg = SegmentedControl(
            view_row,
            options=[
                ("summary", "Readable Summary"),
                ("tree", "Structured Tree"),
                ("json", "Raw JSON"),
            ],
            initial=prefs.report_view_mode,
            palette=palette,
        )
        self._view_mode_seg.pack(side=tk.LEFT)

        # Section 3: Simulator & Monitor Defaults
        lab_box = ttk.Labelframe(self, text="Simulator & Monitor Defaults", padding=10)
        lab_box.pack(fill=tk.X, pady=(0, 12))

        lab_row = ttk.Frame(lab_box)
        lab_row.pack(fill=tk.X)
        ttk.Label(lab_row, text="Default Cipher:").pack(side=tk.LEFT)
        self._cipher_dd = SafeDropdown(
            lab_row,
            options=[(c, cipher_label(c)) for c in SUPPORTED_CIPHERS],
            initial=prefs.default_cipher,
            palette=palette,
            registry=registry,
            width=24,
        )
        self._cipher_dd.pack(side=tk.LEFT, padx=(6, 14))

        ttk.Label(lab_row, text="Watch Interval (s):").pack(side=tk.LEFT)
        ttk.Entry(lab_row, textvariable=self._watch_interval_var, width=6).pack(
            side=tk.LEFT, padx=(6, 14)
        )
        ttk.Checkbutton(
            lab_row, text="Recursive Sandbox by Default", variable=self._recursive_var
        ).pack(side=tk.LEFT)

        mode_row = ttk.Frame(lab_box)
        mode_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(mode_row, text="Default Simulation Mode:").pack(side=tk.LEFT, padx=(0, 8))
        self._mode_seg = SegmentedControl(
            mode_row,
            options=[
                ("non-destructive", "Non-Destructive Copy"),
                ("reversible-replace", "Reversible Replace (Snapshot)"),
            ],
            initial=prefs.default_mode,
            palette=palette,
        )
        self._mode_seg.pack(side=tk.LEFT)

        # Footer Actions & Config File Location
        footer = ttk.Frame(self)
        footer.pack(fill=tk.X)
        ttk.Button(
            footer, text="Save Preferences", style="Accent.TButton", command=self._handle_save
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(footer, text="Reset to Defaults", command=self._on_reset).pack(side=tk.LEFT)
        ttk.Label(
            footer,
            text=f"Config file: {config_path or default_config_path()}",
            style="BgMuted.TLabel",
        ).pack(side=tk.RIGHT)

        self.apply_theme(palette, self._font_scale)

    def _make_theme_click(self, key: str) -> Callable[[tk.Event[tk.Misc]], None]:
        def _click(_event: tk.Event[tk.Misc]) -> None:
            self._pick_theme(key)

        return _click

    def _build_swatch_card(self, parent: tk.Misc, pal: ThemePalette) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=pal.surface,
            highlightthickness=2,
            padx=10,
            pady=8,
            cursor="hand2",
            takefocus=1,
        )
        click_handler = self._make_theme_click(pal.key)
        card.bind("<Return>", click_handler)
        card.bind("<space>", click_handler)
        dots = tk.Frame(card, bg=pal.surface)
        dots.pack(fill=tk.X)
        for col in (pal.bg, pal.accent, pal.secondary):
            swatch = tk.Frame(dots, bg=col, width=16, height=12, highlightthickness=1)
            swatch.configure(highlightbackground=pal.border)
            swatch.pack(side=tk.LEFT, padx=(0, 4))
            swatch.bind("<Button-1>", click_handler)

        title = tk.Label(card, text=pal.display_name, bg=pal.surface, fg=pal.text, anchor=tk.W)
        title.pack(fill=tk.X, pady=(6, 0))
        sub = tk.Label(card, text=pal.category, bg=pal.surface, fg=pal.muted, anchor=tk.W)
        sub.pack(fill=tk.X)

        for widget in (card, dots, title, sub):
            widget.bind("<Button-1>", click_handler)

        self._swatch_cards[pal.key] = (card, title, sub)
        return card

    def _pick_theme(self, key: str) -> None:
        self._selected_theme = key
        self._on_preview_theme(key)

    def _step_scale(self, delta: float) -> None:
        self._font_scale = round(max(0.9, min(1.4, self._font_scale + delta)), 2)
        self._scale_var.set(f"{int(self._font_scale * 100)}%")
        self._on_preview_scale(self._font_scale)

    def _browse_sandbox(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self._sandbox_var.get() or ".")
        if chosen:
            self._sandbox_var.set(chosen)

    def _browse_quarantine(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self._quarantine_var.get() or ".")
        if chosen:
            self._quarantine_var.set(chosen)

    def sync_sandbox_dir(self, path: str) -> None:
        """Keep Preferred Sandbox entry synchronized with header picker changes."""
        self._sandbox_var.set(path)

    def load_from_prefs(self, prefs: UserPreferences) -> None:
        self._selected_theme = prefs.theme if prefs.theme in THEMES else "dark"
        self._sandbox_var.set(prefs.preferred_sandbox_dir)
        self._quarantine_var.set(prefs.quarantine_dir)
        self._font_scale = prefs.font_scale
        self._scale_var.set(f"{int(prefs.font_scale * 100)}%")
        self._reduce_motion_var.set(prefs.reduce_motion)
        self._notifications_var.set(prefs.notifications_enabled)
        self._recursive_var.set(prefs.recursive_default)
        self._watch_interval_var.set(str(prefs.watch_interval))
        self._view_mode_seg.set_value(prefs.report_view_mode, notify=False)
        self._cipher_dd.set_value(prefs.default_cipher, notify=False)
        self._mode_seg.set_value(prefs.default_mode, notify=False)
        self.apply_theme(self._palette, self._font_scale)

    def apply_theme(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self._selected_theme = palette.key
        self._scale_var.set(f"{int(font_scale * 100)}%")
        self._view_mode_seg.apply_palette(palette, font_scale)
        self._cipher_dd.apply_palette(palette, font_scale)
        self._mode_seg.apply_palette(palette, font_scale)

        sans = default_ui_font_family()
        for key, (card, title, sub) in self._swatch_cards.items():
            pal = THEMES[key]
            selected = key == self._selected_theme
            card.configure(
                highlightbackground=palette.accent if selected else pal.border,
                highlightcolor=palette.accent,
            )
            title.configure(font=(sans, scaled_size(9, font_scale), "bold"))
            sub.configure(font=(sans, scaled_size(8, font_scale)))

    def _handle_save(self) -> None:
        try:
            interval = max(0.25, min(10.0, float(self._watch_interval_var.get().strip() or "0.75")))
        except ValueError:
            interval = 0.75
        self._watch_interval_var.set(str(interval))

        updated = UserPreferences(
            preferred_sandbox_dir=self._sandbox_var.get().strip() or "odyssey_test_environment",
            quarantine_dir=self._quarantine_var.get().strip() or "odyssey_antivirus_quarantine",
            theme=self._selected_theme,
            font_scale=self._font_scale,
            reduce_motion=bool(self._reduce_motion_var.get()),
            default_cipher=self._cipher_dd.value,
            default_mode=self._mode_seg.value,
            recursive_default=bool(self._recursive_var.get()),
            watch_interval=interval,
            report_view_mode=self._view_mode_seg.value,
            notifications_enabled=bool(self._notifications_var.get()),
        )
        self._on_save(updated)
