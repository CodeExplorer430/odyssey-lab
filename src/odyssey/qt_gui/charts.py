"""Interactive anti-aliased QPainter A-Z letter frequency bar chart with hover tooltips."""

from __future__ import annotations

import contextlib

from PySide6.QtCore import QAbstractAnimation, QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QToolTip, QWidget

from odyssey.crypto.detector import ENGLISH_LETTER_FREQUENCIES
from odyssey.gui.palettes import ThemePalette

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class FrequencyChartWidget(QWidget):
    """Animated rounded-bar letter frequency histogram with hover inspection."""

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.reduce_motion = False
        self._values: list[float] = [0.0] * 26
        self._start_values: list[float] = [0.0] * 26
        self._target_values: list[float] = [0.0] * 26
        self._english: list[float] = [ENGLISH_LETTER_FREQUENCIES[ch] for ch in _ALPHABET]
        self._hover_idx: int = -1
        self._anim: QVariantAnimation | None = None
        self.setMinimumHeight(200)
        self.setMouseTracking(True)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def _clear_anim(self, anim: QVariantAnimation) -> None:
        if self._anim is anim:
            self._anim = None

    def set_frequencies(self, freq_map: dict[str, float]) -> None:
        target = [freq_map.get(ch, 0.0) for ch in _ALPHABET]
        if self._anim is not None:
            with contextlib.suppress(RuntimeError):
                self._anim.stop()
            self._anim = None
        if self.reduce_motion:
            self._values = list(target)
            self._target_values = list(target)
            self.update()
            return

        self._start_values = list(self._values)
        self._target_values = list(target)

        anim = QVariantAnimation(self)
        anim.setDuration(240)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(self._on_anim_frame)
        anim.finished.connect(lambda a=anim: self._clear_anim(a))
        self._anim = anim
        anim.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _on_anim_frame(self, t_val: object) -> None:
        t = float(t_val) if isinstance(t_val, (int, float)) else 1.0
        self._values = [
            a + (b - a) * t for a, b in zip(self._start_values, self._target_values, strict=True)
        ]
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pad_left, pad_right = 38.0, 16.0
        chart_w = max(100.0, self.width() - pad_left - pad_right)
        x = event.position().x()
        if pad_left <= x <= pad_left + chart_w:
            idx = min(25, max(0, int((x - pad_left) / (chart_w / 26.0))))
            if idx != self._hover_idx:
                self._hover_idx = idx
                self.update()
            letter = _ALPHABET[idx]
            txt_pct = self._target_values[idx] * 100.0
            eng_pct = self._english[idx] * 100.0
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"Letter {letter}  •  Text: {txt_pct:.1f}%  |  English: {eng_pct:.1f}%",
                self,
            )
        elif self._hover_idx != -1:
            self._hover_idx = -1
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, _event: object) -> None:
        if self._hover_idx != -1:
            self._hover_idx = -1
            self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self._palette

        # Rounded container background
        outer = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        p.setPen(QPen(QColor(pal.border), 1.0))
        p.setBrush(QColor(pal.surface))
        p.drawRoundedRect(outer, 10.0, 10.0)

        pad_l, pad_r, pad_t, pad_b = 38.0, 16.0, 28.0, 26.0
        chart_w = max(100.0, self.width() - pad_l - pad_r)
        chart_h = max(60.0, self.height() - pad_t - pad_b)
        max_val = max(0.16, max(self._values, default=0.0) * 1.15)
        base_y = pad_t + chart_h

        pt = max(8, min(11, self.font().pointSize() - 1 if self.font().pointSize() > 8 else 8))
        small_font = QFont(self.font().family(), pt)
        bold_font = QFont(self.font().family(), pt, QFont.Weight.Bold)
        p.setFont(small_font)
        fm = QFontMetricsF(small_font)

        # Legend
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal.accent))
        p.drawRoundedRect(QRectF(pad_l, 9, 10, 8), 2.5, 2.5)
        p.setPen(QColor(pal.muted))
        lbl1 = "Text Frequency"
        p.drawText(QPointF(pad_l + 15, 17), lbl1)

        dot_x = pad_l + 28.0 + fm.horizontalAdvance(lbl1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(pal.secondary))
        p.drawEllipse(QPointF(dot_x, 13), 3.5, 3.5)
        p.setPen(QColor(pal.muted))
        p.drawText(QPointF(dot_x + 9.0, 17), "English Baseline (hover bars for exact %)")

        # Dashed horizontal gridlines
        grid_pen = QPen(QColor(pal.border), 1.0, Qt.PenStyle.DashLine)
        for pct in (0.0, 0.05, 0.10, 0.15):
            if pct > max_val:
                continue
            y = base_y - (pct / max_val) * chart_h
            p.setPen(grid_pen)
            p.drawLine(QPointF(pad_l, y), QPointF(pad_l + chart_w, y))
            p.setPen(QColor(pal.muted))
            p.drawText(
                QRectF(4, y - 7, pad_l - 8, 14),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{int(pct * 100)}%",
            )

        slot_w = chart_w / 26.0
        bar_w = max(5.0, slot_w * 0.60)
        accent_color = QColor(pal.accent)
        hover_color = QColor(pal.secondary)

        for idx, letter in enumerate(_ALPHABET):
            cx = pad_l + (idx + 0.5) * slot_w
            val_h = max(1.5, (self._values[idx] / max_val) * chart_h)
            is_hover = idx == self._hover_idx

            bar_rect = QRectF(cx - bar_w / 2.0, base_y - val_h, bar_w, val_h)
            path = QPainterPath()
            path.addRoundedRect(bar_rect, 3.5, 3.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hover_color if is_hover else accent_color)
            p.drawPath(path)

            eng_y = base_y - (self._english[idx] / max_val) * chart_h
            p.setBrush(QColor(pal.secondary))
            p.drawEllipse(QPointF(cx, eng_y), 3.2, 3.2)

            p.setFont(bold_font)
            p.setPen(QColor(pal.accent if is_hover else pal.text))
            p.drawText(
                QRectF(cx - slot_w / 2.0, base_y + 4, slot_w, 16),
                Qt.AlignmentFlag.AlignCenter,
                letter,
            )

        p.end()
