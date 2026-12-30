"""Unified desktop launcher CLI for `odyssey-lab` (and `python -m odyssey`)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from odyssey.cli.av_cli import _launch_gui
from odyssey.constants import APP_NAME, APP_VERSION
from odyssey.gui.palettes import THEME_ORDER


def build_parser() -> argparse.ArgumentParser:
    """Create argument parser for `odyssey-lab` Workbench launcher."""
    parser = argparse.ArgumentParser(
        prog="odyssey-lab",
        description=f"{APP_NAME} v{APP_VERSION} — Unified Cybersecurity Workbench.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {APP_VERSION}",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=None,
        help="Override saved sandbox directory for this session.",
    )
    parser.add_argument(
        "--quarantine-dir",
        type=Path,
        default=None,
        help="Override saved quarantine directory for this session.",
    )
    parser.add_argument(
        "--theme",
        choices=THEME_ORDER,
        default=None,
        help="Override saved visual theme for this session.",
    )
    parser.add_argument(
        "--reduce-motion",
        action="store_true",
        default=None,
        help="Disable smooth animations for accessibility / reduced motion.",
    )
    parser.add_argument(
        "--backend",
        choices=("auto", "qt", "tk"),
        default="auto",
        help="GUI toolkit backend (default: auto prefers Qt 6, falls back to Tkinter).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Launch the Odyssey Security Lab Dashboard (Qt 6 -> Tkinter -> CLI fallback)."""
    args = build_parser().parse_args(argv)
    return _launch_gui(
        args.target,
        args.quarantine_dir,
        theme=args.theme,
        reduce_motion=args.reduce_motion,
        backend=args.backend,
    )


if __name__ == "__main__":
    raise SystemExit(main())
