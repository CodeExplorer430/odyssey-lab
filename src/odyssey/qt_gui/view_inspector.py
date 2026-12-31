"""View 5: Environment, Format Capabilities, and Sandbox Snapshot Inspector."""

from __future__ import annotations

import platform
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from odyssey.constants import SANDBOX_MARKER_FILE, TEXT_EXTENSIONS
from odyssey.documents import get_document_capabilities
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.controls import wrap_constrained_scroll
from odyssey.qt_gui.feedback import clear_layout
from odyssey.qt_gui.icons import make_icon
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError, SnapshotManager


class InspectorView(QWidget):
    """Card-based system isolation inspector, format readiness chips, and snapshot cards."""

    def __init__(
        self,
        *,
        palette: ThemePalette,
        get_target: Callable[[], Path],
        on_notify: Callable[[str, str, str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._get_target = get_target
        self._on_notify = on_notify
        self._env_status = detect_virtual_environment()
        self._ref_btn: QPushButton | None = None
        self._restore_btns: list[QPushButton] = []

        host = QWidget()
        self._body = QVBoxLayout(host)
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(12)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(wrap_constrained_scroll(host, max_width=960))

        self._env_card = QFrame()
        self._env_card.setObjectName("Card")
        self._env_grid = QGridLayout(self._env_card)
        self._env_grid.setContentsMargins(16, 14, 16, 14)
        self._env_grid.setSpacing(6)
        self._body.addWidget(self._env_card)

        self._cap_card = QFrame()
        self._cap_card.setObjectName("Card")
        self._cap_box = QVBoxLayout(self._cap_card)
        self._cap_box.setContentsMargins(16, 14, 16, 14)
        self._cap_box.setSpacing(10)
        self._body.addWidget(self._cap_card)

        self._snap_card = QFrame()
        self._snap_card.setObjectName("Card")
        self._snap_box = QVBoxLayout(self._snap_card)
        self._snap_box.setContentsMargins(16, 14, 16, 14)
        self._snap_box.setSpacing(10)
        self._body.addWidget(self._snap_card)
        self._body.addStretch(1)

        self.refresh()

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        if self._ref_btn is not None:
            self._ref_btn.setIcon(make_icon("restore", palette.text, 14))
        for btn in self._restore_btns:
            btn.setIcon(make_icon("restore", palette.accent_fg, 14))

    def refresh(self) -> None:
        # 1. Runtime & Isolation card
        clear_layout(self._env_grid)
        env = self._env_status
        hdr = QLabel("Runtime & Isolation Environment")
        hdr.setObjectName("SectionHeading")
        self._env_grid.addWidget(hdr, 0, 0, 1, 2)

        badge = QLabel("Virtualized / Sandboxed" if env.is_virtualized else "Host Machine")
        badge.setObjectName("SevLow" if env.is_virtualized else "SevMed")
        rows = [
            ("Operating System", f"{env.os_name} ({env.platform_summary})"),
            ("Python Runtime", platform.python_version()),
            ("Detection Method", env.detection_method),
            ("Indicators", ", ".join(env.indicators) if env.indicators else "None detected"),
        ]
        self._env_grid.addWidget(QLabel("Isolation Status"), 1, 0)
        self._env_grid.addWidget(badge, 1, 1, alignment=Qt.AlignmentFlag.AlignLeft)
        for idx, (k, v) in enumerate(rows, start=2):
            kl = QLabel(k)
            kl.setObjectName("Muted")
            vl = QLabel(v)
            vl.setWordWrap(True)
            self._env_grid.addWidget(kl, idx, 0)
            self._env_grid.addWidget(vl, idx, 1)
        self._env_grid.setColumnStretch(1, 1)

        # 2. Supported Format Chips
        clear_layout(self._cap_box)
        ch = QLabel("Supported File Formats")
        ch.setObjectName("SectionHeading")
        self._cap_box.addWidget(ch)
        caps = get_document_capabilities()
        chip_grid = QGridLayout()
        chip_grid.setSpacing(8)
        items = [
            (f"Text & Source Code ({len(TEXT_EXTENSIONS) - 1} types)", True),
            ("Rich Text (.rtf)", True),
            ("OpenDocument (.odt/.ods/.odp)", True),
            ("Word (.docx)", caps.docx),
            ("PDF (.pdf via pypdf)", caps.pdf),
            ("Excel (.xlsx)", caps.xlsx),
            ("PowerPoint (.pptx)", caps.pptx),
        ]
        for idx, (label, ready) in enumerate(items):
            pill = QLabel(f"{label}  •  {'Ready' if ready else 'Optional'}")
            pill.setObjectName("SevLow" if ready else "Chip")
            r, c = divmod(idx, 3)
            chip_grid.addWidget(pill, r, c)
        self._cap_box.addLayout(chip_grid)

        # 3. Pre-Run Snapshots
        self._ref_btn = None
        self._restore_btns.clear()
        clear_layout(self._snap_box)
        sh_row = QHBoxLayout()
        sh = QLabel("Pre-Run Sandbox Snapshots")
        sh.setObjectName("SectionHeading")
        sh_row.addWidget(sh)
        sh_row.addStretch(1)
        ref_btn = QPushButton("Refresh")
        ref_btn.setObjectName("CompactBtn")
        ref_btn.setIcon(make_icon("restore", self._palette.text, 14))
        ref_btn.clicked.connect(self.refresh)
        self._ref_btn = ref_btn
        sh_row.addWidget(ref_btn)
        self._snap_box.addLayout(sh_row)

        snapshots = self._load_snapshots()
        if not snapshots:
            hint = QLabel(
                "No snapshots in the active sandbox yet. Snapshots are created automatically "
                "whenever Reversible Replace mode runs."
            )
            hint.setObjectName("Muted")
            hint.setWordWrap(True)
            self._snap_box.addWidget(hint)
            return

        for run_id in snapshots:
            row_card = QFrame()
            row_card.setObjectName("FindingCard")
            rb = QHBoxLayout(row_card)
            rb.setContentsMargins(12, 8, 12, 8)
            rb.addWidget(QLabel(run_id))
            pill = QLabel("SHA-256 Verified Manifest")
            pill.setObjectName("SevLow")
            rb.addWidget(pill)
            rb.addStretch(1)
            btn = QPushButton("Restore Snapshot")
            btn.setObjectName("Primary")
            btn.setIcon(make_icon("restore", self._palette.accent_fg, 14))
            btn.clicked.connect(lambda _c=False, r=run_id: self._restore(r))
            self._restore_btns.append(btn)
            rb.addWidget(btn)
            self._snap_box.addWidget(row_card)

    def _load_snapshots(self) -> list[str]:
        target = self._get_target()
        if not target.is_dir():
            return []
        try:
            guard = SandboxGuard(target, require_marker=(target / SANDBOX_MARKER_FILE).is_file())
            return SnapshotManager(guard).list_snapshots()
        except (OSError, SandboxSecurityError):
            return []

    def _restore(self, run_id: str) -> None:
        target = self._get_target()
        try:
            guard = SandboxGuard(target, require_marker=(target / SANDBOX_MARKER_FILE).is_file())
            restored, verified = SnapshotManager(guard).restore_snapshot(run_id)
            self._on_notify(
                "Snapshot Restored",
                f"Restored {restored} file(s) from {run_id} ({verified} SHA-256 verified).",
                "success",
            )
            self.refresh()
        except Exception as exc:
            self._on_notify("Restore Failed", str(exc), "error")
