"""WCAG AA+ verified theme palette definitions (6 curated themes)."""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """Color tokens for an Odyssey Workbench visual theme."""

    key: str
    display_name: str
    category: str
    bg: str
    surface: str
    card: str
    border: str
    text: str
    muted: str
    accent: str
    accent_fg: str
    secondary: str
    high: str
    medium: str
    ok: str
    input_bg: str
    selection_bg: str
    selection_fg: str


THEMES: dict[str, ThemePalette] = {
    "dark": ThemePalette(
        key="dark",
        display_name="Aegean Obsidian",
        category="Dark",
        bg="#0B1120",
        surface="#111A2E",
        card="#19243B",
        border="#334463",
        text="#F8FAFC",
        muted="#B4C3D6",
        accent="#E5C158",
        accent_fg="#0B1120",
        secondary="#2DD4BF",
        high="#F87171",
        medium="#FBBF24",
        ok="#4ADE80",
        input_bg="#0E1628",
        selection_bg="#243452",
        selection_fg="#F8FAFC",
    ),
    "spartan": ThemePalette(
        key="spartan",
        display_name="Spartan Forge",
        category="Dark",
        bg="#141113",
        surface="#1D181B",
        card="#272024",
        border="#41353C",
        text="#FAF5F5",
        muted="#C9B8BE",
        accent="#F0A35E",
        accent_fg="#141113",
        secondary="#F472B6",
        high="#FB7185",
        medium="#FBBF24",
        ok="#4ADE80",
        input_bg="#181316",
        selection_bg="#3A2B33",
        selection_fg="#FAF5F5",
    ),
    "cypress": ThemePalette(
        key="cypress",
        display_name="Midnight Cypress",
        category="Dark",
        bg="#0A1412",
        surface="#101F1C",
        card="#172B27",
        border="#284740",
        text="#F2FAF8",
        muted="#AEC9C2",
        accent="#34D399",
        accent_fg="#0A1412",
        secondary="#E5C158",
        high="#F87171",
        medium="#FBBF24",
        ok="#4ADE80",
        input_bg="#0D1916",
        selection_bg="#213E37",
        selection_fg="#F2FAF8",
    ),
    "light": ThemePalette(
        key="light",
        display_name="Marble Parchment",
        category="Light",
        bg="#F4F1EA",
        surface="#FFFFFF",
        card="#ECE7DC",
        border="#B8B09E",
        text="#111827",
        muted="#475569",
        accent="#735004",
        accent_fg="#FFFFFF",
        secondary="#0B5D56",
        high="#B91C1C",
        medium="#B45309",
        ok="#15803D",
        input_bg="#FFFFFF",
        selection_bg="#DFD8C8",
        selection_fg="#111827",
    ),
    "daylight": ThemePalette(
        key="daylight",
        display_name="Attic Daylight",
        category="Light",
        bg="#F1F5F9",
        surface="#FFFFFF",
        card="#E2E8F0",
        border="#B4C2D4",
        text="#0F172A",
        muted="#475569",
        accent="#1D4ED8",
        accent_fg="#FFFFFF",
        secondary="#0B6B63",
        high="#B91C1C",
        medium="#B45309",
        ok="#15803D",
        input_bg="#FFFFFF",
        selection_bg="#DBEAFE",
        selection_fg="#0F172A",
    ),
    "high-contrast": ThemePalette(
        key="high-contrast",
        display_name="High Contrast",
        category="Accessibility",
        bg="#000000",
        surface="#0A0A0A",
        card="#161616",
        border="#FFFFFF",
        text="#FFFFFF",
        muted="#E5E7EB",
        accent="#FFD700",
        accent_fg="#000000",
        secondary="#00FFFF",
        high="#FF5555",
        medium="#FFD700",
        ok="#00FF7F",
        input_bg="#000000",
        selection_bg="#1F2937",
        selection_fg="#FFFFFF",
    ),
}

THEME_ORDER: tuple[str, ...] = ("dark", "spartan", "cypress", "light", "daylight", "high-contrast")


def _relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a `#RRGGBB` color string."""
    raw = hex_color.lstrip("#")
    r, g, b = (int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _linear(ch: float) -> float:
        return ch / 12.92 if ch <= 0.03928 else ((ch + 0.055) / 1.055) ** 2.4

    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_ratio(color_a: str, color_b: str) -> float:
    """Compute WCAG 2.1 contrast ratio between two `#RRGGBB` colors."""
    lum_a = _relative_luminance(color_a)
    lum_b = _relative_luminance(color_b)
    return (max(lum_a, lum_b) + 0.05) / (min(lum_a, lum_b) + 0.05)


def default_ui_font_family() -> str:
    """Return a clean cross-platform sans-serif UI font family."""
    if sys.platform.startswith("win"):
        return "Segoe UI"
    if sys.platform == "darwin":
        return "Helvetica Neue"
    return "DejaVu Sans"


def default_mono_font_family() -> str:
    """Return a clean cross-platform monospace font family."""
    if sys.platform.startswith("win"):
        return "Consolas"
    if sys.platform == "darwin":
        return "Menlo"
    return "DejaVu Sans Mono"


def scaled_size(base_pt: int, font_scale: float) -> int:
    """Compute a clamped integer font size for a given scale factor."""
    clamped = max(0.9, min(1.4, font_scale))
    return max(8, round(base_pt * clamped))
