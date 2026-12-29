"""Dynamic ttk style builder and font scaling helpers for Odyssey Workbench."""

from __future__ import annotations

import contextlib
import sys
import tkinter as tk
from tkinter import ttk

from odyssey.gui.palettes import THEME_ORDER, THEMES, ThemePalette, contrast_ratio

__all__ = [
    "THEMES",
    "THEME_ORDER",
    "ThemePalette",
    "apply_ttk_theme",
    "contrast_ratio",
    "default_mono_font_family",
    "default_ui_font_family",
    "scaled_size",
]


def default_ui_font_family() -> str:
    """Select clean cross-platform sans-serif font family."""
    if sys.platform == "darwin":
        return "SF Pro Text"
    if sys.platform.startswith("win"):
        return "Segoe UI"
    return "DejaVu Sans"


def default_mono_font_family() -> str:
    """Select clean cross-platform monospace font family."""
    if sys.platform == "darwin":
        return "Menlo"
    if sys.platform.startswith("win"):
        return "Consolas"
    return "DejaVu Sans Mono"


def scaled_size(base_pt: int, scale: float) -> int:
    """Scale font point size within accessible bounds."""
    return max(8, round(base_pt * scale))


def apply_ttk_theme(
    root: tk.Tk,
    style: ttk.Style,
    palette: ThemePalette,
    font_scale: float = 1.0,
) -> None:
    """Apply an Odyssey ThemePalette to ttk widgets, scrollbars, menus, and Tk root."""
    with contextlib.suppress(tk.TclError):
        style.theme_use("clam")

    sans = default_ui_font_family()
    base_sz = scaled_size(10, font_scale)
    heading_sz = scaled_size(11, font_scale)
    title_sz = scaled_size(14, font_scale)
    small_sz = scaled_size(9, font_scale)

    root.configure(bg=palette.bg)
    root.option_add("*TCombobox*Listbox*Background", palette.surface)
    root.option_add("*TCombobox*Listbox*Foreground", palette.text)
    root.option_add("*TCombobox*Listbox*selectBackground", palette.selection_bg)
    root.option_add("*TCombobox*Listbox*selectForeground", palette.selection_fg)

    style.configure(".", background=palette.bg, foreground=palette.text, font=(sans, base_sz))
    style.configure("TFrame", background=palette.bg)
    style.configure("Surface.TFrame", background=palette.surface)
    style.configure("Card.TFrame", background=palette.card, relief="flat")

    style.configure("TLabel", background=palette.bg, foreground=palette.text, font=(sans, base_sz))
    style.configure(
        "Surface.TLabel", background=palette.surface, foreground=palette.text, font=(sans, base_sz)
    )
    style.configure(
        "Card.TLabel", background=palette.card, foreground=palette.text, font=(sans, base_sz)
    )
    style.configure(
        "Muted.TLabel", background=palette.surface, foreground=palette.muted, font=(sans, small_sz)
    )
    style.configure(
        "BgMuted.TLabel", background=palette.bg, foreground=palette.muted, font=(sans, small_sz)
    )
    style.configure(
        "SidebarGroup.TLabel",
        background=palette.surface,
        foreground=palette.muted,
        font=(sans, scaled_size(8, font_scale), "bold"),
    )
    style.configure(
        "Title.TLabel",
        background=palette.surface,
        foreground=palette.accent,
        font=(sans, title_sz, "bold"),
    )
    style.configure(
        "ViewTitle.TLabel",
        background=palette.bg,
        foreground=palette.text,
        font=(sans, scaled_size(14, font_scale), "bold"),
    )
    style.configure(
        "Section.TLabel",
        background=palette.bg,
        foreground=palette.accent,
        font=(sans, heading_sz, "bold"),
    )

    style.configure(
        "TButton",
        background=palette.card,
        foreground=palette.text,
        bordercolor=palette.border,
        lightcolor=palette.card,
        darkcolor=palette.card,
        padding=(10, 6),
        font=(sans, base_sz),
    )
    style.map(
        "TButton",
        background=[("active", palette.selection_bg), ("disabled", palette.surface)],
        foreground=[("disabled", palette.muted)],
    )

    style.configure(
        "Accent.TButton",
        background=palette.accent,
        foreground=palette.accent_fg,
        bordercolor=palette.accent,
        lightcolor=palette.accent,
        darkcolor=palette.accent,
        padding=(12, 6),
        font=(sans, base_sz, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[("active", palette.secondary), ("disabled", palette.card)],
        foreground=[("active", palette.accent_fg), ("disabled", palette.muted)],
    )

    style.configure(
        "Nav.TButton",
        background=palette.surface,
        foreground=palette.muted,
        bordercolor=palette.surface,
        lightcolor=palette.surface,
        darkcolor=palette.surface,
        anchor=tk.W,
        padding=(12, 8),
        font=(sans, base_sz),
    )
    style.map(
        "Nav.TButton",
        background=[("active", palette.card)],
        foreground=[("active", palette.text)],
    )
    style.configure(
        "NavActive.TButton",
        background=palette.selection_bg,
        foreground=palette.accent,
        bordercolor=palette.border,
        lightcolor=palette.selection_bg,
        darkcolor=palette.selection_bg,
        anchor=tk.W,
        padding=(12, 8),
        font=(sans, base_sz, "bold"),
    )
    style.map(
        "NavActive.TButton",
        background=[("active", palette.selection_bg)],
        foreground=[("active", palette.accent)],
    )

    style.configure(
        "TMenubutton",
        background=palette.input_bg,
        foreground=palette.text,
        bordercolor=palette.border,
        lightcolor=palette.input_bg,
        darkcolor=palette.input_bg,
        arrowcolor=palette.accent,
        padding=(10, 5),
        font=(sans, base_sz),
    )
    style.map(
        "TMenubutton",
        background=[("active", palette.card), ("disabled", palette.surface)],
        foreground=[("disabled", palette.muted)],
    )

    style.configure(
        "TEntry",
        fieldbackground=palette.input_bg,
        foreground=palette.text,
        bordercolor=palette.border,
        insertcolor=palette.accent,
        padding=5,
    )
    style.configure(
        "TCheckbutton",
        background=palette.bg,
        foreground=palette.text,
        indicatorbackground=palette.input_bg,
        indicatorforeground=palette.accent,
    )
    style.map(
        "TCheckbutton",
        background=[("active", palette.bg), ("selected", palette.bg)],
        foreground=[("active", palette.text)],
    )
    style.configure(
        "Surface.TCheckbutton",
        background=palette.surface,
        foreground=palette.text,
        indicatorbackground=palette.input_bg,
        indicatorforeground=palette.accent,
    )
    style.map(
        "Surface.TCheckbutton",
        background=[("active", palette.surface), ("selected", palette.surface)],
        foreground=[("active", palette.text)],
    )
    style.configure("TLabelframe", background=palette.bg, bordercolor=palette.border)
    style.configure(
        "TLabelframe.Label",
        background=palette.bg,
        foreground=palette.accent,
        font=(sans, small_sz, "bold"),
    )
    style.configure("TSeparator", background=palette.border)

    style.configure(
        "Treeview",
        background=palette.surface,
        fieldbackground=palette.surface,
        foreground=palette.text,
        bordercolor=palette.border,
        rowheight=scaled_size(25, font_scale),
        font=(sans, small_sz),
    )
    style.configure(
        "Treeview.Heading",
        background=palette.card,
        foreground=palette.accent,
        bordercolor=palette.border,
        font=(sans, small_sz, "bold"),
        padding=(6, 5),
    )
    style.map(
        "Treeview",
        background=[("selected", palette.selection_bg)],
        foreground=[("selected", palette.selection_fg)],
    )

    for orient in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(
            orient,
            background=palette.card,
            troughcolor=palette.surface,
            bordercolor=palette.border,
            arrowcolor=palette.muted,
            lightcolor=palette.card,
            darkcolor=palette.card,
            gripcount=0,
        )
        style.map(
            orient,
            background=[("active", palette.selection_bg), ("pressed", palette.accent)],
            arrowcolor=[("active", palette.text)],
        )

    style.configure(
        "Horizontal.TProgressbar",
        background=palette.accent,
        troughcolor=palette.card,
        bordercolor=palette.border,
        lightcolor=palette.accent,
        darkcolor=palette.accent,
        thickness=10,
    )
