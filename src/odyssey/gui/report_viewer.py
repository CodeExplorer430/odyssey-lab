"""Human-readable data viewer (Summary | Tree | Raw JSON) and filterable log viewer."""

from __future__ import annotations

import json
import tkinter as tk
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any

from odyssey.gui.controls import SegmentedControl, ThemedText
from odyssey.gui.friendly_labels import format_readable_summary
from odyssey.gui.theme import ThemePalette


class ReadableDataViewer(ttk.Frame):
    """Displays structured Odyssey data as Readable Summary, Tree, or Raw JSON."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        initial_mode: str = "summary",
        empty_message: str = "No data yet.",
        on_copy: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._font_scale = 1.0
        self._data: dict[str, Any] | None = None
        self._title = "Summary"
        self._empty_message = empty_message
        self._on_copy = on_copy
        self._filter_var = tk.StringVar()
        self._filter_var.trace_add("write", lambda *_a: self._rebuild_tree())

        # Header toolbar
        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, pady=(0, 6))
        self._mode_seg = SegmentedControl(
            bar,
            options=[
                ("summary", "Readable Summary"),
                ("tree", "Structured Tree"),
                ("json", "Raw JSON"),
            ],
            initial=initial_mode if initial_mode in {"summary", "tree", "json"} else "summary",
            palette=palette,
            on_change=self._switch_mode,
        )
        self._mode_seg.pack(side=tk.LEFT)

        self._copy_btn = ttk.Button(bar, text="Copy Output", command=self._copy_current)
        self._copy_btn.pack(side=tk.RIGHT)

        self._search_frame = ttk.Frame(bar)
        ttk.Label(self._search_frame, text="Filter:").pack(side=tk.LEFT, padx=(10, 4))
        ttk.Entry(self._search_frame, textvariable=self._filter_var, width=18).pack(side=tk.LEFT)

        # Stack container
        self._stack = ttk.Frame(self)
        self._stack.pack(fill=tk.BOTH, expand=True)

        self._summary_view = ThemedText(
            self._stack, palette=palette, height=8, monospace=True, read_only=True
        )
        self._json_view = ThemedText(
            self._stack, palette=palette, height=8, monospace=True, read_only=True
        )

        self._tree_frame = ttk.Frame(self._stack)
        self._tree = ttk.Treeview(
            self._tree_frame, columns=("value", "kind"), show="tree headings", selectmode="browse"
        )
        self._tree.heading("#0", text="Field")
        self._tree.heading("value", text="Value")
        self._tree.heading("kind", text="Type")
        self._tree.column("#0", width=230, anchor=tk.W)
        self._tree.column("value", width=460, anchor=tk.W)
        self._tree.column("kind", width=90, anchor=tk.W)
        t_scroll = ttk.Scrollbar(self._tree_frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=t_scroll.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        t_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._summary_view.set_content(empty_message)
        self._json_view.set_content(empty_message)
        self._switch_mode(self._mode_seg.value)

    @property
    def mode(self) -> str:
        return self._mode_seg.value

    def set_mode(self, mode: str) -> None:
        self._mode_seg.set_value(mode, notify=False)
        self._switch_mode(mode)

    def set_data(self, data: Mapping[str, Any] | None, *, title: str = "Summary") -> None:
        self._title = title
        self._data = dict(data) if data is not None else None
        if self._data is None:
            self._summary_view.set_content(self._empty_message)
            self._json_view.set_content(self._empty_message)
            for item in self._tree.get_children():
                self._tree.delete(item)
            return

        self._summary_view.set_content(format_readable_summary(self._data, title=title))
        self._json_view.set_content(json.dumps(self._data, indent=2))
        self._rebuild_tree()

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._font_scale = font_scale
        self._mode_seg.apply_palette(palette, font_scale)
        self._summary_view.apply_palette(palette, font_scale)
        self._json_view.apply_palette(palette, font_scale)

    def _switch_mode(self, mode: str) -> None:
        for child in (self._summary_view, self._tree_frame, self._json_view):
            child.pack_forget()
        self._search_frame.pack_forget()

        if mode == "summary":
            self._summary_view.pack(fill=tk.BOTH, expand=True)
        elif mode == "tree":
            self._search_frame.pack(side=tk.LEFT)
            self._tree_frame.pack(fill=tk.BOTH, expand=True)
        else:
            self._json_view.pack(fill=tk.BOTH, expand=True)

    def _rebuild_tree(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        if self._data is None:
            return
        needle = self._filter_var.get().strip().lower()
        self._insert_nodes("", self._data, needle)

    def _insert_nodes(self, parent: str, obj: Any, needle: str) -> bool:
        matched_any = False
        if isinstance(obj, Mapping):
            for key, val in obj.items():
                label = str(key).replace("_", " ").title()
                if isinstance(val, (Mapping, list)):
                    node_id = self._tree.insert(
                        parent, tk.END, text=label, values=("", type(val).__name__), open=True
                    )
                    child_match = self._insert_nodes(node_id, val, needle)
                    key_match = not needle or needle in label.lower()
                    if not (child_match or key_match):
                        self._tree.delete(node_id)
                    else:
                        matched_any = True
                else:
                    val_str = str(val)
                    if not needle or needle in label.lower() or needle in val_str.lower():
                        self._tree.insert(
                            parent, tk.END, text=label, values=(val_str, type(val).__name__)
                        )
                        matched_any = True
        elif isinstance(obj, list):
            for idx, val in enumerate(obj):
                label = f"[{idx}]"
                if isinstance(val, (Mapping, list)):
                    node_id = self._tree.insert(
                        parent, tk.END, text=label, values=("", type(val).__name__), open=True
                    )
                    if not self._insert_nodes(node_id, val, needle) and needle:
                        self._tree.delete(node_id)
                    else:
                        matched_any = True
                else:
                    val_str = str(val)
                    if not needle or needle in val_str.lower():
                        self._tree.insert(
                            parent, tk.END, text=label, values=(val_str, type(val).__name__)
                        )
                        matched_any = True
        return matched_any

    def _copy_current(self) -> None:
        if self._data is None:
            return
        content = (
            json.dumps(self._data, indent=2)
            if self._mode_seg.value == "json"
            else format_readable_summary(self._data, title=self._title)
        )
        self.clipboard_clear()
        self.clipboard_append(content)
        if self._on_copy is not None:
            self._on_copy("Copied output to clipboard.")


class ReadableLogViewer(ttk.Frame):
    """Color-coded, filterable, searchable activity and watch log viewer."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        on_export: Callable[[str], None] | None = None,
        on_notify: Callable[[str, str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._on_export = on_export
        self._on_notify = on_notify
        self._entries: list[tuple[str, str, str]] = []  # (timestamp, level, message)
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_a: self._render())

        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, pady=(0, 6))

        self._filter_seg = SegmentedControl(
            bar,
            options=[
                ("ALL", "All"),
                ("ALERTS", "Alerts"),
                ("CRYPTO", "Crypto"),
                ("ERRORS", "Errors"),
            ],
            initial="ALL",
            palette=palette,
            on_change=lambda _v: self._render(),
        )
        self._filter_seg.pack(side=tk.LEFT)

        ttk.Label(bar, text="Search:").pack(side=tk.LEFT, padx=(10, 4))
        ttk.Entry(bar, textvariable=self._search_var, width=20).pack(side=tk.LEFT)

        ttk.Button(bar, text="Export Log", command=self._export_log).pack(
            side=tk.RIGHT, padx=(4, 0)
        )
        ttk.Button(bar, text="Clear", command=self.clear).pack(side=tk.RIGHT)

        self._view = ThemedText(self, palette=palette, height=8, monospace=True, read_only=True)
        self._view.pack(fill=tk.BOTH, expand=True)
        self.apply_palette(palette, 1.0)

    def apply_palette(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        self._filter_seg.apply_palette(palette, font_scale)
        self._view.apply_palette(palette, font_scale)
        txt = self._view.text
        txt.tag_configure("TIME", foreground=palette.muted)
        txt.tag_configure("INFO", foreground=palette.text)
        txt.tag_configure("SUCCESS", foreground=palette.ok)
        txt.tag_configure("CRYPTO", foreground=palette.accent)
        txt.tag_configure("DETECTION", foreground=palette.high)
        txt.tag_configure("ALERT", foreground=palette.high)
        txt.tag_configure("WARNING", foreground=palette.medium)
        txt.tag_configure("ERROR", foreground=palette.high)
        txt.tag_configure("WATCH", foreground=palette.secondary)
        txt.tag_configure("REMOVAL", foreground=palette.secondary)

    def append(self, level: str, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        lvl = level.upper()
        self._entries.append((stamp, lvl, message))
        if len(self._entries) > 300:
            self._entries = self._entries[-300:]
            self._render()
            return
        if not self._matches(lvl, message):
            return
        txt = self._view.text
        txt.configure(state=tk.NORMAL)
        txt.insert(tk.END, f"[{stamp}] ", "TIME")
        txt.insert(tk.END, f"[{lvl:<9}] ", lvl)
        txt.insert(tk.END, f"{message}\n", "INFO")
        txt.see(tk.END)
        txt.configure(state=tk.DISABLED)

    def clear(self) -> None:
        self._entries.clear()
        self._view.set_content("")

    def _matches(self, level: str, message: str) -> bool:
        bucket = self._filter_seg.value
        if bucket == "ALERTS" and level not in {"ALERT", "DETECTION", "WARNING"}:
            return False
        if bucket == "CRYPTO" and level != "CRYPTO":
            return False
        if bucket == "ERRORS" and level not in {"ERROR", "WARNING"}:
            return False
        needle = self._search_var.get().strip().lower()
        return not needle or needle in message.lower() or needle in level.lower()

    def _render(self) -> None:
        txt = self._view.text
        txt.configure(state=tk.NORMAL)
        txt.delete("1.0", tk.END)
        for stamp, level, msg in self._entries:
            if not self._matches(level, msg):
                continue
            txt.insert(tk.END, f"[{stamp}] ", "TIME")
            txt.insert(tk.END, f"[{level:<9}] ", level)
            txt.insert(tk.END, f"{msg}\n", "INFO")
        txt.see(tk.END)
        txt.configure(state=tk.DISABLED)

    def _export_log(self) -> None:
        if not self._entries:
            return
        out = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text Log", "*.txt")],
            initialfile="odyssey_activity_export.txt",
        )
        if not out:
            return
        lines = [f"[{s}] [{lvl}] {msg}" for s, lvl, msg in self._entries]
        try:
            Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as exc:
            if self._on_notify is not None:
                self._on_notify("Export Failed", str(exc), "error")
            elif self._on_export is not None:
                self._on_export(f"Export failed: {exc}")
            return
        msg = f"Exported log to {Path(out).name}"
        if self._on_notify is not None:
            self._on_notify("Log Exported", msg, "success")
        elif self._on_export is not None:
            self._on_export(msg)
