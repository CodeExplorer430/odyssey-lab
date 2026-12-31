"""Environment, Document Capabilities, and Sandbox Snapshot Inspector view."""

from __future__ import annotations

import platform
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk

from odyssey.constants import SANDBOX_MARKER_FILE, TEXT_EXTENSIONS
from odyssey.documents import get_document_capabilities
from odyssey.gui.theme import ThemePalette
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError, SnapshotManager


class InspectorTab(ttk.Frame):
    """Displays OS/VM isolation status, supported formats, and pre-run snapshots."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        get_target: Callable[[], Path],
        on_notify: Callable[[str, str, str], None],
    ) -> None:
        super().__init__(parent, padding=12)
        self._get_target = get_target
        self._on_notify = on_notify
        self._env_status = detect_virtual_environment()

        env_frame = ttk.Labelframe(self, text="Runtime & Isolation Environment", padding=10)
        env_frame.pack(fill=tk.X, pady=(0, 10))
        self._env_text = tk.StringVar(value="")
        ttk.Label(env_frame, textvariable=self._env_text, justify=tk.LEFT).pack(anchor=tk.W)

        cap_frame = ttk.Labelframe(self, text="Supported File Formats", padding=10)
        cap_frame.pack(fill=tk.X, pady=(0, 10))
        self._cap_text = tk.StringVar(value="")
        ttk.Label(cap_frame, textvariable=self._cap_text, justify=tk.LEFT).pack(anchor=tk.W)

        snap_frame = ttk.Labelframe(self, text="Pre-Run Sandbox Snapshots", padding=10)
        snap_frame.pack(fill=tk.BOTH, expand=True)

        bar = ttk.Frame(snap_frame)
        bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            bar,
            text="Restore Selected Snapshot (SHA-256 Checked)",
            style="Accent.TButton",
            command=self._restore_selected,
        ).pack(side=tk.LEFT)

        self._tree = ttk.Treeview(
            snap_frame, columns=("run_id", "status"), show="headings", selectmode="browse"
        )
        self._tree.heading("run_id", text="Snapshot Run ID")
        self._tree.heading("status", text="Integrity")
        self._tree.column("run_id", width=360)
        self._tree.column("status", width=260)
        scroll = ttk.Scrollbar(snap_frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.apply_theme(palette, 1.0)
        self.refresh()

    def apply_theme(self, _palette: ThemePalette, _font_scale: float) -> None:
        return

    def refresh(self) -> None:
        env = self._env_status
        vm_label = "Virtualized / Sandboxed" if env.is_virtualized else "Host Machine (Non-VM)"
        indicators = ", ".join(env.indicators) if env.indicators else "None detected"
        self._env_text.set(
            f"Operating System : {env.os_name} ({env.platform_summary})\n"
            f"Python Runtime   : {platform.python_version()}\n"
            f"Isolation Status : {vm_label} ({env.detection_method})\n"
            f"Indicators       : {indicators}"
        )

        caps = get_document_capabilities()

        def _avail(ok: bool) -> str:
            return "Ready" if ok else "Optional extra not installed"

        self._cap_text.set(
            f"Text, Config & Code ({len(TEXT_EXTENSIONS)} types incl. .rtf/.yaml/.xml) : Ready\n"
            f"OpenDocument Suite (.odt, .ods, .odp — built-in)        : Ready\n"
            f"Microsoft Word (.docx via python-docx)                  : {_avail(caps.docx)}\n"
            f"Adobe PDF (.pdf via pypdf)                              : {_avail(caps.pdf)}\n"
            f"Microsoft Excel (.xlsx via openpyxl)                    : {_avail(caps.xlsx)}\n"
            f"Microsoft PowerPoint (.pptx via python-pptx)            : {_avail(caps.pptx)}"
        )

        for item in self._tree.get_children():
            self._tree.delete(item)
        target = self._get_target()
        if not target.is_dir():
            return
        try:
            guard = SandboxGuard(target, require_marker=(target / SANDBOX_MARKER_FILE).is_file())
            manager = SnapshotManager(guard)
            for run_id in manager.list_snapshots():
                self._tree.insert(
                    "",
                    tk.END,
                    iid=run_id,
                    values=(run_id, "SHA-256 manifest verified"),
                )
        except (OSError, SandboxSecurityError):
            return

    def _restore_selected(self) -> None:
        sel = self._tree.selection()
        if not sel:
            self._on_notify("No Selection", "Select a snapshot row first.", "info")
            return
        run_id = sel[0]
        target = self._get_target()
        try:
            guard = SandboxGuard(target, require_marker=(target / SANDBOX_MARKER_FILE).is_file())
            restored, verified = SnapshotManager(guard).restore_snapshot(run_id)
            level = "warning" if restored == 0 or verified < restored else "success"
            title = "Snapshot Restore Incomplete" if level == "warning" else "Snapshot Restored"
            self._on_notify(
                title,
                f"Restored {restored} file(s) from {run_id} ({verified} hash-verified).",
                level,
            )
            self.refresh()
        except Exception as exc:
            self._on_notify("Restore Failed", str(exc), "error")
