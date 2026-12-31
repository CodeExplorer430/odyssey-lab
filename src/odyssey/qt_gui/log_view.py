"""Modern structured activity & watch log list with level pill badges and filters."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.feedback import clear_layout
from odyssey.qt_gui.icons import make_icon


class ModernLogView(QWidget):
    """Color-coded, filterable, searchable card-row log stream."""

    def __init__(
        self,
        *,
        palette: ThemePalette,
        on_export: Callable[[str], None] | None = None,
        on_notify: Callable[[str, str, str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._on_export = on_export
        self._on_notify = on_notify
        self._entries: list[tuple[str, str, str]] = []
        self._row_widgets: list[QFrame] = []
        self._empty_hint: QLabel | None = None
        self._filter = "ALL"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._chips: dict[str, QPushButton] = {}
        for key, label in (
            ("ALL", "All"),
            ("ALERTS", "Alerts"),
            ("CRYPTO", "Crypto"),
            ("ERRORS", "Errors"),
        ):
            btn = QPushButton(label)
            btn.setProperty("chip", True)
            btn.setProperty("active", key == "ALL")
            btn.clicked.connect(self._make_filter_cmd(key))
            bar.addWidget(btn)
            self._chips[key] = btn

        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter log entries...")
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._render)
        bar.addWidget(self._search, 1)

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("Ghost")
        clear_btn.clicked.connect(self.clear)
        bar.addWidget(clear_btn)

        self._exp_btn = QPushButton("Export")
        self._exp_btn.setObjectName("Ghost")
        self._exp_btn.setIcon(make_icon("download", palette.muted, 14))
        self._exp_btn.clicked.connect(self._export)
        bar.addWidget(self._exp_btn)
        layout.addLayout(bar)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._rows_layout = QVBoxLayout(self._container)
        self._rows_layout.setContentsMargins(2, 2, 6, 2)
        self._rows_layout.setSpacing(4)
        self._rows_layout.addStretch(1)
        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll, 1)
        self._render()

    def _make_filter_cmd(self, key: str) -> Callable[[], None]:
        def _cmd() -> None:
            self._filter = key
            for k, btn in self._chips.items():
                btn.setProperty("active", k == key)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
            self._render()

        return _cmd

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._exp_btn.setIcon(make_icon("download", palette.muted, 14))
        self._render()

    def append_entry(self, level: str, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        lvl = level.upper()
        self._entries.append((stamp, lvl, message))
        if len(self._entries) > 300:
            self._entries = self._entries[-300:]
        if not self._matches(lvl, message):
            return
        if self._empty_hint is not None:
            self._empty_hint.hide()
            self._rows_layout.removeWidget(self._empty_hint)
            self._empty_hint.deleteLater()
            self._empty_hint = None
        row = self._build_row(stamp, lvl, message)
        insert_idx = max(0, self._rows_layout.count() - 1)
        self._rows_layout.insertWidget(insert_idx, row)
        self._row_widgets.append(row)
        while len(self._row_widgets) > 300:
            oldest = self._row_widgets.pop(0)
            self._rows_layout.removeWidget(oldest)
            oldest.hide()
            oldest.deleteLater()
        QTimer.singleShot(0, self, self._scroll_to_bottom)

    def _scroll_to_bottom(self) -> None:
        bar = self._scroll.verticalScrollBar()
        if bar is not None:
            bar.setValue(bar.maximum())

    def _build_row(self, stamp: str, level: str, msg: str) -> QFrame:
        row_frame = QFrame()
        row_frame.setStyleSheet(
            f"QFrame {{ background-color: {self._palette.surface}; "
            f"border-radius: 7px; border: 1px solid {self._palette.border}; }}"
        )
        r = QHBoxLayout(row_frame)
        r.setContentsMargins(10, 6, 10, 6)
        r.setSpacing(8)

        ts = QLabel(stamp)
        ts.setObjectName("MonoPill")
        r.addWidget(ts)

        lvl_col = self._level_color(level)
        badge = QLabel(level)
        badge.setObjectName("Chip")
        badge.setStyleSheet(
            f"color: {lvl_col}; border: 1px solid {lvl_col}; border-radius: 10px; "
            "padding: 1px 8px; font-weight: 700;"
        )
        r.addWidget(badge)

        text = QLabel(msg)
        text.setWordWrap(True)
        r.addWidget(text, 1)
        return row_frame

    def clear(self) -> None:
        self._entries.clear()
        self._render()

    def _matches(self, level: str, message: str) -> bool:
        if self._filter == "ALERTS" and level not in {"ALERT", "DETECTION", "WARNING"}:
            return False
        if self._filter == "CRYPTO" and level != "CRYPTO":
            return False
        if self._filter == "ERRORS" and level not in {"ERROR", "WARNING"}:
            return False
        needle = self._search.text().strip().lower()
        return not needle or needle in message.lower() or needle in level.lower()

    def _level_color(self, level: str) -> str:
        p = self._palette
        if level in {"ERROR", "ALERT", "DETECTION"}:
            return p.high
        if level == "WARNING":
            return p.medium
        if level == "SUCCESS":
            return p.ok
        if level == "CRYPTO":
            return p.accent
        if level in {"WATCH", "REMOVAL"}:
            return p.secondary
        return p.muted

    def _render(self) -> None:
        self._row_widgets.clear()
        self._empty_hint = None
        clear_layout(self._rows_layout)

        matched = [(s, lvl, m) for s, lvl, m in self._entries if self._matches(lvl, m)]
        if not matched:
            hint = QLabel("No activity log entries yet.")
            hint.setObjectName("Muted")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._empty_hint = hint
            self._rows_layout.addWidget(hint)
            self._rows_layout.addStretch(1)
            return

        for stamp, level, msg in matched:
            row_frame = self._build_row(stamp, level, msg)
            self._row_widgets.append(row_frame)
            self._rows_layout.addWidget(row_frame)
        self._rows_layout.addStretch(1)
        QTimer.singleShot(0, self, self._scroll_to_bottom)

    def _export(self) -> None:
        if not self._entries:
            return
        out, _ = QFileDialog.getSaveFileName(
            self, "Export Activity Log", "odyssey_activity_export.txt", "Text Log (*.txt)"
        )
        if not out:
            return
        lines = [f"[{s}] [{lvl}] {msg}" for s, lvl, msg in self._entries]
        try:
            Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as exc:
            if self._on_notify is not None:
                self._on_notify("Export Failed", str(exc), "error")
            elif self._on_export is not None:
                self._on_export(f"Export failed: {exc}")
            return
        msg = f"Exported log to {Path(out).name}"
        if self._on_notify is not None:
            self._on_notify("Log Exported", msg, "success")
        elif self._on_export is not None:
            self._on_export(msg)
