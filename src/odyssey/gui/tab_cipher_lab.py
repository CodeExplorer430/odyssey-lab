"""Cipher Lab & Cryptanalysis Playground using SafeDropdown and ThemedText."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from odyssey.constants import DEFAULT_SUBSTITUTION_KEYWORD
from odyssey.crypto import (
    SUPPORTED_CIPHERS,
    compute_index_of_coincidence,
    compute_letter_frequencies,
    create_cipher,
    detect_cipher,
)
from odyssey.gui.animations import MotionManager
from odyssey.gui.controls import PopupRegistry, SafeDropdown, ThemedText
from odyssey.gui.friendly_labels import CIPHER_DESCRIPTIONS, cipher_label
from odyssey.gui.theme import ThemePalette
from odyssey.gui.widgets import FrequencyChartCanvas

_DEMO_PLAINTEXT = (
    "Sing to me of the man, Muse, the man of twists and turns driven time and again "
    "off course once he had plundered the hallowed heights of Troy. "
    "Odyssey Security Lab demonstrates classical ciphers and frequency cryptanalysis."
)


class CipherLabTab(ttk.Frame):
    """Interactive classical cipher workbench with live A-Z frequency chart and IoC."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        motion: MotionManager,
        registry: PopupRegistry,
        on_notify: Callable[[str, str, str], None],
    ) -> None:
        super().__init__(parent, padding=12)
        self._on_notify = on_notify
        self._shift_var = tk.StringVar(value="7")
        self._key_var = tk.StringVar(value=DEFAULT_SUBSTITUTION_KEYWORD)
        self._desc_var = tk.StringVar(value=CIPHER_DESCRIPTIONS["vigenere"])
        self._ioc_var = tk.StringVar(value="Index of Coincidence (IoC): —")
        self._detect_var = tk.StringVar(value="Heuristic Detector: Ready")

        # Row 1: Cipher & Parameters
        ctrl = ttk.Frame(self)
        ctrl.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(ctrl, text="Cipher:").pack(side=tk.LEFT)
        self._cipher_dd = SafeDropdown(
            ctrl,
            options=[(c, cipher_label(c)) for c in SUPPORTED_CIPHERS],
            initial="vigenere",
            palette=palette,
            registry=registry,
            on_change=self._on_cipher_change,
            width=26,
        )
        self._cipher_dd.pack(side=tk.LEFT, padx=(6, 12))
        ttk.Label(ctrl, text="Shift:").pack(side=tk.LEFT)
        self._shift_entry = ttk.Entry(ctrl, textvariable=self._shift_var, width=5)
        self._shift_entry.pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(ctrl, text="Key:").pack(side=tk.LEFT)
        self._key_entry = ttk.Entry(ctrl, textvariable=self._key_var, width=16)
        self._key_entry.pack(side=tk.LEFT, padx=(4, 0))

        ttk.Label(self, textvariable=self._desc_var, style="BgMuted.TLabel").pack(
            anchor=tk.W, pady=(0, 6)
        )

        # Row 2: Actions (never clips even at 980px width or 140% font scale)
        actions = ttk.Frame(self)
        actions.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(actions, text="Encrypt ->", style="Accent.TButton", command=self._encrypt).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(actions, text="<- Decrypt", command=self._decrypt).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(actions, text="Auto-Detect Cipher", command=self._auto_detect).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(actions, text="Swap Panes", command=self._swap).pack(side=tk.LEFT)

        # Side-by-side ThemedText panes (eliminates white native scrollbars!)
        editors = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        editors.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        left = ttk.Labelframe(editors, text="Plaintext", padding=6)
        editors.add(left, weight=1)
        self._input_text = ThemedText(left, palette=palette, height=9, monospace=True)
        self._input_text.pack(fill=tk.BOTH, expand=True)
        self._input_text.set_content(_DEMO_PLAINTEXT)

        right = ttk.Labelframe(editors, text="Ciphertext", padding=6)
        editors.add(right, weight=1)
        self._output_text = ThemedText(right, palette=palette, height=9, monospace=True)
        self._output_text.pack(fill=tk.BOTH, expand=True)

        # Cryptanalysis metrics & animated frequency chart
        analysis = ttk.Labelframe(self, text="Frequency Analysis & Index of Coincidence", padding=8)
        analysis.pack(fill=tk.BOTH, expand=False)

        metrics_row = ttk.Frame(analysis)
        metrics_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(metrics_row, textvariable=self._ioc_var, style="Section.TLabel").pack(
            side=tk.LEFT
        )
        ttk.Label(metrics_row, textvariable=self._detect_var).pack(side=tk.RIGHT)

        self._chart = FrequencyChartCanvas(analysis, palette=palette, motion=motion)
        self._chart.pack(fill=tk.X, expand=True)

        self._sync_fields()
        self.apply_theme(palette, 1.0)
        self._encrypt()

    def apply_theme(self, palette: ThemePalette, font_scale: float) -> None:
        self._cipher_dd.apply_palette(palette, font_scale)
        self._input_text.apply_palette(palette, font_scale)
        self._output_text.apply_palette(palette, font_scale)
        self._chart.apply_palette(palette, font_scale)

    def _on_cipher_change(self, cipher: str) -> None:
        self._desc_var.set(CIPHER_DESCRIPTIONS.get(cipher, ""))
        self._sync_fields()

    def _sync_fields(self) -> None:
        cipher = self._cipher_dd.value
        self._shift_entry.config(state=tk.NORMAL if cipher == "caesar" else tk.DISABLED)
        self._key_entry.config(
            state=tk.NORMAL if cipher in {"substitution", "vigenere"} else tk.DISABLED
        )

    def _refresh_analysis(self, text: str) -> None:
        ioc = compute_index_of_coincidence(text)
        hint = "English-like" if ioc >= 0.052 else ("Polyalphabetic / Flat" if ioc > 0.0 else "N/A")
        self._ioc_var.set(f"Index of Coincidence (IoC): {ioc:.4f} ({hint})")
        self._chart.update_frequencies(compute_letter_frequencies(text))
        res = detect_cipher(text)
        if res.detected and res.cipher_name:
            pretty = cipher_label(res.cipher_name)
            extra = ""
            if "estimated_key_length" in res.suggested_params:
                extra = f" • est. key len ~{res.suggested_params['estimated_key_length']}"
            elif "shift" in res.suggested_params and res.cipher_name == "caesar":
                extra = f" • shift {res.suggested_params['shift']}"
            self._detect_var.set(f"Detected: {pretty} ({int(res.confidence * 100)}%){extra}")
        else:
            self._detect_var.set("Heuristic: Plaintext / Unknown")

    def _encrypt(self) -> None:
        active = self._cipher_dd.value
        try:
            shift = int(self._shift_var.get().strip() or "13") if active == "caesar" else 13
            cipher = create_cipher(
                active,
                shift=shift,
                key=self._key_var.get().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            )
        except ValueError as exc:
            self._on_notify("Invalid Cipher Setting", str(exc), "error")
            return
        plain = self._input_text.get_content()
        enc = cipher.encrypt(plain)
        self._output_text.set_content(enc)
        self._refresh_analysis(enc)

    def _decrypt(self) -> None:
        active = self._cipher_dd.value
        try:
            shift = int(self._shift_var.get().strip() or "13") if active == "caesar" else 13
            cipher = create_cipher(
                active,
                shift=shift,
                key=self._key_var.get().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            )
        except ValueError as exc:
            self._on_notify("Invalid Cipher Setting", str(exc), "error")
            return
        ct = self._output_text.get_content()
        plain = cipher.decrypt(ct)
        self._input_text.set_content(plain)
        self._refresh_analysis(plain)

    def _swap(self) -> None:
        left = self._input_text.get_content()
        right = self._output_text.get_content()
        self._input_text.set_content(right)
        self._output_text.set_content(left)
        self._refresh_analysis(left)

    def _auto_detect(self) -> None:
        sample = self._output_text.get_content() or self._input_text.get_content()
        self._refresh_analysis(sample)

    def load_ciphertext(self, ciphertext: str, source_name: str = "") -> None:
        """Load ciphertext from Scanner & Monitor and run live IoC cryptanalysis."""
        self._output_text.set_content(ciphertext)
        self._input_text.set_content("")
        self._refresh_analysis(ciphertext)
        if source_name:
            self._on_notify("Loaded Ciphertext", f"Inspecting {source_name} in Cipher Lab.", "info")
