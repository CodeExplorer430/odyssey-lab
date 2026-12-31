"""Reusable themed widgets: MetricCard, Tooltip, and FrequencyChartCanvas."""

from __future__ import annotations

import contextlib
import tkinter as tk

from odyssey.crypto.detector import ENGLISH_LETTER_FREQUENCIES
from odyssey.gui.animations import MotionManager
from odyssey.gui.controls import PopupRegistry
from odyssey.gui.theme import ThemePalette, default_ui_font_family, scaled_size

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class Tooltip:
    """Accessible hover and keyboard-focus tooltip registered with PopupRegistry."""

    def __init__(
        self,
        widget: tk.Widget,
        text: str,
        palette: ThemePalette,
        registry: PopupRegistry | None = None,
    ) -> None:
        self._widget = widget
        self._text = text
        self._palette = palette
        self._popup: tk.Toplevel | None = None
        self._after_id: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<FocusIn>", self._schedule, add="+")
        widget.bind("<FocusOut>", self._hide, add="+")
        if registry is not None:
            registry.register(self._hide)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette

    def _schedule(self, _event: tk.Event[tk.Misc]) -> None:
        self._hide()
        self._after_id = self._widget.after(420, self._show)

    def _show(self) -> None:
        if self._popup is not None:
            return
        try:
            if self._widget.focus_displayof() is None:
                return
            x = self._widget.winfo_rootx() + 14
            y = self._widget.winfo_rooty() + self._widget.winfo_height() + 6
        except tk.TclError:
            return
        popup = tk.Toplevel(self._widget)
        popup.wm_overrideredirect(True)
        popup.wm_geometry(f"+{x}+{y}")
        tk.Label(
            popup,
            text=self._text,
            bg=self._palette.card,
            fg=self._palette.text,
            relief="solid",
            borderwidth=1,
            padx=8,
            pady=4,
            font=(default_ui_font_family(), 9),
        ).pack()
        self._popup = popup

    def _hide(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        if self._after_id is not None:
            with contextlib.suppress(tk.TclError):
                self._widget.after_cancel(self._after_id)
            self._after_id = None
        if self._popup is not None:
            with contextlib.suppress(tk.TclError):
                self._popup.destroy()
            self._popup = None


class MetricCard(tk.Frame):
    """Restrained KPI stat card (full 1px border, clean semantic value, no gimmicky stripe)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        label: str,
        palette: ThemePalette,
        motion: MotionManager,
        accent_role: str = "text",
    ) -> None:
        super().__init__(parent, bg=palette.card, highlightthickness=1)
        self._motion = motion
        self._accent_role = accent_role
        self._current_int = 0
        self._value_var = tk.StringVar(value="0")

        body = tk.Frame(self, bg=palette.card, padx=12, pady=10)
        body.pack(fill=tk.BOTH, expand=True)
        self._body = body

        self._label_widget = tk.Label(body, text=label, anchor=tk.W)
        self._label_widget.pack(fill=tk.X)

        self._value_widget = tk.Label(body, textvariable=self._value_var, anchor=tk.W)
        self._value_widget.pack(fill=tk.X, pady=(3, 0))

        self.apply_palette(palette, font_scale=1.0)

    def _pick_value_color(self, palette: ThemePalette) -> str:
        mapping = {
            "accent": palette.accent,
            "secondary": palette.secondary,
            "high": palette.high,
            "ok": palette.ok,
            "text": palette.text,
        }
        return mapping.get(self._accent_role, palette.text)

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        sans = default_ui_font_family()
        self.configure(
            bg=palette.card,
            highlightbackground=palette.border,
            highlightcolor=palette.accent,
        )
        self._body.configure(bg=palette.card)
        self._label_widget.configure(
            bg=palette.card,
            fg=palette.muted,
            font=(sans, scaled_size(9, font_scale)),
        )
        self._value_widget.configure(
            bg=palette.card,
            fg=self._pick_value_color(palette),
            font=(sans, scaled_size(17, font_scale), "bold"),
        )

    def set_value(self, target: int) -> None:
        self._motion.animate_counter(self._value_var, self._current_int, target)
        self._current_int = target


class FrequencyChartCanvas(tk.Canvas):
    """Animated 26-letter frequency histogram comparing text vs. English baseline."""

    def __init__(self, parent: tk.Misc, *, palette: ThemePalette, motion: MotionManager) -> None:
        super().__init__(parent, height=185, bg=palette.surface, highlightthickness=1)
        self._palette = palette
        self._motion = motion
        self._font_scale = 1.0
        self._values: list[float] = [0.0] * 26
        self._english: list[float] = [ENGLISH_LETTER_FREQUENCIES[ch] for ch in _ALPHABET]
        self._frame_cb = self._apply_frame
        self.apply_palette(palette, font_scale=1.0)
        self.bind("<Configure>", lambda _e: self._draw(self._values))

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self.configure(bg=palette.surface, highlightbackground=palette.border)
        self._draw(self._values)

    def _apply_frame(self, frame: list[float]) -> None:
        self._values = frame
        self._draw(frame)

    def update_frequencies(self, freq_map: dict[str, float]) -> None:
        target = [freq_map.get(ch, 0.0) for ch in _ALPHABET]
        self._motion.animate_series(list(self._values), target, self._frame_cb, duration_ms=220)

    def _draw(self, values: list[float]) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 520)
        h = max(self.winfo_height(), 170)
        pad_left, pad_right, pad_top, pad_bottom = 34, 14, 24, 24
        chart_w = max(100, w - pad_left - pad_right)
        chart_h = max(60, h - pad_top - pad_bottom)
        max_val = max(0.16, max(values, default=0.0) * 1.15)
        sans = default_ui_font_family()
        lbl_sz = scaled_size(8, self._font_scale)

        self.create_rectangle(pad_left, 7, pad_left + 10, 15, fill=self._palette.accent, outline="")
        lbl1_id = self.create_text(
            pad_left + 14,
            11,
            anchor=tk.W,
            text="Text Frequency",
            fill=self._palette.muted,
            font=(sans, lbl_sz),
        )
        lbl1_bbox = self.bbox(lbl1_id)
        dot_x = (lbl1_bbox[2] + 16) if lbl1_bbox else (pad_left + 115)
        self.create_oval(dot_x, 7, dot_x + 8, 15, fill=self._palette.secondary, outline="")
        self.create_text(
            dot_x + 13,
            11,
            anchor=tk.W,
            text="English Baseline",
            fill=self._palette.muted,
            font=(sans, lbl_sz),
        )

        for pct in (0.0, 0.05, 0.10, 0.15):
            if pct > max_val:
                continue
            y = pad_top + chart_h - (pct / max_val) * chart_h
            self.create_line(pad_left, y, w - pad_right, y, fill=self._palette.border, dash=(2, 3))
            self.create_text(
                pad_left - 4,
                y,
                anchor=tk.E,
                text=f"{int(pct * 100)}%",
                fill=self._palette.muted,
                font=(sans, lbl_sz),
            )

        slot_w = chart_w / 26.0
        bar_w = max(4.0, slot_w * 0.62)
        baseline_y = pad_top + chart_h

        for idx, letter in enumerate(_ALPHABET):
            cx = pad_left + (idx + 0.5) * slot_w
            val_h = (values[idx] / max_val) * chart_h
            self.create_rectangle(
                cx - bar_w / 2,
                baseline_y - val_h,
                cx + bar_w / 2,
                baseline_y,
                fill=self._palette.accent,
                outline="",
            )
            eng_y = baseline_y - (self._english[idx] / max_val) * chart_h
            self.create_oval(
                cx - 3, eng_y - 3, cx + 3, eng_y + 3, fill=self._palette.secondary, outline=""
            )
            self.create_text(
                cx,
                baseline_y + 11,
                text=letter,
                fill=self._palette.text,
                font=(sans, lbl_sz, "bold"),
            )
