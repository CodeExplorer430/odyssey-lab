"""View 3: Simulator Studio with native Qt controls and VisualSummaryPanel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from odyssey.constants import APP_NAME, DEFAULT_SUBSTITUTION_KEYWORD, EDUCATIONAL_MESSAGES
from odyssey.crypto.registry import SUPPORTED_CIPHERS, create_cipher
from odyssey.gui.friendly_labels import CIPHER_DESCRIPTIONS, cipher_label
from odyssey.gui.palettes import ThemePalette
from odyssey.models import EnvironmentStatus, SimulationConfig, SimulationMode, SimulationReport
from odyssey.qt_gui.controls import ModernCheckBox, SegmentedBar, StyledComboBox
from odyssey.qt_gui.icons import make_icon
from odyssey.qt_gui.summary_panel import VisualSummaryPanel
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError
from odyssey.simulator.artifacts import seed_sample_files


class SimulatorView(QWidget):
    """Sandboxed educational simulator configuration and structured summary output."""

    sandbox_initialized = Signal()

    def __init__(
        self,
        *,
        palette: ThemePalette,
        default_cipher: str,
        default_mode: str,
        default_recursive: bool,
        default_view_mode: str,
        get_target: Callable[[], Path],
        on_run: Callable[[SimulationConfig, bool], None],
        on_notify: Callable[[str, str, str], None],
        confirm_non_vm: Callable[[EnvironmentStatus], bool] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._get_target = get_target
        self._on_run = on_run
        self._on_notify = on_notify
        self._confirm_non_vm = confirm_non_vm
        self._cached_env: EnvironmentStatus | None = None
        self._mode = default_mode

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Rounded Setup Card
        card = QFrame()
        card.setObjectName("Card")
        c_box = QVBoxLayout(card)
        c_box.setContentsMargins(16, 14, 16, 14)
        c_box.setSpacing(10)

        head = QLabel("Simulation Setup")
        head.setObjectName("SectionHeading")
        c_box.addWidget(head)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        row1.addWidget(QLabel("Cipher:"))
        self._cipher_cb = StyledComboBox(palette)
        for c in SUPPORTED_CIPHERS:
            self._cipher_cb.addItem(cipher_label(c), userData=c)
        idx = self._cipher_cb.findData(default_cipher)
        if idx >= 0:
            self._cipher_cb.setCurrentIndex(idx)
        self._cipher_cb.currentIndexChanged.connect(self._sync_fields)
        row1.addWidget(self._cipher_cb, 2)

        row1.addWidget(QLabel("Shift (1-25):"))
        self._shift_edit = QLineEdit("7")
        self._shift_edit.setFixedWidth(64)
        self._shift_edit.textChanged.connect(self._validate_inline)
        row1.addWidget(self._shift_edit)

        row1.addWidget(QLabel("Keyword:"))
        self._key_edit = QLineEdit(DEFAULT_SUBSTITUTION_KEYWORD)
        self._key_edit.setFixedWidth(150)
        self._key_edit.textChanged.connect(self._validate_inline)
        row1.addWidget(self._key_edit)
        c_box.addLayout(row1)

        self._desc_lbl = QLabel("")
        self._desc_lbl.setObjectName("Muted")
        c_box.addWidget(self._desc_lbl)

        # Unified segmented Safety Mode selector
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        mode_row.addWidget(QLabel("Safety Mode:"))
        self._mode_seg = SegmentedBar(
            (
                ("non-destructive", "Non-Destructive Copy (Safe)"),
                ("reversible-replace", "Reversible Replace (Auto-Snapshot)"),
            ),
            initial=self._mode,
        )
        self._mode_seg.selection_changed.connect(self._set_mode)
        mode_row.addWidget(self._mode_seg)
        mode_row.addStretch(1)
        c_box.addLayout(mode_row)

        opts_grid = QGridLayout()
        opts_grid.setContentsMargins(0, 0, 0, 0)
        opts_grid.setHorizontalSpacing(18)
        opts_grid.setVerticalSpacing(6)
        self._seed_cb = ModernCheckBox("Seed sample files if empty", palette=palette)
        self._seed_cb.setChecked(True)
        self._infect_cb = ModernCheckBox("Create marker-tagged copies", palette=palette)
        self._infect_cb.setChecked(True)
        self._rec_cb = ModernCheckBox("Include nested subfolders", palette=palette)
        self._rec_cb.setChecked(default_recursive)
        self._popup_cb = ModernCheckBox("Preview educational popup", palette=palette)
        self._popup_cb.setChecked(False)
        opts_grid.addWidget(self._seed_cb, 0, 0)
        opts_grid.addWidget(self._infect_cb, 0, 1)
        opts_grid.addWidget(self._rec_cb, 1, 0)
        opts_grid.addWidget(self._popup_cb, 1, 1)
        opts_grid.setColumnStretch(2, 1)
        c_box.addLayout(opts_grid)

        self._consent_cb = ModernCheckBox(
            "I confirm this simulation is for authorized academic study "
            "inside the selected sandbox.",
            palette=palette,
        )
        c_box.addWidget(self._consent_cb)

        self._val_lbl = QLabel("")
        c_box.addWidget(self._val_lbl)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._init_btn = QPushButton("Initialize && Seed Sandbox")
        self._init_btn.clicked.connect(self._init_only)
        actions.addWidget(self._init_btn)

        self._run_btn = QPushButton("Run Simulation")
        self._run_btn.setObjectName("Primary")
        self._run_btn.clicked.connect(self._trigger_run)
        actions.addWidget(self._run_btn)
        actions.addStretch(1)
        c_box.addLayout(actions)
        root.addWidget(card)

        self._summary_panel = VisualSummaryPanel(
            palette=palette,
            initial_mode=default_view_mode,
            empty_title="Ready to Simulate  •  3-Step Safe Workflow",
            empty_hint=(
                "1. Pick a sandbox folder (or click Initialize & Seed Sandbox)   •   "
                "2. Choose classical cipher & Non-Destructive or Auto-Snapshot mode   •   "
                "3. Check academic consent above and click Run Simulation."
            ),
            on_copy=lambda msg: self._on_notify("Copied", msg, "info"),
        )
        root.addWidget(self._summary_panel, 1)

        self._sync_fields()
        self.apply_palette(palette)

    def _set_mode(self, key: str) -> None:
        self._mode = key
        self._mode_seg.set_active(key, emit=False)

    def set_defaults(self, *, cipher: str, mode: str, recursive: bool, view_mode: str) -> None:
        idx = self._cipher_cb.findData(cipher)
        if idx >= 0:
            self._cipher_cb.setCurrentIndex(idx)
        self._set_mode(mode)
        self._rec_cb.setChecked(recursive)
        self._summary_panel.set_mode(view_mode)
        self._sync_fields()

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._val_lbl.setStyleSheet(f"color: {palette.high}; font-weight: 600;")
        self._cipher_cb.apply_palette(palette)
        for cb in (self._seed_cb, self._infect_cb, self._rec_cb, self._popup_cb, self._consent_cb):
            cb.apply_palette(palette)
        self._init_btn.setIcon(make_icon("folder", palette.text, 15))
        self._run_btn.setIcon(make_icon("play", palette.accent_fg, 15))
        self._summary_panel.apply_palette(palette)

    def set_busy(self, busy: bool) -> None:
        self._run_btn.setEnabled(not busy)
        self._init_btn.setEnabled(not busy)

    def _active_cipher(self) -> str:
        return str(self._cipher_cb.currentData() or "rot13")

    def _sync_fields(self) -> None:
        c = self._active_cipher()
        self._desc_lbl.setText(CIPHER_DESCRIPTIONS.get(c, ""))
        self._shift_edit.setEnabled(c == "caesar")
        self._key_edit.setEnabled(c in {"substitution", "vigenere"})
        self._validate_inline()

    def _validate_inline(self) -> bool:
        c = self._active_cipher()
        if c == "caesar":
            raw = self._shift_edit.text().strip()
            if not (raw.isascii() and raw.isdigit()) or not (1 <= int(raw) <= 25):
                self._val_lbl.setText("Caesar shift must be a whole number between 1 and 25.")
                return False
        if c in {"substitution", "vigenere"}:
            letters = [ch for ch in self._key_edit.text().upper() if "A" <= ch <= "Z"]
            if c == "vigenere" and len(letters) < 2:
                self._val_lbl.setText("Vigenere keyword needs at least 2 ASCII letters.")
                return False
            if c == "substitution" and not letters:
                self._val_lbl.setText("Substitution keyword needs at least 1 ASCII letter.")
                return False
        self._val_lbl.setText("")
        return True

    def _init_only(self) -> None:
        try:
            guard = SandboxGuard.initialize(self._get_target())
            created = seed_sample_files(guard)
            self.sandbox_initialized.emit()
            self._on_notify(
                "Sandbox Ready",
                f"Initialized {guard.root.name} ({len(created)} sample file(s) seeded).",
                "success",
            )
        except (SandboxSecurityError, OSError) as exc:
            self._on_notify("Sandbox Blocked", str(exc), "error")

    def _confirm_environment(self) -> bool:
        if self._cached_env is None:
            self._cached_env = detect_virtual_environment()
        if self._cached_env.is_virtualized:
            return True
        if self._confirm_non_vm is not None:
            return self._confirm_non_vm(self._cached_env)
        reply = QMessageBox.warning(
            self,
            "Host Machine Safety Warning",
            "No virtual machine or sandbox hypervisor was detected on this host.\n\n"
            f"Target sandbox: {self._get_target()}\n"
            "Proceed only if this is a dedicated academic test folder?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def _trigger_run(self) -> None:
        if not self._consent_cb.isChecked():
            self._on_notify("Consent Required", "Check the academic consent box first.", "warning")
            return
        if not self._validate_inline():
            return
        if not self._confirm_environment():
            self._on_notify(
                "Simulation Cancelled", "Aborted outside a detected virtual machine.", "info"
            )
            return
        c = self._active_cipher()
        shift = int(self._shift_edit.text().strip()) if c == "caesar" else 13
        cfg = SimulationConfig(
            target_dir=self._get_target(),
            cipher_name=c,
            cipher_shift=shift,
            cipher_key=self._key_edit.text().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            mode=SimulationMode(self._mode),
            show_popups=False,
            lock_duration_seconds=0.35,
            seed_samples=self._seed_cb.isChecked(),
            require_consent=False,
            allow_non_vm=True,
            infect_text_files=self._infect_cb.isChecked(),
            recursive=self._rec_cb.isChecked(),
        )
        self._on_run(cfg, True)

    def display_report(self, report: SimulationReport) -> None:
        self._summary_panel.set_data(report.to_dict(), title="Simulation Overview")
        if self._popup_cb.isChecked():
            cipher = create_cipher(
                report.cipher_name,
                shift=int(report.cipher_params.get("shift", 13)),
                key=str(report.cipher_params.get("key") or DEFAULT_SUBSTITUTION_KEYWORD),
            )
            plain = EDUCATIONAL_MESSAGES[0]
            enc = cipher.encrypt(plain)
            QMessageBox.information(
                self,
                f"{APP_NAME} — Educational Popup Preview",
                f"Cipher ({report.cipher_name.upper()}):\n{enc}\n\n"
                f"Decrypted Plaintext:\n{plain}\n\nMode: {report.mode.value}",
            )
