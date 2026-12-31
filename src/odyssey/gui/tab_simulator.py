"""Simulator Studio view using focus-safe controls and ReadableDataViewer."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk

from odyssey.constants import APP_NAME, DEFAULT_SUBSTITUTION_KEYWORD, EDUCATIONAL_MESSAGES
from odyssey.crypto.registry import SUPPORTED_CIPHERS, create_cipher
from odyssey.gui.controls import PopupRegistry, SafeDropdown, SegmentedControl
from odyssey.gui.friendly_labels import CIPHER_DESCRIPTIONS, cipher_label
from odyssey.gui.report_viewer import ReadableDataViewer
from odyssey.gui.theme import ThemePalette
from odyssey.models import EnvironmentStatus, SimulationConfig, SimulationMode, SimulationReport
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError
from odyssey.simulator.artifacts import seed_sample_files


class SimulatorTab(ttk.Frame):
    """Sandboxed educational simulator controls with human-readable output."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        palette: ThemePalette,
        registry: PopupRegistry,
        default_cipher: str,
        default_mode: str,
        default_recursive: bool,
        default_view_mode: str,
        get_target: Callable[[], Path],
        on_run_simulation: Callable[[SimulationConfig, bool], None],
        on_notify: Callable[[str, str, str], None],
        on_sandbox_initialized: Callable[[], None] | None = None,
        confirm_non_vm: Callable[[EnvironmentStatus], bool] | None = None,
    ) -> None:
        super().__init__(parent, padding=12)
        self._get_target = get_target
        self._on_run = on_run_simulation
        self._on_notify = on_notify
        self._on_sandbox_initialized = on_sandbox_initialized
        self._confirm_non_vm = confirm_non_vm
        self._cached_env: EnvironmentStatus | None = None

        self._shift_var = tk.StringVar(value="7")
        self._key_var = tk.StringVar(value=DEFAULT_SUBSTITUTION_KEYWORD)
        self._seed_var = tk.BooleanVar(value=True)
        self._recursive_var = tk.BooleanVar(value=default_recursive)
        self._infect_var = tk.BooleanVar(value=True)
        self._popup_var = tk.BooleanVar(value=False)
        self._consent_var = tk.BooleanVar(value=False)
        self._cipher_desc_var = tk.StringVar(
            value=CIPHER_DESCRIPTIONS.get(default_cipher, CIPHER_DESCRIPTIONS["rot13"])
        )
        self._validation_var = tk.StringVar(value="")

        # Configuration Section
        form = ttk.Labelframe(self, text="Simulation Setup", padding=12)
        form.pack(fill=tk.X, pady=(0, 10))

        row1 = ttk.Frame(form)
        row1.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row1, text="Cipher:").pack(side=tk.LEFT)
        self._cipher_dd = SafeDropdown(
            row1,
            options=[(c, cipher_label(c)) for c in SUPPORTED_CIPHERS],
            initial=default_cipher,
            palette=palette,
            registry=registry,
            on_change=self._on_cipher_change,
            width=26,
        )
        self._cipher_dd.pack(side=tk.LEFT, padx=(6, 14))

        ttk.Label(row1, text="Shift (1-25):").pack(side=tk.LEFT)
        self._shift_entry = ttk.Entry(row1, textvariable=self._shift_var, width=5)
        self._shift_entry.pack(side=tk.LEFT, padx=(6, 14))
        self._shift_var.trace_add("write", lambda *_a: self._validate_inline())

        ttk.Label(row1, text="Keyword:").pack(side=tk.LEFT)
        self._key_entry = ttk.Entry(row1, textvariable=self._key_var, width=18)
        self._key_entry.pack(side=tk.LEFT, padx=(6, 0))
        self._key_var.trace_add("write", lambda *_a: self._validate_inline())

        ttk.Label(form, textvariable=self._cipher_desc_var, style="BgMuted.TLabel").pack(
            anchor=tk.W, pady=(0, 8)
        )

        # Inline Mode Selector (zero floating popup — eliminates Wayland Combobox bug!)
        mode_row = ttk.Frame(form)
        mode_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(mode_row, text="Safety Mode:").pack(side=tk.LEFT, padx=(0, 8))
        self._mode_seg = SegmentedControl(
            mode_row,
            options=[
                ("non-destructive", "Non-Destructive Copy (Safe)"),
                ("reversible-replace", "Reversible Replace (Auto-Snapshot)"),
            ],
            initial=default_mode,
            palette=palette,
        )
        self._mode_seg.pack(side=tk.LEFT)

        opts_row = ttk.Frame(form)
        opts_row.pack(fill=tk.X, pady=(4, 6))
        ttk.Checkbutton(opts_row, text="Seed sample files if empty", variable=self._seed_var).pack(
            side=tk.LEFT, padx=(0, 14)
        )
        ttk.Checkbutton(
            opts_row, text="Create marker-tagged copies", variable=self._infect_var
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            opts_row, text="Include nested subfolders", variable=self._recursive_var
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(opts_row, text="Preview educational popup", variable=self._popup_var).pack(
            side=tk.LEFT
        )

        ttk.Checkbutton(
            form,
            text=(
                "I confirm this simulation is for authorized academic study inside "
                "the selected isolated sandbox directory."
            ),
            variable=self._consent_var,
        ).pack(anchor=tk.W, pady=(4, 2))

        self._val_label = ttk.Label(form, textvariable=self._validation_var)
        self._val_label.pack(anchor=tk.W)

        actions = ttk.Frame(self)
        actions.pack(fill=tk.X, pady=(0, 10))
        self._init_btn = ttk.Button(
            actions, text="Initialize & Seed Sandbox", command=self._init_sandbox_only
        )
        self._init_btn.pack(side=tk.LEFT, padx=(0, 8))
        self.run_btn = ttk.Button(
            actions,
            text="Run Simulation",
            style="Accent.TButton",
            command=self._trigger_run,
        )
        self.run_btn.pack(side=tk.LEFT)

        # Readable Simulation Output Viewer
        self._viewer = ReadableDataViewer(
            self,
            palette=palette,
            initial_mode=default_view_mode,
            empty_message=(
                "Ready to simulate.\n\n"
                "Choose a classical cipher and safety mode above, check the consent box, "
                "and click 'Run Simulation'. Original files stay untouched in Non-Destructive "
                "mode or are backed up with SHA-256 verification in Reversible Replace mode."
            ),
            on_copy=lambda msg: self._on_notify("Copied", msg, "info"),
        )
        self._viewer.pack(fill=tk.BOTH, expand=True)

        self._sync_param_fields()
        self.apply_theme(palette, 1.0)

    def set_defaults(self, *, cipher: str, mode: str, recursive: bool, view_mode: str) -> None:
        self._cipher_dd.set_value(cipher, notify=False)
        self._mode_seg.set_value(mode, notify=False)
        self._recursive_var.set(recursive)
        self._viewer.set_mode(view_mode)
        self._sync_param_fields()

    def apply_theme(self, palette: ThemePalette, font_scale: float) -> None:
        self._cipher_dd.apply_palette(palette, font_scale)
        self._mode_seg.apply_palette(palette, font_scale)
        self._viewer.apply_palette(palette, font_scale)
        self._val_label.configure(foreground=palette.high)

    def set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.run_btn.config(state=state)
        self._init_btn.config(state=state)

    def _on_cipher_change(self, cipher: str) -> None:
        self._cipher_desc_var.set(CIPHER_DESCRIPTIONS.get(cipher, ""))
        self._sync_param_fields()
        self._validate_inline()

    def _sync_param_fields(self) -> None:
        cipher = self._cipher_dd.value
        self._cipher_desc_var.set(CIPHER_DESCRIPTIONS.get(cipher, ""))
        self._shift_entry.config(state=tk.NORMAL if cipher == "caesar" else tk.DISABLED)
        self._key_entry.config(
            state=tk.NORMAL if cipher in {"substitution", "vigenere"} else tk.DISABLED
        )
        self._validate_inline()

    def _validate_inline(self) -> bool:
        cipher = self._cipher_dd.value
        if cipher == "caesar":
            raw = self._shift_var.get().strip()
            if not (raw.isascii() and raw.isdigit()) or not (1 <= int(raw) <= 25):
                self._validation_var.set("Caesar shift must be a whole number from 1 to 25.")
                return False
        if cipher in {"substitution", "vigenere"}:
            letters = [ch for ch in self._key_var.get().upper() if "A" <= ch <= "Z"]
            if cipher == "vigenere" and len(letters) < 2:
                self._validation_var.set("Vigenere keyword needs at least 2 ASCII letters.")
                return False
            if cipher == "substitution" and not letters:
                self._validation_var.set("Substitution keyword needs at least 1 ASCII letter.")
                return False
        self._validation_var.set("")
        return True

    def _init_sandbox_only(self) -> None:
        target = self._get_target()
        try:
            guard = SandboxGuard.initialize(target)
            created = seed_sample_files(guard)
            if self._on_sandbox_initialized is not None:
                self._on_sandbox_initialized()
            self._on_notify(
                "Sandbox Ready",
                f"Initialized {guard.root.name} ({len(created)} sample file(s) added).",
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
        return bool(
            messagebox.askyesno(
                "Host Machine Safety Warning",
                "No virtual machine or sandbox hypervisor was detected on this host.\n\n"
                f"Target sandbox: {self._get_target()}\n"
                "Proceed only if this is a dedicated academic test folder?",
            )
        )

    def _trigger_run(self) -> None:
        if not self._consent_var.get():
            self._on_notify(
                "Consent Required",
                "Check the educational consent confirmation box before running.",
                "warning",
            )
            return
        if not self._validate_inline():
            return
        if not self._confirm_environment():
            self._on_notify(
                "Simulation Cancelled", "Aborted outside a detected virtual machine.", "info"
            )
            return

        cipher = self._cipher_dd.value
        shift = int(self._shift_var.get().strip()) if cipher == "caesar" else 13
        config = SimulationConfig(
            target_dir=self._get_target(),
            cipher_name=cipher,
            cipher_shift=shift,
            cipher_key=self._key_var.get().strip() or DEFAULT_SUBSTITUTION_KEYWORD,
            mode=SimulationMode(self._mode_seg.value),
            show_popups=False,
            lock_duration_seconds=0.35,
            seed_samples=bool(self._seed_var.get()),
            require_consent=False,
            allow_non_vm=True,
            infect_text_files=bool(self._infect_var.get()),
            recursive=bool(self._recursive_var.get()),
        )
        self._on_run(config, True)

    def display_report(self, report: SimulationReport) -> None:
        self._viewer.set_data(report.to_dict(), title="Simulation Run Summary")
        if self._popup_var.get():
            cipher = create_cipher(
                report.cipher_name,
                shift=int(report.cipher_params.get("shift", 13)),
                key=str(report.cipher_params.get("key") or DEFAULT_SUBSTITUTION_KEYWORD),
            )
            plain = EDUCATIONAL_MESSAGES[0]
            enc = cipher.encrypt(plain)
            messagebox.showinfo(
                f"{APP_NAME} — Educational Popup Preview",
                f"Cipher ({report.cipher_name.upper()}):\n{enc}\n\n"
                f"Decrypted Plaintext:\n{plain}\n\nMode: {report.mode.value}",
            )
