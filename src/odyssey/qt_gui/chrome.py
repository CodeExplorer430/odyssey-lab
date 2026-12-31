"""Application chrome widgets (TopBar, StatusBar, and re-exported SidebarWidget)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from odyssey.constants import SANDBOX_MARKER_FILE
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.controls import StyledComboBox
from odyssey.qt_gui.feedback import QtArcSpinner
from odyssey.qt_gui.icons import make_icon
from odyssey.qt_gui.nav_meta import (
    COLLAPSED_SIDEBAR_WIDTH,
    NAV_GROUPS,
    SANDBOX_AWARE_VIEWS,
    VIEW_ICONS,
    VIEW_ORDER,
    VIEW_SUBTITLES,
    VIEW_TITLES,
)
from odyssey.qt_gui.sidebar import SidebarWidget

__all__ = [
    "COLLAPSED_SIDEBAR_WIDTH",
    "NAV_GROUPS",
    "SANDBOX_AWARE_VIEWS",
    "VIEW_ICONS",
    "VIEW_ORDER",
    "VIEW_SUBTITLES",
    "VIEW_TITLES",
    "SidebarWidget",
    "StatusBarWidget",
    "TopBarWidget",
]


class TopBarWidget(QWidget):
    """Context-aware view header with subtitle, sandbox status pill, and picker."""

    browse_requested = Signal()
    recent_selected = Signal(str)

    def __init__(
        self, initial_sandbox: str, palette: ThemePalette, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        tb = QHBoxLayout(self)
        tb.setContentsMargins(18, 11, 18, 11)
        tb.setSpacing(12)

        t_col = QVBoxLayout()
        t_col.setContentsMargins(0, 0, 0, 0)
        t_col.setSpacing(2)
        self._title_lbl = QLabel("Scanner & Monitor")
        self._title_lbl.setObjectName("ViewTitle")
        self._sub_lbl = QLabel(VIEW_SUBTITLES["scanner"])
        self._sub_lbl.setObjectName("ViewSubtitle")
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        tb.addLayout(t_col)
        tb.addStretch(1)

        self._sandbox_box = QWidget()
        sb_row = QHBoxLayout(self._sandbox_box)
        sb_row.setContentsMargins(0, 0, 0, 0)
        sb_row.setSpacing(8)

        self._guard_pill = QLabel("Unmarked")
        self._guard_pill.setObjectName("SevMed")
        sb_row.addWidget(self._guard_pill)

        self._target_edit = QLineEdit(initial_sandbox)
        self._target_edit.setMinimumWidth(210)
        self._target_edit.setToolTip(initial_sandbox)
        self._target_edit.setCursorPosition(0)
        self._target_edit.textChanged.connect(self.refresh_sandbox_status)
        sb_row.addWidget(self._target_edit)

        self._recent_cb = StyledComboBox(palette)
        self._recent_cb.setMinimumWidth(145)
        self._recent_cb.activated.connect(self._on_recent)
        sb_row.addWidget(self._recent_cb)

        self._browse_btn = QPushButton("Browse")
        self._browse_btn.clicked.connect(self.browse_requested.emit)
        sb_row.addWidget(self._browse_btn)
        tb.addWidget(self._sandbox_box)
        self.refresh_sandbox_status()

    @property
    def sandbox_status_text(self) -> str:
        return self._guard_pill.text()

    def set_view(self, key: str) -> None:
        self._title_lbl.setText(VIEW_TITLES[key])
        self._sub_lbl.setText(VIEW_SUBTITLES.get(key, ""))
        self._sandbox_box.setVisible(key in SANDBOX_AWARE_VIEWS)
        if key in SANDBOX_AWARE_VIEWS:
            self.refresh_sandbox_status()

    def refresh_sandbox_status(self) -> None:
        raw = self._target_edit.text().strip()
        self._target_edit.setToolTip(raw or "Select a sandbox folder")
        path = Path(raw) if raw else None
        if path is None or not path.is_dir():
            text, obj, tip = "Missing", "SevHigh", "Folder does not exist yet."
        elif (path / SANDBOX_MARKER_FILE).is_file():
            text, obj, tip = "Protected", "SevLow", "Verified .odyssey_sandbox guard present."
        else:
            text, obj, tip = "Unmarked", "SevMed", "Folder exists; initialize sandbox before sim."
        self._guard_pill.setText(text)
        self._guard_pill.setObjectName(obj)
        self._guard_pill.setToolTip(tip)
        self._guard_pill.style().unpolish(self._guard_pill)
        self._guard_pill.style().polish(self._guard_pill)

    def target_text(self) -> str:
        return self._target_edit.text().strip()

    def set_target_text(self, path: str) -> None:
        self._target_edit.setText(path)
        self._target_edit.setCursorPosition(0)
        self.refresh_sandbox_status()

    def set_recent_paths(self, paths: list[str]) -> None:
        self._recent_cb.blockSignals(True)
        self._recent_cb.clear()
        for path in paths:
            if path.strip():
                self._recent_cb.addItem(f"Recent: {Path(path).name or path}", userData=path)
        self._recent_cb.blockSignals(False)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._browse_btn.setIcon(make_icon("folder", palette.text, 15))
        self._recent_cb.apply_palette(palette)

    def _on_recent(self, idx: int) -> None:
        chosen = self._recent_cb.itemData(idx)
        if isinstance(chosen, str) and chosen.strip():
            self.recent_selected.emit(chosen)


class StatusBarWidget(QWidget):
    """Pinned bottom status bar with auto-hiding progress, Cancel, and Ctrl+K trigger."""

    command_palette_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        st = QHBoxLayout(self)
        st.setContentsMargins(14, 7, 14, 7)
        st.setSpacing(10)

        self._spinner = QtArcSpinner(palette, size=18)
        st.addWidget(self._spinner)
        self._status_lbl = QLabel("Ready — Press Ctrl+K for Command Palette")
        self._status_lbl.setObjectName("Muted")
        st.addWidget(self._status_lbl, 1)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedWidth(180)
        self._progress.hide()
        st.addWidget(self._progress)

        self._pct_lbl = QLabel("")
        self._pct_lbl.setObjectName("Muted")
        self._pct_lbl.setMinimumWidth(44)
        self._pct_lbl.hide()
        st.addWidget(self._pct_lbl)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setObjectName("Danger")
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.setToolTip("Cancel active operation at the next safe boundary")
        self._cancel_btn.clicked.connect(self.cancel_requested.emit)
        self._cancel_btn.hide()
        st.addWidget(self._cancel_btn)

        self._cmd_btn = QPushButton("Ctrl+K  Commands")
        self._cmd_btn.setObjectName("CompactBtn")
        self._cmd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cmd_btn.clicked.connect(self.command_palette_requested.emit)
        st.addWidget(self._cmd_btn)

    def set_status(self, message: str) -> None:
        self._status_lbl.setText(message)

    def set_cancellable(self, active: bool) -> None:
        """Show or hide the Cancel button while a cancellable worker job is active."""
        self._cancel_btn.setVisible(active)
        self._cancel_btn.setEnabled(active)
        self._cmd_btn.setVisible(not active and not self._progress.isVisible())

    def set_progress(self, pct: int, message: str) -> None:
        active = 0 < pct < 100
        self._progress.setValue(pct)
        self._progress.setVisible(active)
        self._pct_lbl.setText(f"{pct}%" if active else "")
        self._pct_lbl.setVisible(active)
        self._cmd_btn.setVisible(not active and not self._cancel_btn.isVisible())
        self._status_lbl.setText(message)

    def set_spinning(self, active: bool, *, reduce_motion: bool = False) -> None:
        self._spinner.set_active(active, reduce_motion=reduce_motion)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._spinner.set_palette(palette)
        self._cmd_btn.setIcon(make_icon("search", palette.muted, 13))
