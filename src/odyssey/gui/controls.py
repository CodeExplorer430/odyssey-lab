"""Focus-safe controls (`SafeDropdown`, `SegmentedControl`, `ThemedText`) and popup guard."""

from __future__ import annotations

import contextlib
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Literal

from odyssey.gui.theme import (
    ThemePalette,
    default_mono_font_family,
    default_ui_font_family,
    scaled_size,
)


class PopupRegistry:
    """Tracks open menus/tooltips and dismisses them on focus loss, move, or unmap."""

    def __init__(self, root: tk.Misc | None = None) -> None:
        self._root = root
        self._dismiss_callbacks: list[Callable[[], None]] = []
        if root is not None:
            for seq in ("<FocusOut>", "<Unmap>", "<Configure>", "<Escape>", "<Destroy>"):
                root.bind(seq, self._on_root_event, add="+")

    def register(self, dismiss_fn: Callable[[], None]) -> None:
        if dismiss_fn not in self._dismiss_callbacks:
            self._dismiss_callbacks.append(dismiss_fn)

    def dismiss_all(self) -> None:
        """Close every registered popup/menu/tooltip and unpost any ttk Combobox."""
        for cb in list(self._dismiss_callbacks):
            with contextlib.suppress(tk.TclError, RuntimeError):
                cb()
        if self._root is not None:
            with contextlib.suppress(tk.TclError):
                self._root.tk.call("ttk::combobox::Unpost")

    def _on_root_event(self, event: tk.Event[tk.Misc]) -> None:
        # Only dismiss when the root window itself triggers the lifecycle event
        if event.widget is self._root or event.keysym == "Escape":
            self.dismiss_all()


class SegmentedControl(tk.Frame):
    """Inline mutually-exclusive pill selector (zero floating popups)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        options: list[tuple[str, str]],
        initial: str,
        palette: ThemePalette,
        on_change: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=palette.border, padx=1, pady=1)
        self._palette = palette
        self._font_scale = 1.0
        self._on_change = on_change
        self._value = initial
        self._buttons: dict[str, tk.Button] = {}

        inner = tk.Frame(self, bg=palette.surface)
        inner.pack(fill=tk.BOTH, expand=True)
        self._inner = inner

        for key, label in options:
            btn = tk.Button(
                inner,
                text=label,
                relief="flat",
                bd=0,
                padx=12,
                pady=5,
                cursor="hand2",
                command=self._make_click(key),
            )
            btn.pack(side=tk.LEFT, fill=tk.Y)
            self._buttons[key] = btn

        self.apply_palette(palette, 1.0)

    def _make_click(self, key: str) -> Callable[[], None]:
        def _click() -> None:
            self.set_value(key, notify=True)

        return _click

    @property
    def value(self) -> str:
        return self._value

    def set_value(self, key: str, *, notify: bool = False) -> None:
        if key not in self._buttons:
            return
        changed = key != self._value
        self._value = key
        self._refresh_styles()
        if notify and changed and self._on_change is not None:
            self._on_change(key)

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self.configure(bg=palette.border)
        self._inner.configure(bg=palette.surface)
        self._refresh_styles()

    def _refresh_styles(self) -> None:
        sans = default_ui_font_family()
        sz = scaled_size(9, self._font_scale)
        pal = self._palette
        for key, btn in self._buttons.items():
            active = key == self._value
            btn.configure(
                bg=pal.accent if active else pal.surface,
                fg=pal.accent_fg if active else pal.muted,
                activebackground=pal.accent if active else pal.card,
                activeforeground=pal.accent_fg if active else pal.text,
                highlightbackground=pal.surface,
                highlightcolor=pal.accent,
                highlightthickness=1,
                font=(sans, sz, "bold" if active else "normal"),
            )


class SafeDropdown(ttk.Menubutton):
    """Focus-guarded themed dropdown using native Menubutton + tk.Menu (no Wayland ghosts)."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        options: list[tuple[str, str]],
        initial: str,
        palette: ThemePalette,
        registry: PopupRegistry | None = None,
        on_change: Callable[[str], None] | None = None,
        width: int = 20,
    ) -> None:
        self._label_var = tk.StringVar()
        super().__init__(parent, textvariable=self._label_var, direction="below", width=width)
        self._palette = palette
        self._font_scale = 1.0
        self._on_change = on_change
        self._choices = options
        self._labels = dict(options)
        self._value = initial if initial in self._labels else (options[0][0] if options else "")
        self._label_var.set(self._labels.get(self._value, ""))

        self._menu = tk.Menu(self, tearoff=False)
        self.configure(menu=self._menu)
        self._rebuild_menu()
        self.apply_palette(palette, 1.0)

        if registry is not None:
            registry.register(self.dismiss)

    @property
    def value(self) -> str:
        return self._value

    def set_options(self, options: list[tuple[str, str]], selected: str | None = None) -> None:
        self._choices = options
        self._labels = dict(options)
        if selected is not None and selected in self._labels:
            self._value = selected
        elif self._value not in self._labels and options:
            self._value = options[0][0]
        self._label_var.set(self._labels.get(self._value, ""))
        self._rebuild_menu()

    def set_value(self, key: str, *, notify: bool = False) -> None:
        if key not in self._labels:
            return
        changed = key != self._value
        self._value = key
        self._label_var.set(self._labels[key])
        if notify and changed and self._on_change is not None:
            self._on_change(key)

    def dismiss(self) -> None:
        with contextlib.suppress(tk.TclError):
            self._menu.unpost()

    def _make_select(self, key: str) -> Callable[[], None]:
        def _select() -> None:
            self.set_value(key, notify=True)

        return _select

    def _rebuild_menu(self) -> None:
        self._menu.delete(0, tk.END)
        for key, label in self._choices:
            self._menu.add_command(label=label, command=self._make_select(key))

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self._menu.configure(
            bg=palette.surface,
            fg=palette.text,
            activebackground=palette.selection_bg,
            activeforeground=palette.accent,
            borderwidth=1,
            font=(default_ui_font_family(), scaled_size(9, font_scale)),
        )


class ThemedText(ttk.Frame):
    """Drop-in replacement for ScrolledText using styled ttk.Scrollbar."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        height: int = 10,
        wrap: str = tk.WORD,
        monospace: bool = True,
        read_only: bool = False,
    ) -> None:
        super().__init__(parent)
        self._monospace = monospace
        self._read_only = read_only

        wrap_mode: Literal["none", "char", "word"] = (
            "none" if wrap == tk.NONE else ("word" if wrap == tk.WORD else "char")
        )
        self.text = tk.Text(
            self,
            height=height,
            wrap=wrap_mode,
            relief="flat",
            highlightthickness=1,
            padx=8,
            pady=6,
        )
        self._vscroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.text.yview)
        self.text.configure(yscrollcommand=self._vscroll.set)

        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._vscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.apply_palette(palette, 1.0)
        if read_only:
            self.text.configure(state=tk.DISABLED)

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        family = default_mono_font_family() if self._monospace else default_ui_font_family()
        size = scaled_size(9 if self._monospace else 10, font_scale)
        self.text.configure(
            bg=palette.input_bg,
            fg=palette.text,
            insertbackground=palette.accent,
            selectbackground=palette.selection_bg,
            selectforeground=palette.selection_fg,
            highlightbackground=palette.border,
            highlightcolor=palette.accent,
            font=(family, size),
        )

    def set_content(self, content: str) -> None:
        was_disabled = self._read_only or str(self.text.cget("state")) == tk.DISABLED
        if was_disabled:
            self.text.configure(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)
        if was_disabled:
            self.text.configure(state=tk.DISABLED)

    def get_content(self) -> str:
        return self.text.get("1.0", tk.END).strip()

    def clear(self) -> None:
        self.set_content("")
