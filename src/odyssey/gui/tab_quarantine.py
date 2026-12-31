"""Quarantine Vault view with SHA-256 verified restore, purge, and toasts."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.gui.theme import ThemePalette


class QuarantineTab(ttk.Frame):
    """Interactive quarantine vault browser with integrity-checked restore and purge."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        quarantine: QuarantineManager,
        on_notify: Callable[[str, str, str], None],
    ) -> None:
        super().__init__(parent, padding=12)
        self._quarantine = quarantine
        self._on_notify = on_notify
        self._count_var = tk.StringVar(value="0 items in vault")

        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            bar,
            text="Restore Selected (Verify SHA-256)",
            style="Accent.TButton",
            command=self._restore,
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bar, text="Purge Selected", command=self._purge_selected).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(bar, text="Purge All", command=self._purge_all).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Label(bar, textvariable=self._count_var, style="Section.TLabel").pack(side=tk.RIGHT)

        self._empty_label = ttk.Label(
            self,
            text=(
                "Quarantine vault is empty. Run 'Recover & Clean' from Scanner & Monitor "
                "to safely move encrypted or marker-tagged files here."
            ),
            style="BgMuted.TLabel",
        )
        self._empty_label.pack(anchor=tk.W, pady=(0, 6))

        table_box = ttk.Frame(self)
        table_box.pack(fill=tk.BOTH, expand=True)
        self._table_box = table_box
        cols = ("id", "size", "sha256", "reason", "original")
        self._tree = ttk.Treeview(table_box, columns=cols, show="headings", selectmode="extended")
        for col, title, width in (
            ("id", "Quarantine ID", 170),
            ("size", "Bytes", 75),
            ("sha256", "SHA-256", 135),
            ("reason", "Reason", 210),
            ("original", "Original File", 320),
        ):
            self._tree.heading(col, text=title)
            self._tree.column(col, width=width, anchor=tk.W)
        scroll = ttk.Scrollbar(table_box, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.apply_theme(palette, 1.0)
        self.refresh()

    def set_quarantine(self, quarantine: QuarantineManager) -> None:
        self._quarantine = quarantine
        self.refresh()

    def apply_theme(self, _palette: ThemePalette, _font_scale: float) -> None:
        return

    def refresh(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        records = self._quarantine.list_records()
        self._count_var.set(f"{len(records)} item(s) in vault")
        if records:
            self._empty_label.pack_forget()
        elif not self._empty_label.winfo_ismapped():
            self._empty_label.pack(before=self._table_box, anchor=tk.W, pady=(0, 6))

        for rec in records:
            self._tree.insert(
                "",
                tk.END,
                iid=rec.quarantine_id,
                values=(
                    rec.quarantine_id,
                    rec.file_size,
                    rec.sha256[:16],
                    rec.reason,
                    Path(rec.original_path).name,
                ),
            )

    def _restore(self) -> None:
        selected = self._tree.selection()
        if not selected:
            self._on_notify("No Selection", "Select one or more quarantined items first.", "info")
            return
        restored = 0
        for qid in selected:
            try:
                self._quarantine.restore_item(qid, verify_hash=True)
                restored += 1
            except Exception as exc:
                self._on_notify("Restore Failed", f"{qid}: {exc}", "error")
        self.refresh()
        if restored:
            self._on_notify(
                "Files Restored",
                f"Restored {restored} file(s) after SHA-256 verification.",
                "success",
            )

    def _purge_selected(self) -> None:
        selected = self._tree.selection()
        if not selected:
            return
        if not messagebox.askyesno(
            "Confirm Permanent Purge", f"Permanently delete {len(selected)} quarantined item(s)?"
        ):
            return
        purged = 0
        for qid in selected:
            try:
                self._quarantine.purge_item(qid)
                purged += 1
            except (KeyError, OSError, ValueError) as exc:
                self._on_notify("Purge Failed", f"{qid}: {exc}", "error")
        self.refresh()
        if purged:
            self._on_notify("Purged", f"Deleted {purged} quarantined item(s).", "info")

    def _purge_all(self) -> None:
        records = self._quarantine.list_records()
        if not records:
            return
        if not messagebox.askyesno(
            "Confirm Purge All", f"Permanently delete all {len(records)} quarantined item(s)?"
        ):
            return
        try:
            count = self._quarantine.purge_all()
        except (KeyError, OSError, ValueError) as exc:
            self._on_notify("Purge Failed", str(exc), "error")
            return
        self.refresh()
        self._on_notify("Vault Cleared", f"Deleted {count} quarantined item(s).", "info")
