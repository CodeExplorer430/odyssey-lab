"""Interactive visual theme swatch card used by Qt SettingsView."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from odyssey.gui.palettes import ThemePalette


class ThemeSwatchCard(QFrame):
    """Clickable, keyboard-accessible visual theme swatch card."""

    def __init__(
        self,
        pal: ThemePalette,
        *,
        on_pick: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pal = pal
        self._on_pick = on_pick
        self._selected = False
        self._active_accent = pal.accent
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"Theme {pal.display_name}")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(6)

        dots = QHBoxLayout()
        dots.setSpacing(6)
        for col in (pal.bg, pal.accent, pal.secondary):
            dot = QFrame()
            dot.setFixedSize(18, 12)
            dot.setStyleSheet(
                f"background-color: {col}; border: 1px solid {pal.border}; border-radius: 4px;"
            )
            dots.addWidget(dot)
        dots.addStretch(1)
        box.addLayout(dots)

        title = QLabel(pal.display_name)
        title.setStyleSheet(f"color: {pal.text}; font-weight: 700; border: none;")
        sub = QLabel(pal.category)
        sub.setObjectName("Muted")
        sub.setStyleSheet(f"color: {pal.muted}; border: none;")
        box.addWidget(title)
        box.addWidget(sub)

    def set_selected(self, selected: bool, active_accent: str) -> None:
        self._selected = selected
        self._active_accent = active_accent
        self._refresh_style()

    def _refresh_style(self) -> None:
        focused = self.hasFocus()
        border = self._active_accent if (self._selected or focused) else self._pal.border
        width = 2 if (self._selected or focused) else 1
        self.setStyleSheet(
            f"QFrame {{ background-color: {self._pal.surface}; "
            f"border: {width}px solid {border}; border-radius: 10px; }}"
        )

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self._refresh_style()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._refresh_style()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_pick(self._pal.key)
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self._on_pick(self._pal.key)
            return
        super().keyPressEvent(event)
