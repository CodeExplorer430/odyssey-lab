"""View 2: Quarantine Vault powered by QuarantineCardList."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.gui.palettes import ThemePalette
from odyssey.models import QuarantineRecord
from odyssey.qt_gui.feedback import clear_layout
from odyssey.qt_gui.icons import make_icon


def format_quarantine_timestamp(raw: str) -> str:
    """Convert ISO-8601 quarantine timestamp to a concise UTC human-readable label."""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%b %d, %Y  •  %H:%M UTC")
    except ValueError:
        return raw


class QuarantineCardList(QWidget):
    """Modern card list for quarantined items with inline Restore and Purge buttons."""

    PAGE_SIZE = 100
    restore_requested = Signal(str)
    purge_requested = Signal(str)
    copy_hash_requested = Signal(str)

    def __init__(self, *, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._records: list[QuarantineRecord] = []
        self._visible_limit = self.PAGE_SIZE
        self._rendered_count = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(120)
        self._search_timer.timeout.connect(self._render)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter quarantined files by name, reason, or SHA-256...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(lambda _t: self._reset_and_schedule())
        layout.addWidget(self._search)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._cards_layout = QVBoxLayout(self._container)
        self._cards_layout.setContentsMargins(2, 2, 6, 2)
        self._cards_layout.setSpacing(8)
        self._cards_layout.addStretch(1)
        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll, 1)

        self._render()

    def _reset_and_schedule(self) -> None:
        self._visible_limit = self.PAGE_SIZE
        self._search_timer.start()

    def visible_count(self) -> int:
        return self._rendered_count

    def show_more(self, *, show_all: bool = False) -> None:
        """Expand rendered quarantine cards incrementally."""
        self._visible_limit = (
            len(self._records) if show_all else (self._visible_limit + self.PAGE_SIZE)
        )
        self._render()

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._render()

    def set_records(self, records: list[QuarantineRecord]) -> None:
        self._records = list(records)
        self._visible_limit = self.PAGE_SIZE
        self._render()

    def _render(self) -> None:
        self._container.setUpdatesEnabled(False)
        try:
            clear_layout(self._cards_layout)

            needle = self._search.text().strip().lower()
            shown = [
                r
                for r in self._records
                if not needle
                or needle in r.original_path.lower()
                or needle in r.reason.lower()
                or needle in r.sha256.lower()
            ]

            if not shown:
                self._rendered_count = 0
                empty = QFrame()
                empty.setObjectName("EmptyCard")
                empty.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
                box = QVBoxLayout(empty)
                box.setContentsMargins(24, 28, 24, 28)
                box.setSpacing(8)
                lbl = QLabel(
                    "Quarantine Vault is Empty" if not self._records else "No Matching Items"
                )
                lbl.setObjectName("SectionHeading")
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                sub = QLabel(
                    "Run 'Recover & Clean' from Scanner & Monitor to isolate threats safely here."
                    if not self._records
                    else "Try clearing your search filter."
                )
                sub.setObjectName("Muted")
                sub.setWordWrap(True)
                sub.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
                sub.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
                box.addWidget(lbl)
                box.addWidget(sub)
                self._cards_layout.addWidget(empty)
                self._cards_layout.addStretch(1)
                return

            visible_recs = shown[: self._visible_limit]
            self._rendered_count = len(visible_recs)
            for rec in visible_recs:
                card = QFrame()
                card.setObjectName("QuarantineCard")
                card.setMinimumHeight(74)
                row = QHBoxLayout(card)
                row.setContentsMargins(14, 10, 14, 10)
                row.setSpacing(12)

                info = QVBoxLayout()
                info.setSpacing(4)
                head = QHBoxLayout()
                head.setSpacing(8)
                name_lbl = QLabel(Path(rec.original_path).name)
                name_lbl.setStyleSheet("font-weight: 700;")
                name_lbl.setWordWrap(True)
                name_lbl.setToolTip(rec.original_path)
                size_chip = QLabel(f"{rec.file_size} B")
                size_chip.setObjectName("Chip")
                sha_chip = QLabel(rec.sha256[:16])
                sha_chip.setObjectName("MonoPill")
                copy_btn = QPushButton()
                copy_btn.setObjectName("Ghost")
                copy_btn.setAccessibleName("Copy SHA-256 hash")
                copy_btn.setIcon(make_icon("copy", self._palette.muted, 14))
                copy_btn.setToolTip("Copy full SHA-256 digest")
                copy_btn.setFixedSize(24, 24)
                sha_val = rec.sha256
                copy_btn.clicked.connect(
                    lambda _c=False, h=sha_val: self.copy_hash_requested.emit(h)
                )
                head.addWidget(name_lbl, 1)
                head.addWidget(size_chip)
                head.addWidget(sha_chip)
                head.addWidget(copy_btn)
                info.addLayout(head)

                ts = format_quarantine_timestamp(rec.quarantined_at)
                sub_lbl = QLabel(f"{rec.reason}  •  {ts}")
                sub_lbl.setObjectName("Muted")
                sub_lbl.setWordWrap(True)
                info.addWidget(sub_lbl)
                row.addLayout(info, 1)

                qid = rec.quarantine_id
                rest_btn = QPushButton("Restore")
                rest_btn.setObjectName("Primary")
                rest_btn.setIcon(make_icon("restore", self._palette.accent_fg, 14))
                rest_btn.clicked.connect(lambda _c=False, i=qid: self.restore_requested.emit(i))
                row.addWidget(rest_btn)

                purge_btn = QPushButton("Purge")
                purge_btn.setObjectName("Danger")
                purge_btn.setIcon(make_icon("trash", self._palette.high, 14))
                purge_btn.clicked.connect(lambda _c=False, i=qid: self.purge_requested.emit(i))
                row.addWidget(purge_btn)

                self._cards_layout.addWidget(card)
            remaining = len(shown) - len(visible_recs)
            if remaining > 0:
                more_bar = QFrame()
                more_bar.setObjectName("Card")
                m_row = QHBoxLayout(more_bar)
                m_row.setContentsMargins(12, 8, 12, 8)
                m_row.setSpacing(8)
                m_lbl = QLabel(f"Showing {len(visible_recs)} of {len(shown)} items")
                m_lbl.setObjectName("Muted")
                m_row.addWidget(m_lbl, 1)
                m_btn = QPushButton(f"Show {min(self.PAGE_SIZE, remaining)} More")
                m_btn.setObjectName("CompactBtn")
                m_btn.clicked.connect(lambda: self.show_more(show_all=False))
                m_row.addWidget(m_btn)
                a_btn = QPushButton("Show All")
                a_btn.setObjectName("CompactBtn")
                a_btn.clicked.connect(lambda: self.show_more(show_all=True))
                m_row.addWidget(a_btn)
                self._cards_layout.addWidget(more_bar)
            self._cards_layout.addStretch(1)
        finally:
            self._container.setUpdatesEnabled(True)


class QuarantineView(QWidget):
    """Quarantine vault view with rich per-item Restore and Purge cards."""

    vault_changed = Signal(int)

    def __init__(
        self,
        *,
        palette: ThemePalette,
        quarantine: QuarantineManager,
        on_notify: Callable[[str, str, str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._quarantine = quarantine
        self._on_notify = on_notify

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self._refresh_btn = QPushButton("Refresh Vault")
        self._refresh_btn.clicked.connect(self.refresh)
        bar.addWidget(self._refresh_btn)

        self._purge_all_btn = QPushButton("Purge All")
        self._purge_all_btn.setObjectName("Danger")
        self._purge_all_btn.clicked.connect(self._purge_all)
        bar.addWidget(self._purge_all_btn)

        bar.addStretch(1)
        self._count_chip = QLabel("0 items in vault")
        self._count_chip.setObjectName("Chip")
        bar.addWidget(self._count_chip)
        layout.addLayout(bar)

        self._list = QuarantineCardList(palette=palette)
        self._list.restore_requested.connect(self._restore_one)
        self._list.purge_requested.connect(self._purge_one)
        self._list.copy_hash_requested.connect(self._copy_sha)
        layout.addWidget(self._list, 1)

        content.setMaximumWidth(960)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(0)
        outer.addStretch(1)
        outer.addWidget(content, 10)
        outer.addStretch(1)

        self.apply_palette(palette)
        self.refresh()

    def _copy_sha(self, sha_hash: str) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(sha_hash)
        self._on_notify("Hash Copied", f"SHA-256: {sha_hash[:24]}...", "success")

    def item_count(self) -> int:
        return len(self._quarantine.list_records())

    def set_quarantine(self, quarantine: QuarantineManager) -> None:
        self._quarantine = quarantine
        self.refresh()

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._refresh_btn.setIcon(make_icon("restore", palette.text, 15))
        self._purge_all_btn.setIcon(make_icon("trash", palette.high, 15))
        self._list.set_palette(palette)

    def refresh(self) -> None:
        records = self._quarantine.list_records()
        self._count_chip.setText(f"{len(records)} item(s) in vault")
        self._list.set_records(records)
        self.vault_changed.emit(len(records))

    def _restore_one(self, qid: str) -> None:
        try:
            restored = self._quarantine.restore_item(qid, verify_hash=True)
            self.refresh()
            self._on_notify(
                "File Restored",
                f"Restored {restored.name} with verified SHA-256.",
                "success",
            )
        except Exception as exc:
            self._on_notify("Restore Failed", str(exc), "error")

    def _purge_one(self, qid: str) -> None:
        reply = QMessageBox.question(
            self,
            "Confirm Permanent Purge",
            f"Permanently delete quarantined item {qid}?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self._quarantine.purge_item(qid)
            self.refresh()
            self._on_notify("Purged", f"Deleted {qid} from vault.", "info")
        except (KeyError, OSError, ValueError) as exc:
            self._on_notify("Purge Failed", str(exc), "error")

    def _purge_all(self) -> None:
        records = self._quarantine.list_records()
        if not records:
            return
        reply = QMessageBox.question(
            self,
            "Confirm Purge All",
            f"Permanently delete all {len(records)} quarantined item(s)?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            count = self._quarantine.purge_all()
            self.refresh()
            self._on_notify("Vault Cleared", f"Deleted {count} item(s).", "info")
        except (KeyError, OSError, ValueError) as exc:
            self._on_notify("Purge Failed", str(exc), "error")
