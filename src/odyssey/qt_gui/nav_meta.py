"""Shared navigation metadata for Odyssey Security Lab Qt 6 chrome & Command Palette."""

from __future__ import annotations

NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "DEFENSE",
        (
            ("scanner", "Scanner & Monitor", "shield"),
            ("quarantine", "Quarantine Vault", "vault"),
        ),
    ),
    (
        "LAB TOOLS",
        (
            ("simulator", "Simulator Studio", "flask"),
            ("cipher_lab", "Cipher Lab", "key"),
            ("inspector", "Inspector & Snapshots", "cpu"),
        ),
    ),
    (
        "SYSTEM",
        (
            ("settings", "Settings", "sliders"),
            ("about", "About Odyssey", "info"),
        ),
    ),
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
VIEW_TITLES: dict[str, str] = {k: lbl for _g, items in NAV_GROUPS for k, lbl, _i in items}
VIEW_ICONS: dict[str, str] = {k: ic for _g, items in NAV_GROUPS for k, _lbl, ic in items}
VIEW_SUBTITLES: dict[str, str] = {
    "scanner": "Scan sandboxes, inspect threat findings, and monitor changes live.",
    "quarantine": "Inspect isolated threats with SHA-256 verified restore or permanent purge.",
    "simulator": "Run confined classical-cipher simulations with non-destructive or snapshot mode.",
    "cipher_lab": "Encrypt, decrypt, and cryptanalyze classical ciphers with live IoC frequencies.",
    "inspector": "Verify VM isolation, supported document formats, and pre-run SHA-256 snapshots.",
    "settings": "Customize visual themes, accessibility scaling, sandbox paths, and lab defaults.",
    "about": "Project origin, NTC academic attribution, safety guarantees, and shortcuts.",
}
SANDBOX_AWARE_VIEWS: frozenset[str] = frozenset({"scanner", "simulator", "inspector"})
COLLAPSED_SIDEBAR_WIDTH = 68
