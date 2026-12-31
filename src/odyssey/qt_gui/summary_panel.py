"""Structured Visual Summary Panel replacing monospace ASCII text boxes."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from odyssey.gui.friendly_labels import (
    cipher_label,
    finding_label,
    format_readable_summary,
    mode_label,
)
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.controls import SegmentedBar
from odyssey.qt_gui.feedback import clear_layout
from odyssey.qt_gui.icons import make_icon


def _soft_wrap(value: str) -> str:
    """Allow Qt QLabel word-wrap on long unbroken file paths or 64-char SHA-256 digests."""
    if len(value) <= 36:
        return value
    if "/" in value or "\\" in value:
        return value.replace("/", "/\u200b").replace("\\", "\\\u200b")
    if " " not in value:
        return "\u200b".join(value[i : i + 32] for i in range(0, len(value), 32))
    return value


class JsonSyntaxHighlighter(QSyntaxHighlighter):
    """Single-pass JSON syntax highlighter themed to the active ThemePalette."""

    _TOKEN_RE = re.compile(
        r'(?P<key>"[^"\\]*(?:\\.[^"\\]*)*"\s*(?=:))'
        r'|(?P<string>"[^"\\]*(?:\\.[^"\\]*)*")'
        r"|(?P<number>(?<![\w])-?\d+(?:\.\d+)?\b)"
        r"|(?P<bool>\b(?:true|false|null)\b)"
    )

    def __init__(self, doc: QTextDocument, palette: ThemePalette) -> None:
        super().__init__(doc)
        self._formats: dict[str, QTextCharFormat] = {}
        self.apply_palette(palette)

    def apply_palette(self, palette: ThemePalette) -> None:
        colors = {
            "key": palette.accent,
            "string": palette.secondary,
            "number": palette.ok,
            "bool": palette.medium,
        }
        self._formats.clear()
        for role, color in colors.items():
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if role == "key":
                fmt.setFontWeight(700)
            self._formats[role] = fmt
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        for match in self._TOKEN_RE.finditer(text):
            role = match.lastgroup
            if role is not None and role in self._formats:
                self.setFormat(match.start(), match.end() - match.start(), self._formats[role])


class VisualSummaryPanel(QWidget):
    """Displays Odyssey reports as Structured Visual Cards, Searchable Tree, or JSON."""

    def __init__(
        self,
        *,
        palette: ThemePalette,
        initial_mode: str = "summary",
        empty_title: str = "No Report Selected",
        empty_hint: str = "Run a scan or simulation to view structured insights here.",
        on_copy: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._mode = initial_mode if initial_mode in {"summary", "tree", "json"} else "summary"
        self._data: dict[str, Any] | None = None
        self._title = "Summary"
        self._empty_title = empty_title
        self._empty_hint = empty_hint
        self._on_copy = on_copy

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Header segmented mode switcher
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._seg = SegmentedBar(
            (
                ("summary", "Visual Summary"),
                ("tree", "Structured Tree"),
                ("json", "Raw JSON"),
            ),
            initial=self._mode,
        )
        self._seg.selection_changed.connect(self.set_mode)
        bar.addWidget(self._seg)

        bar.addStretch(1)
        self._copy_btn = QPushButton("Copy")
        self._copy_btn.setObjectName("CompactBtn")
        self._copy_btn.setIcon(make_icon("copy", palette.text, 14))
        self._copy_btn.clicked.connect(self._copy_current)
        bar.addWidget(self._copy_btn)
        root.addLayout(bar)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        # Page 0: Visual Summary Scroll Area (real Qt cards & key-value grids!)
        self._summary_scroll = QScrollArea()
        self._summary_scroll.setWidgetResizable(True)
        self._summary_host = QWidget()
        self._summary_layout = QVBoxLayout(self._summary_host)
        self._summary_layout.setContentsMargins(2, 2, 6, 2)
        self._summary_layout.setSpacing(10)
        self._summary_layout.addStretch(1)
        self._summary_scroll.setWidget(self._summary_host)
        self._stack.addWidget(self._summary_scroll)

        # Page 1: Searchable Structured Tree
        tree_page = QWidget()
        tree_box = QVBoxLayout(tree_page)
        tree_box.setContentsMargins(0, 0, 0, 0)
        tree_box.setSpacing(6)
        self._tree_filter = QLineEdit()
        self._tree_filter.setPlaceholderText("Filter fields or values...")
        self._tree_filter.setClearButtonEnabled(True)
        self._tree_filter.textChanged.connect(self._rebuild_tree)
        tree_box.addWidget(self._tree_filter)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["Field", "Value", "Type"])
        self._tree.setAlternatingRowColors(True)
        self._tree.setColumnWidth(0, 200)
        self._tree.setColumnWidth(1, 320)
        tree_box.addWidget(self._tree, 1)
        self._stack.addWidget(tree_page)

        # Page 2: Syntax-Highlighted Raw JSON
        self._json_edit = QPlainTextEdit()
        self._json_edit.setObjectName("MonoEditor")
        self._json_edit.setReadOnly(True)
        self._highlighter = JsonSyntaxHighlighter(self._json_edit.document(), palette)
        self._stack.addWidget(self._json_edit)

        self.set_mode(self._mode)
        self._render_summary()

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        if mode not in {"summary", "tree", "json"}:
            return
        self._mode = mode
        self._seg.set_active(mode, emit=False)
        idx = {"summary": 0, "tree": 1, "json": 2}[mode]
        self._stack.setCurrentIndex(idx)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._highlighter.apply_palette(palette)
        self._copy_btn.setIcon(make_icon("copy", palette.text, 14))
        self._render_summary()

    def set_data(self, data: Mapping[str, Any] | None, *, title: str = "Summary") -> None:
        self._title = title
        self._data = dict(data) if data is not None else None
        if self._data is None:
            self._json_edit.setPlainText("")
        else:
            self._json_edit.setPlainText(json.dumps(self._data, indent=2))
        self._render_summary()
        self._rebuild_tree()

    def _render_summary(self) -> None:
        clear_layout(self._summary_layout)

        if self._data is None:
            empty = QFrame()
            empty.setObjectName("EmptyCard")
            box = QVBoxLayout(empty)
            box.setContentsMargins(18, 22, 18, 22)
            t = QLabel(self._empty_title)
            t.setObjectName("SectionHeading")
            h = QLabel(self._empty_hint)
            h.setObjectName("Muted")
            h.setWordWrap(True)
            box.addWidget(t)
            box.addWidget(h)
            self._summary_layout.addWidget(empty)
            self._summary_layout.addStretch(1)
            return

        data = self._data
        if "run_id" in data and "files_discovered" in data:
            self._add_kv_card(
                "Simulation Overview",
                [
                    ("Run ID", str(data.get("run_id", "N/A"))),
                    ("Safety Mode", mode_label(str(data.get("mode", "")))),
                    ("Cipher", cipher_label(str(data.get("cipher_name", "")))),
                    ("Duration", f"{float(data.get('duration_seconds', 0.0)):.2f}s"),
                    ("Sandbox", str(data.get("target_dir", ""))),
                    (
                        "Snapshot Backup",
                        str(data.get("snapshot_id") or "Not needed (non-destructive)"),
                    ),
                ],
            )
            self._add_chip_card(
                "Simulation Counters",
                [
                    f"Discovered: {data.get('files_discovered', 0)}",
                    f"Encrypted: {data.get('files_encrypted', 0)}",
                    f"Marker Copies: {data.get('files_infected', 0)}",
                    f"Temp Locks Restored: {data.get('files_locked_and_restored', 0)}",
                ],
            )
            doc_types = data.get("document_types_processed")
            if isinstance(doc_types, Mapping) and doc_types:
                self._add_chip_card(
                    "Processed File Types",
                    [f"{ext}: {cnt}" for ext, cnt in sorted(doc_types.items())],
                )
        elif "finding_type" in data and "file_path" in data:
            fpath = str(data.get("file_path", ""))
            self._add_kv_card(
                "Threat Finding Details",
                [
                    ("Category", finding_label(str(data.get("finding_type", "")))),
                    ("Severity", str(data.get("severity", "MEDIUM"))),
                    ("File Name", Path(fpath).name),
                    ("Full Path", fpath),
                    ("File Type", str(data.get("document_type") or "Unknown")),
                    ("SHA-256", str(data.get("file_hash") or "N/A")),
                    ("Details", str(data.get("description", ""))),
                ],
            )
            inds = data.get("indicators")
            if isinstance(inds, list) and inds:
                self._add_chip_card("Matched Indicators", [str(i) for i in inds])
        else:
            roots = data.get("scanned_roots", [])
            root_str = ", ".join(str(r) for r in roots) if isinstance(roots, list) else str(roots)
            self._add_kv_card(
                self._title,
                [
                    ("Scanned Root", root_str or "(none)"),
                    ("Duration", f"{float(data.get('duration_seconds', 0.0)):.3f}s"),
                ],
            )
            doc_types = data.get("document_types_scanned")
            if isinstance(doc_types, Mapping) and doc_types:
                self._add_chip_card(
                    "Scanned File Types",
                    [f"{ext} x{cnt}" for ext, cnt in sorted(doc_types.items())],
                )
            payload = data.get("decrypted_payload")
            if isinstance(payload, Mapping):
                vid = payload.get("virus_identification", {})
                crypto = payload.get("cryptographic_implementation", {})
                rows: list[tuple[str, str]] = []
                if isinstance(vid, Mapping):
                    sim_name = f"{vid.get('name', 'Odyssey')} {vid.get('version', '')}"
                    rows.append(("Simulator", sim_name))
                    rows.append(("Signature", str(vid.get("signature", "N/A"))))
                if isinstance(crypto, Mapping):
                    rows.append(("Cipher", cipher_label(str(crypto.get("algorithm", "rot13")))))
                    if "key" in crypto:
                        rows.append(("Key", str(crypto["key"])))
                    if "shift" in crypto:
                        rows.append(("Shift", str(crypto["shift"])))
                if rows:
                    self._add_kv_card("Decrypted Simulator Payload", rows)

        self._summary_layout.addStretch(1)

    def _add_kv_card(self, title: str, rows: list[tuple[str, str]]) -> None:
        card = QFrame()
        card.setObjectName("SummaryCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        heading = QLabel(title)
        heading.setObjectName("SectionHeading")
        box.addWidget(heading)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(5)
        for idx, (label, val) in enumerate(rows):
            k_lbl = QLabel(label)
            k_lbl.setObjectName("Muted")
            v_lbl = QLabel(_soft_wrap(val))
            v_lbl.setWordWrap(True)
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(k_lbl, idx, 0, alignment=Qt.AlignmentFlag.AlignTop)
            grid.addWidget(v_lbl, idx, 1)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        self._summary_layout.addWidget(card)

    def _add_chip_card(self, title: str, items: list[str]) -> None:
        card = QFrame()
        card.setObjectName("SummaryCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)
        heading = QLabel(title)
        heading.setObjectName("SectionHeading")
        box.addWidget(heading)

        # Wrap chips across clean rows of 3
        grid = QGridLayout()
        grid.setSpacing(6)
        for idx, text in enumerate(items):
            chip = QLabel(text)
            chip.setObjectName("Chip")
            chip.setWordWrap(True)
            r, c = divmod(idx, 3)
            grid.addWidget(chip, r, c)
        box.addLayout(grid)
        self._summary_layout.addWidget(card)

    def _rebuild_tree(self) -> None:
        self._tree.clear()
        if self._data is None:
            return
        needle = self._tree_filter.text().strip().lower()
        self._populate_tree(self._tree.invisibleRootItem(), self._data, needle)
        self._tree.expandAll()

    def _populate_tree(self, parent: QTreeWidgetItem, obj: Any, needle: str) -> bool:
        matched = False
        if isinstance(obj, Mapping):
            for key, val in obj.items():
                pretty = str(key).replace("_", " ").title()
                key_matches = bool(needle) and needle in pretty.lower()
                if isinstance(val, (Mapping, list)):
                    node = QTreeWidgetItem([pretty, "", type(val).__name__])
                    has_child = self._populate_tree(node, val, "" if key_matches else needle)
                    if has_child or not needle or key_matches:
                        parent.addChild(node)
                        matched = True
                else:
                    s_val = str(val)
                    if not needle or needle in pretty.lower() or needle in s_val.lower():
                        parent.addChild(QTreeWidgetItem([pretty, s_val, type(val).__name__]))
                        matched = True
        elif isinstance(obj, list):
            for idx, val in enumerate(obj):
                pretty = f"[{idx}]"
                if isinstance(val, (Mapping, list)):
                    node = QTreeWidgetItem([pretty, "", type(val).__name__])
                    if self._populate_tree(node, val, needle) or not needle:
                        parent.addChild(node)
                        matched = True
                else:
                    s_val = str(val)
                    if not needle or needle in s_val.lower():
                        parent.addChild(QTreeWidgetItem([pretty, s_val, type(val).__name__]))
                        matched = True
        return matched

    def _copy_current(self) -> None:
        if self._data is None:
            return
        text = (
            json.dumps(self._data, indent=2)
            if self._mode == "json"
            else format_readable_summary(self._data, title=self._title)
        )
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(text)
        if self._on_copy is not None:
            self._on_copy("Copied formatted report to clipboard.")
