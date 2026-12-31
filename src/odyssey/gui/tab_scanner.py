"""Scanner & Monitor view with KPI cards, severity table, and readable viewers."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, ttk

from odyssey.antivirus._recovery_helpers import DOCX_BOILERPLATE_PREFIXES
from odyssey.antivirus.watcher import WatchEvent
from odyssey.constants import MAX_CONTENT_SCAN_BYTES
from odyssey.documents.processor import DocumentProcessor
from odyssey.gui.animations import MotionManager
from odyssey.gui.controls import PopupRegistry, SegmentedControl
from odyssey.gui.friendly_labels import finding_label
from odyssey.gui.report_viewer import ReadableDataViewer, ReadableLogViewer
from odyssey.gui.theme import ThemePalette
from odyssey.gui.widgets import MetricCard, Tooltip
from odyssey.models import ScanReport, ThreatFinding
from odyssey.reporting import (
    export_csv_report,
    export_html_report,
    export_json_report,
    export_markdown_report,
)


class ScannerTab(ttk.Frame):
    """Primary Antivirus Scanner & Real-Time Monitor view."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        motion: MotionManager,
        registry: PopupRegistry,
        default_view_mode: str,
        on_scan: Callable[[], None],
        on_recover: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_notify: Callable[[str, str, str], None],
        on_inspect_cipher: Callable[[str, str], None] | None = None,
    ) -> None:
        super().__init__(parent, padding=12)
        self._palette = palette
        self._last_report: ScanReport | None = None
        self._findings_by_iid: dict[str, ThreatFinding] = {}
        self._selected_finding: ThreatFinding | None = None
        self._tooltips: list[Tooltip] = []
        self._on_notify = on_notify
        self._on_inspect_cipher = on_inspect_cipher

        # KPI Row
        kpi_row = ttk.Frame(self)
        kpi_row.pack(fill=tk.X, pady=(0, 10))
        self._card_scanned = MetricCard(
            kpi_row, label="Files Scanned", palette=palette, motion=motion, accent_role="text"
        )
        self._card_threats = MetricCard(
            kpi_row, label="Findings", palette=palette, motion=motion, accent_role="high"
        )
        self._card_encrypted = MetricCard(
            kpi_row, label="Encrypted", palette=palette, motion=motion, accent_role="accent"
        )
        self._card_infected = MetricCard(
            kpi_row, label="Infected", palette=palette, motion=motion, accent_role="accent"
        )
        self._card_artifacts = MetricCard(
            kpi_row, label="Artifacts", palette=palette, motion=motion, accent_role="secondary"
        )
        self._cards = [
            self._card_scanned,
            self._card_threats,
            self._card_encrypted,
            self._card_infected,
            self._card_artifacts,
        ]
        for idx, card in enumerate(self._cards):
            pad = (0, 8) if idx < len(self._cards) - 1 else (0, 0)
            card.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=pad)

        # Toolbar
        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, pady=(0, 10))
        self.scan_btn = ttk.Button(
            bar, text="Scan Sandbox (Ctrl+S)", style="Accent.TButton", command=on_scan
        )
        self.scan_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.recover_btn = ttk.Button(bar, text="Recover & Clean (Ctrl+R)", command=on_recover)
        self.recover_btn.pack(side=tk.LEFT, padx=(0, 6))
        self.watch_btn = ttk.Button(bar, text="Watch Sandbox", command=on_toggle_watch)
        self.watch_btn.pack(side=tk.LEFT)

        exp_html = ttk.Button(bar, text="Export HTML", command=lambda: self._export("html"))
        exp_html.pack(side=tk.RIGHT, padx=(4, 0))
        exp_md = ttk.Button(bar, text="Export MD", command=lambda: self._export("md"))
        exp_md.pack(side=tk.RIGHT, padx=(4, 0))
        exp_csv = ttk.Button(bar, text="Export CSV", command=lambda: self._export("csv"))
        exp_csv.pack(side=tk.RIGHT, padx=(4, 0))
        exp_json = ttk.Button(bar, text="Export JSON", command=lambda: self._export("json"))
        exp_json.pack(side=tk.RIGHT, padx=(4, 0))

        self._tooltips.extend(
            [
                Tooltip(self.scan_btn, "Scan sandbox for signatures & ciphers", palette, registry),
                Tooltip(self.recover_btn, "Restore snapshots, decrypt & clean", palette, registry),
                Tooltip(self.watch_btn, "Monitor sandbox changes in real time", palette, registry),
                Tooltip(exp_html, "Save standalone styled HTML forensic report", palette, registry),
            ]
        )

        # Split pane: Findings table (top) + Readable Details/Log (bottom)
        paned = ttk.PanedWindow(self, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True)

        table_box = ttk.Frame(paned)
        paned.add(table_box, weight=3)

        cols = ("severity", "type", "file", "hash", "description")
        self._tree = ttk.Treeview(table_box, columns=cols, show="headings", selectmode="browse")
        for col, title, width in (
            ("severity", "Severity", 84),
            ("type", "Category", 160),
            ("file", "File", 250),
            ("hash", "SHA-256", 130),
            ("description", "Details", 300),
        ):
            self._tree.heading(col, text=title, command=self._make_sort_cmd(col))
            self._tree.column(col, width=width, anchor=tk.W)
        scroll_y = ttk.Scrollbar(table_box, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll_y.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self._tree.bind("<<TreeviewSelect>>", self._on_select_finding)

        # Bottom panel with clean SegmentedControl switcher (no nested Notebook!)
        bottom_box = ttk.Frame(paned, padding=(0, 8, 0, 0))
        paned.add(bottom_box, weight=2)

        sub_bar = ttk.Frame(bottom_box)
        sub_bar.pack(fill=tk.X, pady=(0, 6))
        self._panel_seg = SegmentedControl(
            sub_bar,
            options=[("details", "Finding & Payload Details"), ("log", "Activity & Watch Log")],
            initial="details",
            palette=palette,
            on_change=self._switch_bottom,
        )
        self._panel_seg.pack(side=tk.LEFT)
        self._copy_hash_btn = ttk.Button(
            sub_bar, text="Copy Selected SHA-256", command=self._copy_selected_hash
        )
        self._copy_hash_btn.pack(side=tk.RIGHT)
        self._analyze_btn = ttk.Button(
            sub_bar,
            text="Analyze in Cipher Lab",
            command=self._send_to_cipher_lab,
            state=tk.DISABLED,
        )
        self._analyze_btn.pack(side=tk.RIGHT, padx=(0, 6))

        self._bottom_stack = ttk.Frame(bottom_box)
        self._bottom_stack.pack(fill=tk.BOTH, expand=True)

        self._viewer = ReadableDataViewer(
            self._bottom_stack,
            palette=palette,
            initial_mode=default_view_mode,
            empty_message=(
                "No scan run yet.\n\n"
                "Click 'Scan Sandbox (Ctrl+S)' above to inspect the selected directory, "
                "or open Simulator Studio to generate educational test artifacts first."
            ),
            on_copy=lambda msg: self._on_notify("Copied", msg, "info"),
        )
        self._log_viewer = ReadableLogViewer(
            self._bottom_stack,
            palette=palette,
            on_notify=self._on_notify,
        )

        self._switch_bottom("details")
        self.apply_theme(palette, 1.0)

    def _switch_bottom(self, panel: str) -> None:
        self._viewer.pack_forget()
        self._log_viewer.pack_forget()
        if panel == "details":
            self._viewer.pack(fill=tk.BOTH, expand=True)
        else:
            self._log_viewer.pack(fill=tk.BOTH, expand=True)

    def set_default_view_mode(self, mode: str) -> None:
        self._viewer.set_mode(mode)

    def apply_theme(self, palette: ThemePalette, font_scale: float) -> None:
        self._palette = palette
        for card in self._cards:
            card.apply_palette(palette, font_scale)
        for tip in self._tooltips:
            tip.set_palette(palette)
        self._panel_seg.apply_palette(palette, font_scale)
        self._viewer.apply_palette(palette, font_scale)
        self._log_viewer.apply_palette(palette, font_scale)
        self._tree.tag_configure("HIGH", foreground=palette.high)
        self._tree.tag_configure("MEDIUM", foreground=palette.medium)
        self._tree.tag_configure("LOW", foreground=palette.ok)

    def set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.scan_btn.config(state=state)
        self.recover_btn.config(state=state)

    def set_watching(self, watching: bool) -> None:
        self.watch_btn.config(text="Stop Watching" if watching else "Watch Sandbox")

    def append_log(self, level: str, message: str) -> None:
        self._log_viewer.append(level, message)

    def append_watch_event(self, event: WatchEvent) -> None:
        level = "ALERT" if event.threats_found > 0 else "WATCH"
        name = Path(event.file_path).name
        self._log_viewer.append(level, f"{event.event_type.upper()} {name} — {event.summary}")

    def clear_results(self) -> None:
        """Reset KPI cards, table rows, and detail viewer after recovery completes."""
        self._last_report = None
        self._selected_finding = None
        self._analyze_btn.config(state=tk.DISABLED)
        for card in self._cards:
            card.set_value(0)
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._findings_by_iid.clear()
        self._viewer.set_data(None)

    def display_report(self, report: ScanReport) -> None:
        self._last_report = report
        self._card_scanned.set_value(report.files_scanned)
        self._card_threats.set_value(report.threats_detected)
        self._card_encrypted.set_value(report.encrypted_files_found)
        self._card_infected.set_value(report.infected_files_found)
        self._card_artifacts.set_value(report.artifacts_found)

        for item in self._tree.get_children():
            self._tree.delete(item)
        self._findings_by_iid.clear()

        for idx, finding in enumerate(report.findings):
            iid = f"f_{idx}"
            self._findings_by_iid[iid] = finding
            short_hash = (finding.file_hash or "N/A")[:16]
            self._tree.insert(
                "",
                tk.END,
                iid=iid,
                values=(
                    finding.severity.value,
                    finding_label(finding.finding_type),
                    Path(finding.file_path).name,
                    short_hash,
                    finding.description,
                ),
                tags=(finding.severity.value,),
            )

        self._viewer.set_data(
            {
                "scanned_roots": report.scanned_roots,
                "duration_seconds": round(report.duration_seconds, 4),
                "document_types_scanned": report.document_types_scanned,
                "decrypted_payload": report.decrypted_payload,
                "marker_metadata": report.marker_metadata,
            },
            title="Scan & Forensic Payload Summary",
        )

    def _on_select_finding(self, _event: tk.Event[tk.Misc]) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        finding = self._findings_by_iid.get(sel[0])
        if finding is not None:
            self._selected_finding = finding
            can_analyze = self._on_inspect_cipher is not None and finding.finding_type in {
                "encrypted_file",
                "heuristic_cipher",
            }
            self._analyze_btn.config(state=tk.NORMAL if can_analyze else tk.DISABLED)
            self._panel_seg.set_value("details", notify=True)
            self._viewer.set_data(finding.to_dict(), title="Selected Finding Details")

    def _send_to_cipher_lab(self) -> None:
        if self._selected_finding is None or self._on_inspect_cipher is None:
            return
        path = Path(self._selected_finding.file_path)
        try:
            if path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                self._on_notify(
                    "File Too Large",
                    f"{path.name} exceeds the Cipher Lab inspection size cap.",
                    "warning",
                )
                return
        except OSError as exc:
            self._on_notify("Cannot Analyze", str(exc), "warning")
            return
        text, err = DocumentProcessor().extract_text(path)
        if err or not text:
            self._on_notify("Cannot Analyze", err or "No readable ciphertext found.", "warning")
            return
        lines = text.splitlines()
        if self._selected_finding.finding_type == "encrypted_file":
            for idx, line in enumerate(lines):
                if "=" * 20 in line:
                    lines = lines[idx + 1 :]
                    break
            lines = [
                ln
                for ln in lines
                if not (ln.strip().startswith("<!--") or ln.startswith(DOCX_BOILERPLATE_PREFIXES))
            ]
        body = "\n".join(lines).strip()
        self._on_inspect_cipher(body or text, path.name)

    def _copy_selected_hash(self) -> None:
        sel = self._tree.selection()
        if not sel:
            self._on_notify(
                "No Selection", "Select a finding row first to copy its SHA-256.", "info"
            )
            return
        finding = self._findings_by_iid.get(sel[0])
        if finding and finding.file_hash:
            self.clipboard_clear()
            self.clipboard_append(finding.file_hash)
            self._on_notify("Hash Copied", f"SHA-256: {finding.file_hash[:24]}...", "success")

    def _make_sort_cmd(self, col: str) -> Callable[[], None]:
        def _cmd() -> None:
            self._sort_by(col, False)

        return _cmd

    def _sort_by(self, col: str, descending: bool) -> None:
        rows = [(self._tree.set(k, col), k) for k in self._tree.get_children("")]
        rows.sort(reverse=descending)
        for index, (_val, k) in enumerate(rows):
            self._tree.move(k, "", index)
        self._tree.heading(col, command=lambda: self._sort_by(col, not descending))

    def _export(self, fmt: str) -> None:
        if self._last_report is None:
            self._on_notify("Nothing to Export", "Run a scan before exporting a report.", "warning")
            return
        ext_map = {
            "html": (".html", "HTML Forensic Report", "*.html"),
            "md": (".md", "Markdown Report", "*.md"),
            "csv": (".csv", "CSV Spreadsheet", "*.csv"),
            "json": (".json", "JSON Report", "*.json"),
        }
        ext, label, pattern = ext_map[fmt]
        out = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(label, pattern)],
            initialfile=f"odyssey_forensic_report{ext}",
        )
        if not out:
            return
        out_path = Path(out)
        try:
            if fmt == "html":
                export_html_report(self._last_report, out_path)
            elif fmt == "md":
                export_markdown_report(self._last_report, out_path)
            elif fmt == "csv":
                export_csv_report(self._last_report, out_path)
            else:
                export_json_report(self._last_report, out_path)
        except OSError as exc:
            self._on_notify("Export Failed", str(exc), "error")
            return
        self._on_notify(
            "Report Exported", f"Saved {fmt.upper()} report to {out_path.name}", "success"
        )
