"""Smooth, accessibility-aware Tkinter UX animations (honors Reduce Motion)."""

from __future__ import annotations

import contextlib
import math
import tkinter as tk
from collections.abc import Callable


def ease_out_cubic(progress: float) -> float:
    """Smooth cubic ease-out curve for [0.0, 1.0] progress."""
    clamped = max(0.0, min(1.0, progress))
    return 1.0 - (1.0 - clamped) ** 3


class MotionManager:
    """Coordinates lightweight 60fps-capped `root.after` transitions."""

    def __init__(self, root: tk.Misc | None = None, *, reduce_motion: bool = False) -> None:
        self._root = root
        self.reduce_motion = reduce_motion
        self._after_ids: set[str] = set()

    def cancel_all(self) -> None:
        """Cancel pending scheduled animation callbacks safely."""
        if self._root is None:
            self._after_ids.clear()
            return
        for aid in list(self._after_ids):
            with contextlib.suppress(tk.TclError):
                self._root.after_cancel(aid)
        self._after_ids.clear()

    def animate_counter(
        self,
        var: tk.StringVar,
        start: int,
        end: int,
        *,
        duration_ms: int = 280,
        suffix: str = "",
    ) -> None:
        """Roll a numeric KPI counter smoothly from `start` to `end`."""
        if self.reduce_motion or self._root is None or start == end or duration_ms <= 0:
            var.set(f"{end}{suffix}")
            return

        steps = max(4, duration_ms // 24)
        delay = max(16, duration_ms // steps)

        def _tick(step: int) -> None:
            t = ease_out_cubic(step / steps)
            val = round(start + (end - start) * t)
            var.set(f"{val}{suffix}")
            if step < steps and self._root is not None:
                aid = self._root.after(delay, _tick, step + 1)
                self._after_ids.add(aid)

        _tick(1)

    def animate_series(
        self,
        current: list[float],
        target: list[float],
        on_frame: Callable[[list[float]], None],
        *,
        duration_ms: int = 240,
    ) -> None:
        """Interpolate a numeric series (e.g. frequency bars) smoothly."""
        if (
            self.reduce_motion
            or self._root is None
            or len(current) != len(target)
            or duration_ms <= 0
        ):
            on_frame(list(target))
            return

        steps = max(4, duration_ms // 24)
        delay = max(16, duration_ms // steps)

        def _tick(step: int) -> None:
            t = ease_out_cubic(step / steps)
            frame = [a + (b - a) * t for a, b in zip(current, target, strict=True)]
            on_frame(frame)
            if step < steps and self._root is not None:
                aid = self._root.after(delay, _tick, step + 1)
                self._after_ids.add(aid)

        _tick(1)


class StatusPulse(tk.Canvas):
    """Animated status dot indicating idle vs. active scanning/watching."""

    def __init__(self, parent: tk.Misc, *, bg: str, idle_color: str, active_color: str) -> None:
        super().__init__(parent, width=18, height=18, bg=bg, highlightthickness=0)
        self._idle_color = idle_color
        self._active_color = active_color
        self._active = False
        self._phase = 0.0
        self._after_id: str | None = None
        self._ring = self.create_oval(2, 2, 16, 16, outline="", width=2)
        self._dot = self.create_oval(5, 5, 13, 13, fill=idle_color, outline="")

    def update_colors(self, *, bg: str, idle_color: str, active_color: str) -> None:
        """Apply new theme colors."""
        self.configure(bg=bg)
        self._idle_color = idle_color
        self._active_color = active_color
        self.itemconfigure(self._dot, fill=active_color if self._active else idle_color)

    def set_active(self, active: bool, *, reduce_motion: bool = False) -> None:
        """Start or stop pulsing animation."""
        self._active = active
        if self._after_id is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._after_id)
            self._after_id = None

        if not active:
            self.itemconfigure(self._dot, fill=self._idle_color)
            self.itemconfigure(self._ring, outline="")
            return

        self.itemconfigure(self._dot, fill=self._active_color)
        if reduce_motion:
            self.itemconfigure(self._ring, outline=self._active_color)
            return
        self._animate()

    def _animate(self) -> None:
        if not self._active:
            return
        self._phase = (self._phase + 0.35) % (2.0 * math.pi)
        pulse = (math.sin(self._phase) + 1.0) / 2.0
        pad = 1.5 + (1.0 - pulse) * 2.5
        self.coords(self._ring, pad, pad, 18 - pad, 18 - pad)
        self.itemconfigure(self._ring, outline=self._active_color if pulse > 0.25 else "")
        self._after_id = self.after(60, self._animate)
