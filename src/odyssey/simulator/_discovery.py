"""Sandbox discovery, manifest loading, and popup display helpers for OdysseySimulator."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from odyssey.constants import (
    APP_NAME,
    ARTIFACT_FILENAMES,
    EDUCATIONAL_MESSAGES,
    ENCRYPTED_SUFFIX,
    INFECTED_SUFFIX,
    LOCKED_PREFIX,
    RECOVERED_SUFFIX,
    SANDBOX_MARKER_FILE,
    SNAPSHOT_DIR_NAME,
    SUPPORTED_EXTENSIONS,
)
from odyssey.crypto.base import Cipher
from odyssey.logging_utils import EventLogger
from odyssey.models import SimulationConfig, SimulationReport
from odyssey.safety.sandbox import SandboxGuard


def is_generated_name(name: str) -> bool:
    """Return True if a filename belongs to a prior Odyssey artifact or hidden entry."""
    return (
        name.startswith(".")
        or name.startswith(LOCKED_PREFIX)
        or name in ARTIFACT_FILENAMES
        or ENCRYPTED_SUFFIX in name
        or INFECTED_SUFFIX in name
        or RECOVERED_SUFFIX in name
    )


def discover_target_files(
    guard: SandboxGuard,
    *,
    recursive: bool,
    logger: EventLogger,
) -> list[Path]:
    """Find eligible non-symlink user files inside the verified sandbox."""
    targets: list[Path] = []
    if not recursive:
        for entry in sorted(guard.root.iterdir()):
            if entry.name in {SANDBOX_MARKER_FILE, SNAPSHOT_DIR_NAME}:
                continue
            if entry.is_symlink():
                logger.log(f"Skipping symlink for safety: {entry.name}", "WARNING")
                continue
            if not entry.is_file() or is_generated_name(entry.name):
                continue
            if entry.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            targets.append(guard.assert_confined(entry))
        return targets

    for dirpath, dirnames, filenames in os.walk(guard.root):
        current = Path(dirpath)
        safe_dirs: list[str] = []
        for dname in sorted(dirnames):
            child_dir = current / dname
            if dname == SNAPSHOT_DIR_NAME or dname.startswith("."):
                continue
            if child_dir.is_symlink():
                logger.log(f"Skipping symlink dir for safety: {dname}", "WARNING")
                continue
            guard.assert_confined(child_dir)
            safe_dirs.append(dname)
        dirnames[:] = safe_dirs

        for fname in sorted(filenames):
            if fname == SANDBOX_MARKER_FILE or is_generated_name(fname):
                continue
            fpath = current / fname
            if fpath.is_symlink():
                logger.log(f"Skipping symlink for safety: {fname}", "WARNING")
                continue
            if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            targets.append(guard.assert_confined(fpath))
    return targets


def load_confined_manifest(guard: SandboxGuard, manifest_path: Path) -> dict[str, Any]:
    """Load an existing sandbox manifest keeping only confined, still-existing entries."""
    if not manifest_path.is_file():
        return {}
    try:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(existing, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for k, v in existing.items():
        if not isinstance(k, str):
            continue
        rel = Path(k)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        candidate = (guard.root / rel).resolve()
        if candidate.is_relative_to(guard.root) and candidate.is_file():
            cleaned[k] = v
    return cleaned


def display_educational_messages(
    config: SimulationConfig,
    cipher: Cipher,
    report: SimulationReport,
    logger: EventLogger,
) -> None:
    """Display bounded educational popup loop (or headless console messages)."""
    count = max(0, min(config.max_popups, len(EDUCATIONAL_MESSAGES)))
    messages = EDUCATIONAL_MESSAGES[:count]
    if not messages:
        return

    can_tk = config.show_popups and not (
        sys.platform.startswith("linux")
        and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    )
    if can_tk:
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            try:
                for idx, plain in enumerate(messages, 1):
                    enc = cipher.encrypt(plain)
                    body = (
                        f"{APP_NAME} — Educational Message {idx}/{len(messages)}\n\n"
                        f"Cipher ({cipher.name.upper()}):\n{enc}\n\n"
                        f"Decrypted:\n{plain}\n\n"
                        f"Mode: {config.mode.value}"
                    )
                    messagebox.showinfo(f"{APP_NAME} ({idx}/{len(messages)})", body)
                    report.messages_displayed += 1
            finally:
                root.destroy()
            return
        except Exception as exc:
            logger.log(f"GUI popup fallback to log: {exc}", "WARNING")

    for idx, plain in enumerate(messages, 1):
        enc = cipher.encrypt(plain)
        logger.log(
            f"Educational Message {idx}/{len(messages)} [{cipher.name}]: {enc[:60]} -> {plain}",
            "INFO",
        )
        report.messages_displayed += 1
