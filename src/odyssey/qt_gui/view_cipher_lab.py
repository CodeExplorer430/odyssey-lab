"""View 4: Interactive Cipher Lab & Cryptanalysis Playground."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from odyssey.constants import DEFAULT_SUBSTITUTION_KEYWORD
from odyssey.crypto import (
    SUPPORTED_CIPHERS,
    compute_index_of_coincidence,
    compute_letter_frequencies,
    create_cipher,
    detect_cipher,
)
from odyssey.gui.friendly_labels import CIPHER_DESCRIPTIONS, cipher_label
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.charts import FrequencyChartWidget
from odyssey.qt_gui.controls import StyledComboBox
from odyssey.qt_gui.icons import make_icon

_DEMO_TEXT = (
    "Sing to me of the man, Muse, the man of twists and turns driven time and again "
    "off course once he had plundered the hallowed heights of Troy. "
    "Odyssey Security Lab demonstrates classical ciphers and frequency cryptanalysis."
)


class CipherLabView(QWidget):
    """Live encrypt/decrypt playground with IoC pill and hoverable frequency chart."""

    def __init__(
        self,
        *,
        palette: ThemePalette,
        on_notify: Callable[[str, str, str], None],
        reduce_motion: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._on_notify = on_notify

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Row 1: Cipher parameters
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        row1.addWidget(QLabel("Cipher:"))
        self._cipher_cb = StyledComboBox(palette)
        for c in SUPPORTED_CIPHERS:
            self._cipher_cb.addItem(cipher_label(c), userData=c)
        vig_idx = self._cipher_cb.findData("vigenere")
        if vig_idx >= 0:
            self._cipher_cb.setCurrentIndex(vig_idx)
        self._cipher_cb.currentIndexChanged.connect(self._sync_fields)
        row1.addWidget(self._cipher_cb, 2)

        row1.addWidget(QLabel("Shift:"))
        self._shift_edit = QLineEdit("7")
        self._shift_edit.setFixedWidth(56)
        row1.addWidget(self._shift_edit)

        row1.addWidget(QLabel("Key:"))
        self._key_edit = QLineEdit(DEFAULT_SUBSTITUTION_KEYWORD)
        self._key_edit.setFixedWidth(150)
        row1.addWidget(self._key_edit)
        row1.addStretch(1)
        root.addLayout(row1)

        self._desc_lbl = QLabel("")
        self._desc_lbl.setObjectName("Muted")
        root.addWidget(self._desc_lbl)

        # Row 2: Action buttons
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self._enc_btn = QPushButton("Encrypt")
        self._enc_btn.setObjectName("Primary")
        self._enc_btn.clicked.connect(self._encrypt)
        row2.addWidget(self._enc_btn)

        self._dec_btn = QPushButton("Decrypt")
        self._dec_btn.clicked.connect(self._decrypt)
        row2.addWidget(self._dec_btn)

        self._detect_btn = QPushButton("Auto-Detect Cipher")
        self._detect_btn.clicked.connect(self._auto_detect)
        row2.addWidget(self._detect_btn)

        swap_btn = QPushButton("Swap Panes")
        swap_btn.clicked.connect(self._swap)
        row2.addWidget(swap_btn)
        row2.addStretch(1)
        root.addLayout(row2)

        # Split Editors
        editors = QSplitter(Qt.Orientation.Horizontal)
        left_card = QFrame()
        left_card.setObjectName("Card")
        lb = QVBoxLayout(left_card)
        lb.setContentsMargins(12, 10, 12, 10)
        l_hdr = QLabel("Plaintext")
        l_hdr.setObjectName("SectionHeading")
        lb.addWidget(l_hdr)
        self._plain = QPlainTextEdit(_DEMO_TEXT)
        self._plain.setObjectName("MonoEditor")
        lb.addWidget(self._plain, 1)
        editors.addWidget(left_card)

        right_card = QFrame()
        right_card.setObjectName("Card")
        rb = QVBoxLayout(right_card)
        rb.setContentsMargins(12, 10, 12, 10)
        r_hdr = QLabel("Ciphertext")
        r_hdr.setObjectName("SectionHeading")
        rb.addWidget(r_hdr)
        self._cipher_out = QPlainTextEdit()
        self._cipher_out.setObjectName("MonoEditor")
        rb.addWidget(self._cipher_out, 1)
        editors.addWidget(right_card)
        root.addWidget(editors, 1)

        # Cryptanalysis Card (Header + Hoverable QPainter Chart)
        chart_card = QFrame()
        chart_card.setObjectName("Card")
        cc_box = QVBoxLayout(chart_card)
        cc_box.setContentsMargins(14, 12, 14, 12)
        cc_box.setSpacing(8)
        meta_row = QHBoxLayout()
        self._ioc_chip = QLabel("Index of Coincidence: —")
        self._ioc_chip.setObjectName("SectionHeading")
        meta_row.addWidget(self._ioc_chip)
        meta_row.addStretch(1)
        self._detect_chip = QLabel("Heuristic Detector: Ready")
        self._detect_chip.setObjectName("Chip")
        meta_row.addWidget(self._detect_chip)
        cc_box.addLayout(meta_row)

        self._chart = FrequencyChartWidget(palette)
        self._chart.reduce_motion = reduce_motion
        cc_box.addWidget(self._chart)
        root.addWidget(chart_card)

        self._sync_fields()
        self.apply_palette(palette)
        self._encrypt()

    @property
    def chart(self) -> FrequencyChartWidget:
        return self._chart

    @property
    def detect_text(self) -> str:
        return self._detect_chip.text()

    def load_ciphertext(self, text: str, source_name: str = "") -> None:
        """Load external ciphertext (e.g. from Scanner) and analyze live."""
        self._cipher_out.setPlainText(text)
        self._refresh_stats(text, auto_detect=True)
        if source_name:
            self._on_notify("Loaded in Cipher Lab", f"Analyzing {source_name}.", "info")

    def set_reduce_motion(self, reduce_motion: bool) -> None:
        self._chart.reduce_motion = reduce_motion

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._cipher_cb.apply_palette(palette)
        self._enc_btn.setIcon(make_icon("key", palette.accent_fg, 15))
        self._detect_btn.setIcon(make_icon("search", palette.text, 15))
        self._chart.apply_palette(palette)

    def _active_cipher(self) -> str:
        return str(self._cipher_cb.currentData() or "rot13")

    def _sync_fields(self) -> None:
        c = self._active_cipher()
        self._desc_lbl.setText(CIPHER_DESCRIPTIONS.get(c, ""))
        self._shift_edit.setEnabled(c == "caesar")
        self._key_edit.setEnabled(c in {"substitution", "vigenere"})

    def _refresh_stats(self, text: str, *, auto_detect: bool = True) -> None:
        ioc = compute_index_of_coincidence(text)
        hint = "English-like" if ioc >= 0.052 else ("Polyalphabetic / Flat" if ioc > 0.0 else "N/A")
        self._ioc_chip.setText(f"Index of Coincidence (IoC): {ioc:.4f} ({hint})")
        self._chart.set_frequencies(compute_letter_frequencies(text))
        if auto_detect:
            self._update_detection_chip(text)

    def _update_detection_chip(self, sample: str) -> None:
        res = detect_cipher(sample)
        if res.detected and res.cipher_name:
            extra = ""
            est_k = res.suggested_params.get("estimated_key_length")
            if isinstance(est_k, int) and est_k >= 2:
                extra = f" • est. key len ~{est_k}"
            elif "shift" in res.suggested_params and res.cipher_name == "caesar":
                extra = f" • shift {res.suggested_params['shift']}"
            self._detect_chip.setText(
                f"Detected: {cipher_label(res.cipher_name)} ({int(res.confidence * 100)}%){extra}"
            )
        else:
            self._detect_chip.setText("Heuristic Detector: Plaintext English or unknown cipher")

    def _encrypt(self) -> None:
        active = self._active_cipher()
        try:
            shift = int(self._shift_edit.text().strip() or "13") if active == "caesar" else 13
            cipher = create_cipher(
                active,
                shift=shift,
                key=self._key_edit.text().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            )
        except ValueError as exc:
            self._on_notify("Invalid Cipher Parameter", str(exc), "error")
            return
        enc = cipher.encrypt(self._plain.toPlainText().strip())
        self._cipher_out.setPlainText(enc)
        self._refresh_stats(enc, auto_detect=True)

    def _decrypt(self) -> None:
        active = self._active_cipher()
        try:
            shift = int(self._shift_edit.text().strip() or "13") if active == "caesar" else 13
            cipher = create_cipher(
                active,
                shift=shift,
                key=self._key_edit.text().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            )
        except ValueError as exc:
            self._on_notify("Invalid Cipher Parameter", str(exc), "error")
            return
        plain = cipher.decrypt(self._cipher_out.toPlainText().strip())
        self._plain.setPlainText(plain)
        self._refresh_stats(plain, auto_detect=True)

    def _swap(self) -> None:
        left = self._plain.toPlainText()
        right = self._cipher_out.toPlainText()
        self._plain.setPlainText(right)
        self._cipher_out.setPlainText(left)
        self._refresh_stats(left, auto_detect=True)

    def _auto_detect(self) -> None:
        sample = self._cipher_out.toPlainText().strip() or self._plain.toPlainText().strip()
        self._refresh_stats(sample, auto_detect=True)
