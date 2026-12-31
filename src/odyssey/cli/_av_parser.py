"""Argument parser construction for the `odyssey-av` CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

from odyssey.constants import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_QUARANTINE_DIR,
    DEFAULT_SANDBOX_DIR,
)
from odyssey.gui.palettes import THEME_ORDER


def build_parser() -> argparse.ArgumentParser:
    """Create argument parser for `odyssey-av`."""
    parser = argparse.ArgumentParser(
        prog="odyssey-av",
        description=f"{APP_NAME} v{APP_VERSION} — Cross-platform Antivirus & Forensic Recovery.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {APP_VERSION}",
    )
    parser.add_argument(
        "--quarantine-dir",
        type=Path,
        default=None,
        help=f"Quarantine directory (default: {DEFAULT_QUARANTINE_DIR}).",
    )
    sub = parser.add_subparsers(dest="command")

    # scan
    p_scan = sub.add_parser("scan", help="Scan one or more directories for Odyssey threats.")
    p_scan.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_scan.add_argument(
        "--target",
        type=Path,
        action="append",
        help=f"Directory to scan (repeatable; default: {DEFAULT_SANDBOX_DIR}).",
    )
    p_scan.add_argument("--json", dest="output_json", action="store_true", help="Output JSON.")
    p_scan.add_argument("--report-json", type=Path, default=None, help="Write JSON report file.")
    p_scan.add_argument("--report-csv", type=Path, default=None, help="Write CSV report file.")
    p_scan.add_argument("--report-md", type=Path, default=None, help="Write Markdown report file.")
    p_scan.add_argument("--report-html", type=Path, default=None, help="Write HTML report file.")

    # watch
    p_watch = sub.add_parser("watch", help="Monitor a sandbox directory in real time.")
    p_watch.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_watch.add_argument(
        "--target",
        type=Path,
        default=Path(DEFAULT_SANDBOX_DIR),
        help=f"Directory to monitor (default: {DEFAULT_SANDBOX_DIR}).",
    )
    p_watch.add_argument(
        "--interval",
        type=float,
        default=0.75,
        help="Polling interval in seconds (min 0.25, default: 0.75).",
    )
    p_watch.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Optional monitoring duration in seconds before exiting.",
    )
    p_watch.add_argument("--json", dest="output_json", action="store_true", help="Emit JSON lines.")

    # recover
    p_rec = sub.add_parser("recover", help="Decrypt, disinfect, restore snapshots, and clean.")
    p_rec.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_rec.add_argument(
        "--target",
        type=Path,
        default=Path(DEFAULT_SANDBOX_DIR),
        help=f"Target directory to recover (default: {DEFAULT_SANDBOX_DIR}).",
    )
    p_rec.add_argument(
        "--quarantine-threats",
        action="store_true",
        help="Move encrypted/infected artifacts to quarantine instead of deleting them.",
    )
    p_rec.add_argument(
        "--no-snapshot-restore",
        action="store_true",
        help="Skip restoring original files from sandbox snapshot.",
    )
    p_rec.add_argument(
        "--keep-artifacts",
        action="store_true",
        help="Keep Odyssey manifests/markers/logs for forensic study.",
    )
    p_rec.add_argument("--yes", action="store_true", help="Skip interactive confirmation.")
    p_rec.add_argument("--json", dest="output_json", action="store_true", help="Output JSON.")

    # quarantine
    p_quar = sub.add_parser("quarantine", help="Inspect, restore, or purge quarantined items.")
    p_quar.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    q_sub = p_quar.add_subparsers(dest="quarantine_action", required=True)
    p_qlist = q_sub.add_parser("list", help="List quarantined files.")
    p_qlist.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_qlist.add_argument("--json", dest="output_json", action="store_true")

    p_qrest = q_sub.add_parser("restore", help="Restore a quarantined item by ID.")
    p_qrest.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_qrest.add_argument("quarantine_id", type=str)
    p_qrest.add_argument("--destination", type=Path, default=None)
    p_qrest.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing file at the restore destination.",
    )

    p_qpurge = q_sub.add_parser("purge", help="Delete one quarantined item or --all.")
    p_qpurge.add_argument(
        "--quarantine-dir", type=Path, default=argparse.SUPPRESS, help="Override quarantine."
    )
    p_qpurge.add_argument("quarantine_id", nargs="?", default=None)
    p_qpurge.add_argument("--all", dest="purge_all", action="store_true")

    # gui
    p_gui = sub.add_parser("gui", help="Launch the Odyssey Security Lab desktop UI.")
    p_gui.add_argument("--target", type=Path, default=None)
    p_gui.add_argument("--quarantine-dir", type=Path, default=argparse.SUPPRESS)
    p_gui.add_argument("--theme", choices=THEME_ORDER, default=None)
    p_gui.add_argument("--reduce-motion", action="store_true", default=None)
    p_gui.add_argument(
        "--backend",
        choices=("auto", "qt", "tk"),
        default="auto",
        help="GUI toolkit backend (default: auto prefers Qt 6, falls back to Tkinter).",
    )

    return parser
