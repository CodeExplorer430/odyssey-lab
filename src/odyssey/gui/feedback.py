"""Visual feedback widgets: ArcSpinner and in-window non-blocking ToastManager."""

from __future__ import annotations

import contextlib
import tkinter as tk

from odyssey.gui.theme import ThemePalette, default_ui_font_family, scaled_size


class ArcSpinner(tk.Canvas):
    """Smooth rotating arc spinner respecting Reduce Motion."""

    def __init__(self, parent: tk.Misc, *, palette: ThemePalette, size: int = 18) -> None:
        super().__init__(parent, width=size, height=size, bg=palette.surface, highlightthickness=0)
        self._size = size
        self._palette = palette
        self._active = False
        self._angle = 0
        self._after_id: str | None = None
        pad = 3
        self._track = self.create_oval(
            pad, pad, size - pad, size - pad, outline=palette.border, width=2
        )
        self._arc = self.create_arc(
            pad,
            pad,
            size - pad,
            size - pad,
            start=0,
            extent=95,
            style=tk.ARC,
            outline=palette.ok,
            width=2.5,
        )
        self.bind("<Destroy>", self._on_destroy, add="+")

    def _on_destroy(self, _event: tk.Event[tk.Misc]) -> None:
        self._active = False
        if self._after_id is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._after_id)
            self._after_id = None

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.configure(bg=palette.surface)
        self.itemconfigure(self._track, outline=palette.border)
        self.itemconfigure(self._arc, outline=palette.accent if self._active else palette.ok)

    def set_active(self, active: bool, *, reduce_motion: bool = False) -> None:
        self._active = active
        if self._after_id is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._after_id)
            self._after_id = None

        if not active:
            self.itemconfigure(self._arc, outline=palette_color(self._palette, "ok"), extent=359)
            return

        self.itemconfigure(self._arc, outline=self._palette.accent, extent=110)
        if reduce_motion:
            return
        self._tick()

    def _tick(self) -> None:
        if not self._active:
            return
        self._angle = (self._angle - 18) % 360
        try:
            self.itemconfigure(self._arc, start=self._angle)
            self._after_id = self.after(32, self._tick)
        except tk.TclError:
            self._active = False
            self._after_id = None


def palette_color(palette: ThemePalette, level: str) -> str:
    """Resolve semantic accent color from ThemePalette."""
    mapping = {
        "success": palette.ok,
        "ok": palette.ok,
        "info": palette.secondary,
        "warning": palette.medium,
        "error": palette.high,
    }
    return mapping.get(level, palette.accent)


class ToastManager:
    """In-window bottom-right notification stack (never leaks outside app window)."""

    def __init__(self, root: tk.Tk, *, palette: ThemePalette, enabled: bool = True) -> None:
        self._root = root
        self._palette = palette
        self._font_scale = 1.0
        self.enabled = enabled
        self._container = tk.Frame(root, bg=palette.bg)
        self._active_toasts: list[tk.Frame] = []
        self._timers: dict[tk.Frame, str] = {}

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self._container.configure(bg=palette.bg)

    def show(
        self,
        title: str,
        message: str,
        *,
        level: str = "info",
        duration_ms: int = 4200,
    ) -> None:
        """Display a non-blocking toast inside the bottom-right corner of the window."""
        if not self.enabled:
            return

        # Keep at most 3 simultaneous toasts to avoid clutter
        while len(self._active_toasts) >= 3:
            self._dismiss(self._active_toasts[0])

        pal = self._palette
        accent = palette_color(pal, level)
        sans = default_ui_font_family()

        card = tk.Frame(
            self._container,
            bg=pal.card,
            highlightbackground=accent,
            highlightcolor=accent,
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        card.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))
        self._active_toasts.append(card)

        head = tk.Frame(card, bg=pal.card)
        head.pack(fill=tk.X)
        tk.Label(
            head,
            text=title,
            bg=pal.card,
            fg=accent,
            font=(sans, scaled_size(9, self._font_scale), "bold"),
        ).pack(side=tk.LEFT)
        close_btn = tk.Button(
            head,
            text="x",
            bg=pal.card,
            fg=pal.muted,
            activebackground=pal.selection_bg,
            activeforeground=pal.text,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=4,
            cursor="hand2",
            command=lambda: self._dismiss(card),
        )
        close_btn.pack(side=tk.RIGHT)

        tk.Label(
            card,
            text=message,
            bg=pal.card,
            fg=pal.text,
            justify=tk.LEFT,
            wraplength=310,
            font=(sans, scaled_size(9, self._font_scale)),
        ).pack(anchor=tk.W, pady=(2, 0))

        self._container.place(relx=1.0, rely=1.0, x=-18, y=-42, anchor="se")
        self._container.lift()

        def _cancel_timer() -> None:
            tid = self._timers.pop(card, None)
            if tid is not None:
                with contextlib.suppress(tk.TclError):
                    self._root.after_cancel(tid)

        def _schedule() -> None:
            if duration_ms <= 0 or card not in self._active_toasts:
                return
            _cancel_timer()
            with contextlib.suppress(tk.TclError):
                self._timers[card] = self._root.after(duration_ms, lambda: self._dismiss(card))

        def _pause(_e: tk.Event[tk.Misc]) -> None:
            _cancel_timer()

        def _on_leave(event: tk.Event[tk.Misc]) -> None:
            if card not in self._active_toasts:
                return
            try:
                under = self._root.winfo_containing(event.x_root, event.y_root)
            except tk.TclError:
                return
            cur: tk.Misc | None = under
            while cur is not None:
                if cur is card:
                    return
                cur = cur.master
            _schedule()

        card.bind("<Enter>", _pause)
        card.bind("<Leave>", _on_leave)
        _schedule()

    def _dismiss(self, card: tk.Frame) -> None:
        tid = self._timers.pop(card, None)
        if tid is not None:
            with contextlib.suppress(tk.TclError):
                self._root.after_cancel(tid)
        if card in self._active_toasts:
            self._active_toasts.remove(card)
        with contextlib.suppress(tk.TclError):
            card.destroy()
        if not self._active_toasts:
            with contextlib.suppress(tk.TclError):
                self._container.place_forget()

    def dismiss_all(self) -> None:
        for card in list(self._active_toasts):
            self._dismiss(card)
