"""View 1: Scanner & Monitor with KPI cards, FindingCardList, and Detail Drawer."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from odyssey.antivirus.watcher import WatchEvent
from odyssey.constants import MAX_CONTENT_SCAN_BYTES
from odyssey.documents.processor import DocumentProcessor
from odyssey.gui.palettes import ThemePalette
from odyssey.models import ScanReport, ThreatFinding
from odyssey.qt_gui.cards import FindingCardList
from odyssey.qt_gui.controls import SegmentedBar
from odyssey.qt_gui.feedback import AnimatedMetricCard
from odyssey.qt_gui.icons import make_icon
from odyssey.qt_gui.log_view import ModernLogView
from odyssey.qt_gui.summary_panel import VisualSummaryPanel
from odyssey.reporting import (
    export_csv_report,
    export_html_report,
    export_json_report,
    export_markdown_report,
)


class ScannerView(QWidget):
    """Primary Antivirus Scanner & Real-Time Sandbox Monitor workspace."""

    inspect_in_cipher_lab = Signal(str, str)

    def __init__(
        self,
        *,
        palette: ThemePalette,
        default_view_mode: str,
        on_scan: Callable[[], None],
        on_recover: Callable[[], None],
        on_toggle_watch: Callable[[], None],
        on_notify: Callable[[str, str, str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._on_notify = on_notify
        self._last_report: ScanReport | None = None
        self._selected_finding: ThreatFinding | None = None
        self.reduce_motion = False

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # 5 KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self._c_scanned = AnimatedMetricCard("Files Scanned", palette=palette, role="text")
        self._c_threats = AnimatedMetricCard("Findings", palette=palette, role="high")
        self._c_encrypted = AnimatedMetricCard("Encrypted", palette=palette, role="accent")
        self._c_infected = AnimatedMetricCard("Infected", palette=palette, role="accent")
        self._c_artifacts = AnimatedMetricCard("Artifacts", palette=palette, role="secondary")
        self._cards = [
            self._c_scanned,
            self._c_threats,
            self._c_encrypted,
            self._c_infected,
            self._c_artifacts,
        ]
        for card in self._cards:
            kpi_row.addWidget(card, 1)
        root.addLayout(kpi_row)

        # Action Toolbar
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self._scan_btn = QPushButton("Scan Sandbox")
        self._scan_btn.setObjectName("Primary")
        self._scan_btn.clicked.connect(on_scan)
        bar.addWidget(self._scan_btn)

        self._recover_btn = QPushButton("Recover && Clean")
        self._recover_btn.clicked.connect(on_recover)
        bar.addWidget(self._recover_btn)

        self._watch_btn = QPushButton("Watch Sandbox")
        self._watch_btn.clicked.connect(on_toggle_watch)
        bar.addWidget(self._watch_btn)

        bar.addStretch(1)

        self._export_btn = QPushButton("Export Report")
        export_menu = QMenu(self._export_btn)
        export_menu.addAction("Standalone HTML Report (.html)", lambda: self._export("html"))
        export_menu.addAction("Markdown Forensic Report (.md)", lambda: self._export("md"))
        export_menu.addAction("CSV Spreadsheet (.csv)", lambda: self._export("csv"))
        export_menu.addAction("Structured JSON (.json)", lambda: self._export("json"))
        self._export_btn.setMenu(export_menu)
        bar.addWidget(self._export_btn)
        root.addLayout(bar)

        # Horizontal Split: FindingCardList (left) | Detail Drawer (right)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        self._finding_list = FindingCardList(palette=palette, on_scan_cta=on_scan)
        self._finding_list.finding_selected.connect(self._on_select_finding)
        self._finding_list.copy_hash_requested.connect(self._copy_sha)
        splitter.addWidget(self._finding_list)

        drawer = QWidget()
        d_box = QVBoxLayout(drawer)
        d_box.setContentsMargins(8, 0, 0, 0)
        d_box.setSpacing(8)

        d_bar = QHBoxLayout()
        d_bar.setSpacing(6)
        self._drawer_seg = SegmentedBar(
            (("details", "Details & Payload"), ("log", "Activity & Watch Log")),
            initial="details",
        )
        self._drawer_seg.selection_changed.connect(self._switch_drawer)
        d_bar.addWidget(self._drawer_seg)
        d_bar.addStretch(1)
        self._analyze_btn = QPushButton("Analyze in Cipher Lab")
        self._analyze_btn.setObjectName("CompactBtn")
        self._analyze_btn.clicked.connect(self._send_to_cipher_lab)
        self._analyze_btn.hide()
        d_bar.addWidget(self._analyze_btn)
        d_box.addLayout(d_bar)

        self._drawer_stack = QStackedWidget()
        self._summary_panel = VisualSummaryPanel(
            palette=palette,
            initial_mode=default_view_mode,
            empty_title="No Scan Results Yet",
            empty_hint=(
                "Run a scan or click any finding card to inspect details and decrypted payloads."
            ),
            on_copy=lambda msg: self._on_notify("Copied", msg, "info"),
        )
        self._log_view = ModernLogView(palette=palette, on_notify=self._on_notify)
        self._drawer_stack.addWidget(self._summary_panel)
        self._drawer_stack.addWidget(self._log_view)
        d_box.addWidget(self._drawer_stack, 1)

        splitter.addWidget(drawer)
        splitter.setSizes([560, 440])
        root.addWidget(splitter, 1)

        self.apply_palette(palette)

    @property
    def finding_list(self) -> FindingCardList:
        return self._finding_list

    @property
    def summary_panel(self) -> VisualSummaryPanel:
        return self._summary_panel

    def _switch_drawer(self, key: str) -> None:
        self._drawer_seg.set_active(key, emit=False)
        self._drawer_stack.setCurrentIndex(0 if key == "details" else 1)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        for card in self._cards:
            card.apply_palette(palette)
        self._scan_btn.setIcon(make_icon("shield", palette.accent_fg, 16))
        self._recover_btn.setIcon(make_icon("restore", palette.text, 15))
        watch_color = (
            palette.secondary if self._watch_btn.objectName() == "WatchActive" else palette.text
        )
        self._watch_btn.setIcon(make_icon("eye", watch_color, 15))
        self._export_btn.setIcon(make_icon("download", palette.text, 15))
        self._analyze_btn.setIcon(make_icon("key", palette.accent, 14))
        self._finding_list.set_palette(palette)
        self._summary_panel.apply_palette(palette)
        self._log_view.apply_palette(palette)

    def set_busy(self, busy: bool) -> None:
        self._scan_btn.setEnabled(not busy)
        self._recover_btn.setEnabled(not busy)

    def set_watching(self, watching: bool) -> None:
        self._watch_btn.setText("Watching Live..." if watching else "Watch Sandbox")
        self._watch_btn.setObjectName("WatchActive" if watching else "")
        self._watch_btn.setIcon(
            make_icon("eye", self._palette.secondary if watching else self._palette.text, 15)
        )
        self._watch_btn.style().unpolish(self._watch_btn)
        self._watch_btn.style().polish(self._watch_btn)

    def set_default_view_mode(self, mode: str) -> None:
        self._summary_panel.set_mode(mode)

    def append_log(self, level: str, message: str) -> None:
        self._log_view.append_entry(level, message)

    def append_watch_event(self, event: WatchEvent) -> None:
        lvl = "ALERT" if event.threats_found > 0 else "WATCH"
        self._log_view.append_entry(
            lvl, f"{event.event_type.upper()} {Path(event.file_path).name} — {event.summary}"
        )

    def clear_results(self) -> None:
        """Clear stale findings and reset KPIs after recovery completes."""
        self._last_report = None
        self._selected_finding = None
        self._analyze_btn.hide()
        rm = self.reduce_motion
        for card in self._cards:
            card.set_value(0, reduce_motion=rm)
        self._finding_list.set_findings([])
        self._summary_panel.set_data(None)

    def display_report(self, report: ScanReport) -> None:
        self._last_report = report
        self._selected_finding = None
        self._analyze_btn.hide()
        rm = self.reduce_motion
        self._c_scanned.set_value(report.files_scanned, reduce_motion=rm)
        self._c_threats.set_value(report.threats_detected, reduce_motion=rm)
        self._c_encrypted.set_value(report.encrypted_files_found, reduce_motion=rm)
        self._c_infected.set_value(report.infected_files_found, reduce_motion=rm)
        self._c_artifacts.set_value(report.artifacts_found, reduce_motion=rm)
        self._finding_list.set_findings(report.findings)
        self._summary_panel.set_data(
            {
                "scanned_roots": report.scanned_roots,
                "duration_seconds": round(report.duration_seconds, 4),
                "document_types_scanned": report.document_types_scanned,
                "decrypted_payload": report.decrypted_payload,
                "marker_metadata": report.marker_metadata,
            },
            title="Scan & Payload Summary",
        )

    def _on_select_finding(self, finding: ThreatFinding) -> None:
        self._selected_finding = finding
        self._switch_drawer("details")
        self._summary_panel.set_data(finding.to_dict(), title="Threat Finding Details")
        can_analyze = finding.finding_type in {"encrypted_file", "heuristic_cipher"}
        self._analyze_btn.setVisible(can_analyze)

    def _send_to_cipher_lab(self) -> None:
        if self._selected_finding is None:
            return
        path = Path(self._selected_finding.file_path)
        try:
            if path.stat().st_size > MAX_CONTENT_SCAN_BYTES:
                self._on_notify(
                    "File Too Large",
                    f"{path.name} exceeds the {MAX_CONTENT_SCAN_BYTES // (1024 * 1024)} MiB "
                    "Cipher Lab inspection cap.",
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
            docx_headers = (
                "Encrypted Document -",
                "Encrypted Content:",
                "Educational Note:",
                "This document was encrypted",
                "This document has been encrypted",
                "ROT13 is a simple Caesar cipher",
                "This is part of a cybersecurity",
            )
            lines = [
                ln
                for ln in lines
                if not (ln.strip().startswith("<!--") or ln.startswith(docx_headers))
            ]
        body = "\n".join(lines).strip()
        self.inspect_in_cipher_lab.emit(body or text, path.name)

    def _copy_sha(self, sha_hash: str) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(sha_hash)
        self._on_notify("Hash Copied", f"SHA-256: {sha_hash[:24]}...", "success")

    def _export(self, fmt: str) -> None:
        if self._last_report is None:
            self._on_notify("Nothing to Export", "Run a scan before exporting a report.", "warning")
            return
        ext_map = {
            "html": (".html", "HTML Report (*.html)"),
            "md": (".md", "Markdown Report (*.md)"),
            "csv": (".csv", "CSV Spreadsheet (*.csv)"),
            "json": (".json", "JSON Report (*.json)"),
        }
        ext, filt = ext_map[fmt]
        out, _ = QFileDialog.getSaveFileName(
            self, "Export Forensic Report", f"odyssey_forensic_report{ext}", filt
        )
        if not out:
            return
        path = Path(out)
        try:
            if fmt == "html":
                export_html_report(self._last_report, path)
            elif fmt == "md":
                export_markdown_report(self._last_report, path)
            elif fmt == "csv":
                export_csv_report(self._last_report, path)
            else:
                export_json_report(self._last_report, path)
        except OSError as exc:
            self._on_notify("Export Failed", str(exc), "error")
            return
        self._on_notify("Report Exported", f"Saved {fmt.upper()} report to {path.name}", "success")
