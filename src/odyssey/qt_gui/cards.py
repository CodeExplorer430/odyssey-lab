"""Modern rich card-list components replacing retro listboxes & Treeviews."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from odyssey.gui.friendly_labels import finding_label
from odyssey.gui.palettes import ThemePalette
from odyssey.models import ThreatFinding
from odyssey.qt_gui.feedback import clear_layout
from odyssey.qt_gui.icons import make_icon


def _severity_obj_name(severity: str) -> str:
    if severity == "HIGH":
        return "SevHigh"
    if severity == "MEDIUM":
        return "SevMed"
    return "SevLow"


class FindingCard(QFrame):
    """Clickable multi-line finding card with severity pill, chips, and inline Copy SHA."""

    clicked = Signal(object)
    copy_hash_requested = Signal(str)

    def __init__(
        self,
        finding: ThreatFinding,
        *,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._finding = finding
        self.setObjectName("FindingCard")
        self.setProperty("selected", False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"{finding.severity.value} finding: {Path(finding.file_path).name}")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setMinimumHeight(78)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        sev = QLabel(finding.severity.value)
        sev.setObjectName(_severity_obj_name(finding.severity.value))
        top.addWidget(sev)

        fname = QLabel(Path(finding.file_path).name)
        fname.setStyleSheet("font-weight: 700;")
        fname.setWordWrap(True)
        fname.setToolTip(finding.file_path)
        top.addWidget(fname, 1)

        cat = QLabel(finding_label(finding.finding_type))
        cat.setObjectName("Chip")
        top.addWidget(cat)

        if finding.document_type and finding.document_type != "<none>":
            ext = QLabel(finding.document_type.upper())
            ext.setObjectName("MonoPill")
            top.addWidget(ext)
        root.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        desc = QLabel(finding.description)
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        bottom.addWidget(desc, 1)

        if finding.file_hash:
            sha_lbl = QLabel(finding.file_hash[:14])
            sha_lbl.setObjectName("MonoPill")
            bottom.addWidget(sha_lbl)

            copy_btn = QPushButton()
            copy_btn.setObjectName("Ghost")
            copy_btn.setIcon(make_icon("copy", palette.muted, 14))
            copy_btn.setToolTip("Copy full SHA-256 digest")
            copy_btn.setAccessibleName("Copy SHA-256 hash")
            copy_btn.setFixedSize(26, 26)
            sha_val = finding.file_hash
            copy_btn.clicked.connect(lambda: self.copy_hash_requested.emit(sha_val))
            bottom.addWidget(copy_btn)
        root.addLayout(bottom)

    @property
    def finding(self) -> ThreatFinding:
        return self._finding

    def set_selected(self, selected: bool) -> None:
        if bool(self.property("selected")) == selected:
            return
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._finding)
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self.clicked.emit(self._finding)
            return
        super().keyPressEvent(event)


class FindingCardList(QWidget):
    """Searchable, filter-chip-driven scrollable list of rich FindingCards."""

    PAGE_SIZE = 100
    finding_selected = Signal(object)
    copy_hash_requested = Signal(str)

    def __init__(
        self,
        *,
        palette: ThemePalette,
        on_scan_cta: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._on_scan_cta = on_scan_cta
        self._findings: list[ThreatFinding] = []
        self._cards: list[FindingCard] = []
        self._active_filter = "ALL"
        self._selected_key: str | None = None
        self._visible_limit = self.PAGE_SIZE

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(120)
        self._search_timer.timeout.connect(self._render_cards)

        # Search row + Filter Chips row (generous width for both)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search findings by filename, type, or hash...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda _t: self._reset_and_schedule())
        layout.addWidget(self._search)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        self._chips: dict[str, QPushButton] = {}
        for key, label in (
            ("ALL", "All"),
            ("HIGH", "High"),
            ("ENCRYPTED", "Encrypted"),
            ("INFECTED", "Infected"),
            ("ARTIFACT", "Artifacts"),
        ):
            btn = QPushButton(label)
            btn.setProperty("chip", True)
            btn.setProperty("active", key == "ALL")
            btn.clicked.connect(self._make_filter_cmd(key))
            filter_row.addWidget(btn)
            self._chips[key] = btn
        filter_row.addStretch(1)
        layout.addLayout(filter_row)

        # Scrollable cards area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._cards_layout = QVBoxLayout(self._container)
        self._cards_layout.setContentsMargins(2, 2, 6, 2)
        self._cards_layout.setSpacing(8)
        self._cards_layout.addStretch(1)
        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll, 1)

        self._render_cards()

    def _make_filter_cmd(self, key: str) -> Callable[[], None]:
        def _cmd() -> None:
            self.set_filter(key)

        return _cmd

    def _reset_and_schedule(self) -> None:
        self._visible_limit = self.PAGE_SIZE
        self._search_timer.start()

    def set_filter(self, key: str) -> None:
        self._active_filter = key
        self._visible_limit = self.PAGE_SIZE
        for k, btn in self._chips.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._render_cards()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._render_cards()

    def set_findings(self, findings: list[ThreatFinding]) -> None:
        self._findings = list(findings)
        self._selected_key = None
        self._visible_limit = self.PAGE_SIZE
        self._update_chip_counts()
        self._render_cards()

    def show_more(self, *, show_all: bool = False) -> None:
        """Expand the rendered finding card batch incrementally."""
        self._visible_limit = (
            len(self._findings) if show_all else (self._visible_limit + self.PAGE_SIZE)
        )
        self._render_cards()

    def _update_chip_counts(self) -> None:
        base_labels = {
            "ALL": "All",
            "HIGH": "High",
            "ENCRYPTED": "Encrypted",
            "INFECTED": "Infected",
            "ARTIFACT": "Artifacts",
        }
        if not self._findings:
            for key, lbl in base_labels.items():
                self._chips[key].setText(lbl)
            return
        counts = {
            "ALL": len(self._findings),
            "HIGH": sum(1 for f in self._findings if f.severity.value == "HIGH"),
            "ENCRYPTED": sum(1 for f in self._findings if f.finding_type == "encrypted_file"),
            "INFECTED": sum(
                1 for f in self._findings if f.finding_type in {"infected_file", "infected_copy"}
            ),
            "ARTIFACT": sum(1 for f in self._findings if f.finding_type == "virus_artifact"),
        }
        for key, lbl in base_labels.items():
            c = counts[key]
            self._chips[key].setText(f"{lbl} ({c})" if c > 0 or key == "ALL" else lbl)

    def visible_count(self) -> int:
        return len(self._cards)

    def _matches(self, finding: ThreatFinding) -> bool:
        f = self._active_filter
        if f == "HIGH" and finding.severity.value != "HIGH":
            return False
        if f == "ENCRYPTED" and finding.finding_type != "encrypted_file":
            return False
        if f == "INFECTED" and finding.finding_type not in {"infected_file", "infected_copy"}:
            return False
        if f == "ARTIFACT" and finding.finding_type != "virus_artifact":
            return False
        needle = self._search.text().strip().lower()
        if not needle:
            return True
        haystack = (
            f"{finding.file_path} {finding.finding_type} {finding.description} "
            f"{finding.file_hash or ''}"
        ).lower()
        return needle in haystack

    def _clear_cards(self) -> None:
        self._cards.clear()
        clear_layout(self._cards_layout)

    def _render_cards(self) -> None:
        self._container.setUpdatesEnabled(False)
        try:
            self._clear_cards()
            matched = [f for f in self._findings if self._matches(f)]
            if not matched:
                self._cards_layout.addWidget(self._build_empty_state())
                self._cards_layout.addStretch(1)
                return

            shown = matched[: self._visible_limit]
            for finding in shown:
                card = FindingCard(finding, palette=self._palette)
                key = f"{finding.finding_type}:{finding.file_path}"
                card.set_selected(key == self._selected_key)
                card.clicked.connect(self._on_card_clicked)
                card.copy_hash_requested.connect(self.copy_hash_requested.emit)
                self._cards.append(card)
                self._cards_layout.addWidget(card)
            remaining = len(matched) - len(shown)
            if remaining > 0:
                self._cards_layout.addWidget(self._build_more_bar(remaining))
            self._cards_layout.addStretch(1)
        finally:
            self._container.setUpdatesEnabled(True)

    def _build_more_bar(self, remaining: int) -> QFrame:
        bar = QFrame()
        bar.setObjectName("Card")
        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(8)
        lbl = QLabel(f"Showing {len(self._cards)} of {len(self._cards) + remaining} matching")
        lbl.setObjectName("Muted")
        row.addWidget(lbl, 1)
        more_btn = QPushButton(f"Show {min(self.PAGE_SIZE, remaining)} More")
        more_btn.setObjectName("CompactBtn")
        more_btn.clicked.connect(lambda: self.show_more(show_all=False))
        row.addWidget(more_btn)
        all_btn = QPushButton("Show All")
        all_btn.setObjectName("CompactBtn")
        all_btn.clicked.connect(lambda: self.show_more(show_all=True))
        row.addWidget(all_btn)
        return bar

    def _on_card_clicked(self, finding: ThreatFinding) -> None:
        self._selected_key = f"{finding.finding_type}:{finding.file_path}"
        for card in self._cards:
            k = f"{card.finding.finding_type}:{card.finding.file_path}"
            card.set_selected(k == self._selected_key)
        self.finding_selected.emit(finding)

    def _build_empty_state(self) -> QFrame:
        empty = QFrame()
        empty.setObjectName("EmptyCard")
        empty.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        box = QVBoxLayout(empty)
        box.setContentsMargins(24, 28, 24, 28)
        box.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_icon("shield", self._palette.secondary, 36).pixmap(36, 36))
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(icon_lbl)

        title = QLabel("No Matching Findings" if self._findings else "Ready to Scan Sandbox")
        title.setObjectName("SectionHeading")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(title)

        msg = QLabel(
            "Adjust your search query or severity filter chips to view hidden findings."
            if self._findings
            else "Click 'Scan Sandbox' to inspect files for Odyssey signatures, "
            "encrypted artifacts, and classical ciphertexts."
        )
        msg.setObjectName("Muted")
        msg.setWordWrap(True)
        msg.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        msg.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        box.addWidget(msg)

        if not self._findings and self._on_scan_cta is not None:
            box.addSpacing(4)
            cta = QPushButton("Run Sandbox Scan")
            cta.setObjectName("Primary")
            cta.setIcon(make_icon("shield", self._palette.accent_fg, 16))
            cta.clicked.connect(self._on_scan_cta)
            box.addWidget(cta, alignment=Qt.AlignmentFlag.AlignCenter)
        return empty
