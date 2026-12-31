"""Smooth Qt 6 micro-interactions: ArcSpinner, AnimatedMetricCard, FadeStack, Toasts."""

from __future__ import annotations

import contextlib
from typing import Any, cast

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.icons import make_icon


def clear_layout(layout: QLayout) -> None:
    """Recursively hide, detach, and delete all widgets and nested layouts."""
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            continue
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(cast(Any, None))
            widget.deleteLater()
        else:
            child_layout = item.layout()
            if child_layout is not None:
                clear_layout(child_layout)
                child_layout.setParent(cast(Any, None))
                child_layout.deleteLater()


class QtArcSpinner(QWidget):
    """Anti-aliased 60fps rotating arc spinner (static ring when Reduce Motion is on)."""

    def __init__(
        self, palette: ThemePalette, size: int = 18, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._active = False
        self._angle = 0
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._step)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_active(self, active: bool, *, reduce_motion: bool = False) -> None:
        self._active = active
        if active and not reduce_motion:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _step(self) -> None:
        self._angle = (self._angle - 14) % 360
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(2.5, 2.5, self.width() - 5.0, self.height() - 5.0)
        p.setPen(QPen(QColor(self._palette.border), 2.0))
        p.drawEllipse(rect)
        if self._active:
            pen = QPen(QColor(self._palette.accent), 2.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, self._angle * 16, 110 * 16)
        else:
            p.setPen(QPen(QColor(self._palette.ok), 2.0))
            p.drawEllipse(rect)
        p.end()


class AnimatedMetricCard(QFrame):
    """Modern rounded KPI metric card with smooth count-up roll animation."""

    def __init__(
        self,
        label: str,
        *,
        palette: ThemePalette,
        role: str = "text",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricCard")
        self._role = role
        self._value = 0
        self._anim: QVariantAnimation | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(2)

        self._label = QLabel(label)
        self._label.setObjectName("Muted")
        self._num = QLabel("0")
        self._num.setObjectName("KpiValue")
        layout.addWidget(self._label)
        layout.addWidget(self._num)
        self.apply_palette(palette)

    def apply_palette(self, palette: ThemePalette) -> None:
        color_map = {
            "text": palette.text,
            "accent": palette.accent,
            "secondary": palette.secondary,
            "high": palette.high,
            "ok": palette.ok,
        }
        color = color_map.get(self._role, palette.text)
        self._num.setStyleSheet(f"color: {color};")

    def _clear_anim(self, anim: QVariantAnimation) -> None:
        if self._anim is anim:
            self._anim = None

    def set_value(self, target: int, *, reduce_motion: bool = False) -> None:
        if self._anim is not None:
            with contextlib.suppress(RuntimeError):
                self._anim.stop()
            self._anim = None
        if reduce_motion or target == self._value:
            self._value = target
            self._num.setText(str(target))
            return
        anim = QVariantAnimation(self)
        anim.setDuration(260)
        anim.setStartValue(self._value)
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda v: self._num.setText(str(int(v))))
        anim.finished.connect(lambda a=anim: self._clear_anim(a))
        self._anim = anim
        self._value = target
        anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


class FadeStackedWidget(QStackedWidget):
    """Stacked view container with crisp optional 150ms cross-fade transition."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.reduce_motion = False
        self._anim: QPropertyAnimation | None = None
        self._anim_widget: QWidget | None = None

    def set_current_smooth(self, widget: QWidget) -> None:
        if self.currentWidget() is widget:
            return
        if self._anim is not None:
            with contextlib.suppress(RuntimeError):
                self._anim.stop()
            self._anim = None
        if self._anim_widget is not None:
            self._anim_widget.setGraphicsEffect(cast(Any, None))
            self._anim_widget = None
        self.setCurrentWidget(widget)
        if self.reduce_motion:
            return
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(150)
        anim.setStartValue(0.25)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _cleanup() -> None:
            if self._anim_widget is widget:
                widget.setGraphicsEffect(cast(Any, None))
                self._anim_widget = None
                self._anim = None

        anim.finished.connect(_cleanup)
        self._anim_widget = widget
        self._anim = anim
        anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


class QtToastOverlay(QWidget):
    """Non-blocking bottom-right stacked toast notifications anchored inside window."""

    def __init__(self, parent: QWidget, palette: ThemePalette) -> None:
        super().__init__(parent)
        self._palette = palette
        self.enabled = True
        self.reduce_motion = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: transparent;")

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        self._cards: list[QFrame] = []
        self.hide()

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        w = 352
        total_h = 0
        spacing = self._layout.spacing()
        for idx, card in enumerate(self._cards):
            card.setFixedWidth(w)
            lay = card.layout()
            if lay is not None:
                lay.activate()
            card.adjustSize()
            ch = card.heightForWidth(w)
            if ch <= 0:
                ch = max(card.sizeHint().height(), card.minimumSizeHint().height())
            card.setMinimumHeight(ch)
            total_h += ch + (spacing if idx > 0 else 0)
        h = max(total_h + 6, 48)
        status_bar = parent.findChild(QWidget, "StatusBar")
        bottom_margin = (status_bar.height() + 12) if status_bar is not None else 48
        self.setGeometry(parent.width() - w - 20, parent.height() - h - bottom_margin, w, h)
        self.raise_()

    def show_toast(
        self,
        title: str,
        message: str,
        *,
        level: str = "info",
        duration_ms: int = 4200,
    ) -> None:
        if not self.enabled:
            return
        while len(self._cards) >= 3:
            self._remove_card(self._cards[0])

        pal = self._palette
        color_map = {
            "success": (pal.ok, "check"),
            "warning": (pal.medium, "alert"),
            "error": (pal.high, "alert"),
            "info": (pal.secondary, "info"),
        }
        accent, icon_name = color_map.get(level, (pal.accent, "info"))

        card = QFrame(self)
        card.setObjectName("ToastCard")
        card.setFixedWidth(352)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        card.setStyleSheet(
            f"QFrame#ToastCard {{ background-color: {pal.card}; border: 1px solid {accent}; "
            f"border-radius: 11px; }}"
            "QFrame#ToastCard QLabel { background: transparent; border: none; }"
        )
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 10, 10)
        row.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(20, 20)
        icon_lbl.setPixmap(make_icon(icon_name, accent, 18).pixmap(18, 18))
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(icon_lbl, alignment=Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)
        t_lbl = QLabel(title)
        t_lbl.setWordWrap(True)
        t_lbl.setStyleSheet(f"color: {accent}; font-weight: 700; border: none;")
        wrapped_msg = (
            message.replace("_", "_\u200b").replace("/", "/\u200b").replace("\\", "\\\u200b")
        )
        m_lbl = QLabel(wrapped_msg)
        m_lbl.setWordWrap(True)
        m_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        m_lbl.setStyleSheet(f"color: {pal.text}; border: none;")
        text_col.addWidget(t_lbl)
        text_col.addWidget(m_lbl)
        row.addLayout(text_col, 1)

        close_btn = QPushButton()
        close_btn.setObjectName("Ghost")
        close_btn.setAccessibleName("Dismiss notification")
        close_btn.setIcon(make_icon("close", pal.muted, 14))
        close_btn.setFixedSize(24, 24)
        close_btn.clicked.connect(lambda: self._remove_card(card))
        row.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignTop)

        self._cards.append(card)
        self._layout.addWidget(card)
        self.show()
        self.reposition()

        if not self.reduce_motion:
            eff = QGraphicsOpacityEffect(card)
            card.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", card)
            anim.setDuration(180)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.finished.connect(lambda: card.setGraphicsEffect(cast(Any, None)))
            anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

        if duration_ms > 0:
            QTimer.singleShot(duration_ms, card, lambda: self._remove_card(card))

    def _remove_card(self, card: QFrame) -> None:
        if card not in self._cards:
            return
        self._cards.remove(card)
        self._layout.removeWidget(card)
        card.hide()
        card.setParent(cast(Any, None))
        card.deleteLater()
        if not self._cards:
            self.hide()
        else:
            QTimer.singleShot(0, self, self.reposition)
