"""Smooth, accessibility-aware Tkinter UX animations (honors Reduce Motion)."""

from __future__ import annotations

import contextlib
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
