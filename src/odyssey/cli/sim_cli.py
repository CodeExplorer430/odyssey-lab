"""CLI entry point for `odyssey-sim` (sandboxed educational simulator)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from odyssey.constants import APP_NAME, APP_VERSION, DEFAULT_SANDBOX_DIR
from odyssey.crypto.registry import SUPPORTED_CIPHERS
from odyssey.logging_utils import safe_console_text
from odyssey.models import SimulationConfig, SimulationMode
from odyssey.safety.consent import request_educational_consent
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import (
    SandboxGuard,
    SandboxSecurityError,
    _is_forbidden_sandbox_root,
)
from odyssey.simulator.engine import OdysseySimulator


def build_parser() -> argparse.ArgumentParser:
    """Create argument parser for `odyssey-sim`."""
    parser = argparse.ArgumentParser(
        prog="odyssey-sim",
        description=(
            f"{APP_NAME} v{APP_VERSION} — Strictly sandboxed educational malware simulator "
            "(NTC PC7: Information Assurance and Security 1)."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {APP_VERSION}",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=Path(DEFAULT_SANDBOX_DIR),
        help=f"Isolated sandbox directory (default: {DEFAULT_SANDBOX_DIR}).",
    )
    parser.add_argument(
        "--init-sandbox",
        action="store_true",
        help="Initialize target directory with .odyssey_sandbox guard marker.",
    )
    parser.add_argument(
        "--seed-samples",
        action="store_true",
        help="Create benign educational sample files inside the sandbox before running.",
    )
    parser.add_argument(
        "--cipher",
        choices=SUPPORTED_CIPHERS,
        default="rot13",
        help="Classical cipher to apply (default: rot13).",
    )
    parser.add_argument(
        "--shift",
        type=int,
        default=13,
        help="Shift value for --cipher caesar (1-25, default: 13).",
    )
    parser.add_argument(
        "--key",
        type=str,
        default=None,
        help="Keyword for --cipher substitution or vigenere (default: ODYSSEY).",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Also process nested non-symlink subdirectories inside the sandbox.",
    )
    parser.add_argument(
        "--mode",
        choices=[m.value for m in SimulationMode],
        default=SimulationMode.NON_DESTRUCTIVE.value,
        help="Simulation mode: non-destructive (default) or reversible-replace (snapshot-backed).",
    )
    parser.add_argument(
        "--popups",
        action="store_true",
        help="Show Tkinter educational popup messages if a graphical display is available.",
    )
    parser.add_argument(
        "--max-popups",
        type=int,
        default=3,
        help="Maximum educational messages to display (default: 3).",
    )
    parser.add_argument(
        "--lock-seconds",
        type=float,
        default=0.5,
        help="Duration in seconds for temporary rename/lock simulation (default: 0.5).",
    )
    parser.add_argument(
        "--no-infect",
        action="store_true",
        help="Skip creating marker-injected educational duplicate files.",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Force headless CLI consent/message mode (no Tkinter windows).",
    )
    parser.add_argument(
        "--yes-sandbox-consent",
        action="store_true",
        help="Non-interactive educational consent acknowledgement for automated lab/CI runs.",
    )
    parser.add_argument(
        "--allow-non-vm",
        action="store_true",
        help="Allow running inside an isolated sandbox when no VM/container is detected.",
    )
    parser.add_argument(
        "--json",
        dest="output_json",
        action="store_true",
        help="Print structured JSON report to stdout.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Execute `odyssey-sim` CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    mode = SimulationMode(args.mode)
    target_dir: Path = args.target

    # Pre-validate sandbox target without mutating disk before consent & VM gates
    guard: SandboxGuard | None = None
    try:
        if target_dir.is_symlink():
            raise SandboxSecurityError(f"Sandbox root must not be a symlink: {target_dir}")
        resolved_target = target_dir.resolve()
        if _is_forbidden_sandbox_root(resolved_target):
            raise SandboxSecurityError(f"Refusing dangerous sandbox root: {resolved_target}")
        if not args.init_sandbox:
            existing_guard = SandboxGuard(target_dir, require_marker=True)
            guard = existing_guard
            resolved_target = existing_guard.root
    except SandboxSecurityError as exc:
        print(safe_console_text(f"[SAFETY BLOCK] {exc}"), file=sys.stderr)
        return 2

    if not args.yes_sandbox_consent:
        consented = request_educational_consent(
            target_dir=resolved_target,
            mode=mode,
            cipher_name=args.cipher,
            prefer_gui=not args.no_gui,
        )
        if not consented:
            print("Educational consent not granted. Exiting without changes.")
            return 1

    env_status = detect_virtual_environment()
    if not env_status.is_virtualized and not args.allow_non_vm:
        if args.yes_sandbox_consent:
            print(
                "[SAFETY BLOCK] Virtual environment not detected. Pass --allow-non-vm "
                "to explicitly confirm isolated sandbox execution.",
                file=sys.stderr,
            )
            return 2
        print(
            f"[WARN] Virtual machine/container not detected on {env_status.os_name}. "
            f"Sandbox confinement remains active at: {resolved_target}"
        )
        if sys.stdin is None:
            confirm = ""
        else:
            try:
                confirm = input("Type 'OVERRIDE' to proceed in this isolated sandbox: ").strip()
            except (EOFError, RuntimeError, KeyboardInterrupt):
                confirm = ""
        if confirm != "OVERRIDE":
            print("Safety confirmation cancelled. Exiting.")
            return 1

    if guard is None:
        try:
            guard = SandboxGuard.initialize(target_dir)
        except SandboxSecurityError as exc:
            print(safe_console_text(f"[SAFETY BLOCK] {exc}"), file=sys.stderr)
            return 2

    config = SimulationConfig(
        target_dir=guard.root,
        cipher_name=args.cipher,
        cipher_shift=args.shift,
        cipher_key=args.key,
        mode=mode,
        show_popups=bool(args.popups and not args.no_gui),
        max_popups=max(0, args.max_popups),
        lock_duration_seconds=max(0.0, args.lock_seconds),
        seed_samples=bool(args.seed_samples),
        require_consent=not args.yes_sandbox_consent,
        allow_non_vm=bool(args.allow_non_vm),
        infect_text_files=not args.no_infect,
        recursive=bool(args.recursive),
    )

    try:
        simulator = OdysseySimulator(config)
        report = simulator.run(guard)
    except (ValueError, SandboxSecurityError) as exc:
        print(safe_console_text(f"[ERROR] {exc}"), file=sys.stderr)
        return 2

    if args.output_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(safe_console_text(f"{APP_NAME} — Simulation Complete ({report.run_id})"))
        print(f"  Sandbox   : {report.target_dir}")
        print(f"  Mode      : {report.mode.value}")
        print(f"  Cipher    : {report.cipher_name.upper()} ({report.cipher_params})")
        print(f"  Discovered: {report.files_discovered}")
        print(f"  Encrypted : {report.files_encrypted}")
        print(f"  Infected  : {report.files_infected}")
        print(f"  Unlocked  : {report.files_locked_and_restored}")
        if report.snapshot_id:
            print(f"  Snapshot  : {report.snapshot_id} (SHA-256 verified backup)")
        print(f"  Duration  : {report.duration_seconds:.2f}s")
        for warn in report.warnings:
            print(safe_console_text(f"  [WARN] {warn}"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
