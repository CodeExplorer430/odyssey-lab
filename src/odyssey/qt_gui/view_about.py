"""View 7: About Odyssey with Trojan-Shield emblem, credits, safety & shortcuts."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from odyssey.assets import get_icon_png_path
from odyssey.constants import APP_NAME, APP_VERSION, COURSE_NAME, INSTITUTION
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.controls import wrap_constrained_scroll


class AboutView(QWidget):
    """Structured card-based About view (zero monospace text walls)."""

    def __init__(self, *, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette

        host = QWidget()
        body = QVBoxLayout(host)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(wrap_constrained_scroll(host, max_width=960))

        # Hero Card
        hero = QFrame()
        hero.setObjectName("Card")
        h_row = QHBoxLayout(hero)
        h_row.setContentsMargins(18, 16, 18, 16)
        h_row.setSpacing(16)

        icon_path = get_icon_png_path(size=64)
        if icon_path.is_file():
            logo = QLabel()
            pix = QPixmap(str(icon_path)).scaled(
                68,
                68,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo.setPixmap(pix)
            h_row.addWidget(logo)

        htext = QVBoxLayout()
        htext.setSpacing(4)
        t = QLabel(f"{APP_NAME} v{APP_VERSION}")
        t.setObjectName("ViewTitle")
        s = QLabel(f"{INSTITUTION}  •  {COURSE_NAME}")
        s.setObjectName("Muted")
        htext.addWidget(t)
        htext.addWidget(s)
        h_row.addLayout(htext, 1)
        body.addWidget(hero)

        # Story & Attribution Card
        lore = QFrame()
        lore.setObjectName("Card")
        lb = QVBoxLayout(lore)
        lb.setContentsMargins(16, 14, 16, 14)
        lb.setSpacing(8)
        lh = QLabel('Why "Odyssey"?')
        lh.setObjectName("SectionHeading")
        lp = QLabel(
            "Named by Rhence Bryan G. Tavera after Homer's ancient Greek epic, The Odyssey. "
            "In classical mythology, Odysseus devised the Trojan Horse—the historical origin "
            'of the term "Trojan" in cybersecurity. Our Trojan-Shield emblem pairs the wooden '
            "horse silhouette inside a Greek Hoplite defense shield to reflect both halves of "
            "Information Assurance: understanding threat mechanics to build resilient defense."
        )
        lp.setWordWrap(True)
        lb.addWidget(lh)
        lb.addWidget(lp)

        cred_grid = QGridLayout()
        cred_grid.setSpacing(6)
        for idx, (role, name) in enumerate(
            (
                (
                    "Student / Project Owner",
                    "Rhence Bryan G. Tavera (BSIT, National Teachers College)",
                ),
                ("Engineering Contributor", "Miguel Harvey N. Velasco"),
                ("License", "MIT License — Academic & Authorized Lab Use Only"),
            )
        ):
            rl = QLabel(role)
            rl.setObjectName("Muted")
            nl = QLabel(name)
            nl.setStyleSheet("font-weight: 600;")
            cred_grid.addWidget(rl, idx, 0)
            cred_grid.addWidget(nl, idx, 1)
        cred_grid.setColumnStretch(1, 1)
        lb.addLayout(cred_grid)
        body.addWidget(lore)

        # Safety Guarantees Card
        safe = QFrame()
        safe.setObjectName("Card")
        sb = QVBoxLayout(safe)
        sb.setContentsMargins(16, 14, 16, 14)
        sb.setSpacing(8)
        sh = QLabel("Safety Guarantees")
        sh.setObjectName("SectionHeading")
        sb.addWidget(sh)
        for line in (
            "SandboxGuard restricts simulator writes to verified sandbox folders "
            "and blocks symlinks.",
            "Non-Destructive mode keeps originals untouched; Reversible Replace "
            "captures SHA-256 snapshots.",
            "Supports classical classroom ciphers only (Caesar/ROT13, Atbash, "
            "Baconian, Substitution, Vigenere).",
            "Offline by design: zero OS persistence, zero network/C2 traffic, "
            "zero privilege escalation.",
        ):
            lbl = QLabel(f"•  {line}")
            lbl.setWordWrap(True)
            sb.addWidget(lbl)
        body.addWidget(safe)

        # Keyboard Shortcuts Card
        keys = QFrame()
        keys.setObjectName("Card")
        kb = QVBoxLayout(keys)
        kb.setContentsMargins(16, 14, 16, 14)
        kb.setSpacing(8)
        kh = QLabel("Keyboard Shortcuts")
        kh.setObjectName("SectionHeading")
        kb.addWidget(kh)

        k_grid = QGridLayout()
        k_grid.setSpacing(8)
        shortcuts = (
            ("Ctrl+K", "Open Command Palette (views, actions, themes)"),
            ("Ctrl+1 .. Ctrl+7", "Switch sidebar workspace views"),
            ("Ctrl+B", "Collapse or expand left sidebar"),
            ("Ctrl+S", "Scan the active sandbox directory"),
            ("Ctrl+R", "Recover and clean detected threats"),
            ("Ctrl+T", "Cycle through all 6 visual themes"),
            ("Ctrl+= / Ctrl+-", "Adjust UI text scale (90% - 140%)"),
            ("Ctrl+0", "Reset text scale to 100%"),
            ("F1", "Open About & Shortcuts"),
        )
        for idx, (combo, desc) in enumerate(shortcuts):
            pill = QLabel(combo)
            pill.setObjectName("MonoPill")
            k_grid.addWidget(pill, idx, 0, alignment=Qt.AlignmentFlag.AlignLeft)
            k_grid.addWidget(QLabel(desc), idx, 1)
        k_grid.setColumnStretch(1, 1)
        kb.addLayout(k_grid)
        body.addWidget(keys)
        body.addStretch(1)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
