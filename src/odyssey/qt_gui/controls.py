"""Modern custom-painted Qt 6 controls for Odyssey Security Lab."""

from __future__ import annotations

import contextlib
from collections.abc import Callable

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QWidget,
)

from odyssey.gui.palettes import ThemePalette


class StyledComboBox(QComboBox):
    """QComboBox with crisp HiDPI QPainter vector chevron on the right edge."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = (
            self._palette.accent
            if (self.underMouse() or self.hasFocus()) and self.isEnabled()
            else self._palette.muted
        )
        pen = QPen(QColor(color), 1.75)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)

        cx = self.width() - 15.0
        cy = self.height() / 2.0
        path = QPainterPath()
        path.moveTo(cx - 4.2, cy - 2.0)
        path.lineTo(cx, cy + 2.3)
        path.lineTo(cx + 4.2, cy - 2.0)
        p.drawPath(path)
        p.end()


class ModernCheckBox(QCheckBox):
    """Rounded checkbox with crisp anti-aliased vector checkmark glyph."""

    def __init__(
        self,
        text: str = "",
        *,
        palette: ThemePalette,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._palette = palette
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(24)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        w = 18 + (9 + fm.horizontalAdvance(self.text()) if self.text() else 0) + 6
        h = max(24, fm.height() + 6)
        return QSize(w, h)

    def hitButton(self, pos: object) -> bool:
        return True

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self._palette
        checked = self.isChecked()
        hovered = self.underMouse() or self.hasFocus()

        box_size = 18.0
        y = (self.height() - box_size) / 2.0
        rect = QRectF(1.0, y, box_size, box_size)

        if checked:
            border_c = pal.text if self.hasFocus() else pal.accent
            p.setPen(QPen(QColor(border_c), 1.8 if self.hasFocus() else 1.5))
            p.setBrush(QColor(pal.accent))
            p.drawRoundedRect(rect, 5.0, 5.0)
            pen = QPen(QColor(pal.accent_fg), 2.1)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawLine(QPointF(5.2, y + 9.4), QPointF(8.3, y + 12.6))
            p.drawLine(QPointF(8.3, y + 12.6), QPointF(14.5, y + 6.0))
        else:
            border = pal.accent if hovered else pal.border
            p.setPen(QPen(QColor(border), 1.5))
            p.setBrush(QColor(pal.input_bg))
            p.drawRoundedRect(rect, 5.0, 5.0)

        if self.text():
            p.setPen(QColor(pal.text if self.isEnabled() else pal.muted))
            text_rect = QRectF(27.0, 0.0, max(0.0, self.width() - 28.0), float(self.height()))
            p.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )
        p.end()


class ToggleSwitch(QCheckBox):
    """Animated pill toggle switch (40x22px) honoring Reduce Motion."""

    def __init__(
        self,
        text: str = "",
        *,
        palette: ThemePalette,
        reduce_motion: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._palette = palette
        self.reduce_motion = reduce_motion
        self._offset = 0.0
        self._anim: QVariantAnimation | None = None
        self._suppress_anim = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(26)
        self.toggled.connect(self._on_toggled)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def setChecked(self, checked: bool) -> None:
        if self._anim is not None:
            with contextlib.suppress(RuntimeError):
                self._anim.stop()
            self._anim = None
        self._suppress_anim = True
        try:
            super().setChecked(checked)
        finally:
            self._suppress_anim = False
        self._offset = 1.0 if checked else 0.0
        self.update()

    def _clear_anim(self, anim: QVariantAnimation) -> None:
        if self._anim is anim:
            self._anim = None

    def _on_toggled(self, checked: bool) -> None:
        if self._suppress_anim:
            return
        target = 1.0 if checked else 0.0
        if self.reduce_motion:
            self._offset = target
            self.update()
            return
        if self._anim is not None:
            with contextlib.suppress(RuntimeError):
                self._anim.stop()
            self._anim = None
        anim = QVariantAnimation(self)
        anim.setDuration(150)
        anim.setStartValue(self._offset)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self._set_offset)
        anim.finished.connect(lambda a=anim: self._clear_anim(a))
        self._anim = anim
        anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _set_offset(self, val: object) -> None:
        self._offset = float(val) if isinstance(val, (int, float)) else 0.0
        self.update()

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        w = 40 + (10 + fm.horizontalAdvance(self.text()) if self.text() else 0) + 6
        h = max(26, fm.height() + 6)
        return QSize(w, h)

    def hitButton(self, pos: object) -> bool:
        return True

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self._palette
        tw, th = 40.0, 22.0
        y = (self.height() - th) / 2.0
        track = QRectF(1.0, y, tw, th)

        if self.isChecked():
            border_c = pal.text if self.hasFocus() else pal.accent
            p.setPen(QPen(QColor(border_c), 1.8 if self.hasFocus() else 1.4))
            p.setBrush(QColor(pal.accent))
            thumb_color = pal.accent_fg
        else:
            border = pal.accent if (self.underMouse() or self.hasFocus()) else pal.border
            p.setPen(QPen(QColor(border), 1.4))
            p.setBrush(QColor(pal.input_bg))
            thumb_color = pal.muted
        p.drawRoundedRect(track, th / 2.0, th / 2.0)

        d = 16.0
        tx = 4.0 + self._offset * (tw - d - 6.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(thumb_color))
        p.drawEllipse(QRectF(tx, y + (th - d) / 2.0, d, d))

        if self.text():
            p.setPen(QColor(pal.text if self.isEnabled() else pal.muted))
            text_rect = QRectF(50.0, 0.0, max(0.0, self.width() - 52.0), float(self.height()))
            p.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.text(),
            )
        p.end()


class SegmentedBar(QFrame):
    """Unified recessed track housing mutually exclusive pill segments."""

    selection_changed = Signal(str)

    def __init__(
        self,
        items: tuple[tuple[str, str], ...],
        *,
        initial: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SegmentedBar")
        self._buttons: dict[str, QPushButton] = {}
        self._active = initial or (items[0][0] if items else "")

        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        for key, label in items:
            btn = QPushButton(label.replace("&", "&&"))
            btn.setProperty("segment", True)
            btn.setProperty("active", key == self._active)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self._make_cmd(key))
            row.addWidget(btn)
            self._buttons[key] = btn

    @property
    def active_key(self) -> str:
        return self._active

    def _make_cmd(self, key: str) -> Callable[[], None]:
        def _cmd() -> None:
            self.set_active(key, emit=True)

        return _cmd

    def set_active(self, key: str, *, emit: bool = False) -> None:
        if key not in self._buttons:
            return
        changed = key != self._active
        self._active = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if emit and changed:
            self.selection_changed.emit(key)


def wrap_constrained_scroll(content: QWidget, *, max_width: int = 960) -> QScrollArea:
    """Wrap a single-column view in a centered max-width QScrollArea."""
    content.setMaximumWidth(max_width)
    shell = QWidget()
    outer = QHBoxLayout(shell)
    outer.setContentsMargins(16, 14, 16, 14)
    outer.setSpacing(0)
    outer.addStretch(1)
    outer.addWidget(content, 10)
    outer.addStretch(1)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(shell)
    return scroll
