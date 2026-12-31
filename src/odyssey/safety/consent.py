"""Educational consent verification gate with GUI and headless CLI support."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from odyssey.constants import APP_NAME, COURSE_NAME, INSTITUTION
from odyssey.models import SimulationMode


def _can_use_gui() -> bool:
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        return False
    return True


def _build_consent_text(target_dir: Path, mode: SimulationMode, cipher_name: str) -> str:
    mode_note = (
        "Non-destructive mode: original files stay untouched; encrypted/infected copies created."
        if mode == SimulationMode.NON_DESTRUCTIVE
        else "Reversible replace mode: automatic SHA-256 snapshot created before replacing files."
    )
    return (
        f"{APP_NAME} — Educational Consent\n"
        f"{INSTITUTION} | {COURSE_NAME}\n"
        f"{'=' * 56}\n"
        f"Target Sandbox : {target_dir}\n"
        f"Cipher         : {cipher_name.upper()}\n"
        f"Mode           : {mode.value}\n"
        f"Behavior       : {mode_note}\n\n"
        "Confirm:\n"
        "  [1] Strictly for academic / authorized lab use.\n"
        "  [2] Operating inside a sandboxed/VM environment.\n"
        "  [3] Will not misuse or distribute outside academic study.\n"
    )


def request_educational_consent(
    *,
    target_dir: Path,
    mode: SimulationMode,
    cipher_name: str,
    prefer_gui: bool = False,
) -> bool:
    """Prompt the user for explicit educational consent via GUI or CLI."""
    message = _build_consent_text(target_dir, mode, cipher_name)

    if prefer_gui and _can_use_gui():
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            try:
                return bool(messagebox.askyesno(f"{APP_NAME} — Consent", message))
            finally:
                root.destroy()
        except Exception as exc:
            print(f"[INFO] GUI consent dialog unavailable ({exc}); using CLI prompt.")

    print(message)
    if sys.stdin is None:
        return False
    try:
        reply = input("Type 'CONSENT' to proceed (anything else cancels): ").strip().upper()
    except (EOFError, RuntimeError, KeyboardInterrupt):
        return False
    return reply == "CONSENT"
