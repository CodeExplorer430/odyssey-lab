"""CLI entry point for `odyssey-av` (scanner, watcher, remediator, quarantine, GUI)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.antivirus.remediation import AntivirusRemediator
from odyssey.antivirus.scanner import AntivirusScanner
from odyssey.antivirus.watcher import SandboxWatcher, WatchEvent
from odyssey.constants import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_QUARANTINE_DIR,
    DEFAULT_SANDBOX_DIR,
)
from odyssey.documents.processor import get_document_capabilities
from odyssey.gui.palettes import THEME_ORDER
from odyssey.logging_utils import safe_console_text
from odyssey.models import ScanReport
from odyssey.reporting import (
    export_csv_report,
    export_html_report,
    export_json_report,
    export_markdown_report,
)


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


def _print_scan_summary(report: ScanReport) -> None:
    print(safe_console_text(f"{APP_NAME} — Antivirus Scan Report"))
    print("=" * 60)
    print(f"Scanned roots   : {', '.join(report.scanned_roots) or '(none)'}")
    print(f"Files scanned   : {report.files_scanned}")
    print(f"Encrypted found : {report.encrypted_files_found}")
    print(f"Infected found  : {report.infected_files_found}")
    print(f"Artifacts found : {report.artifacts_found}")
    print(f"Total findings  : {report.threats_detected}")
    print(f"Duration        : {report.duration_seconds:.2f}s")

    if report.document_types_scanned:
        print("\nDocument Types Scanned:")
        for ext, count in sorted(report.document_types_scanned.items()):
            print(f"  {ext}: {count}")

    if report.findings:
        print("\nFindings:")
        for idx, finding in enumerate(report.findings, 1):
            print(
                f"  {idx}. [{finding.severity.value}] {finding.finding_type}: "
                f"{finding.file_path} ({finding.description})"
            )
    else:
        print("\nNo threats detected. Target directory is clean.")


def _run_interactive(quarantine_dir: Path) -> int:
    if sys.stdin is None:
        print("[ERROR] Interactive CLI requires a terminal stdin.", file=sys.stderr)
        return 1
    caps = get_document_capabilities()
    scanner = AntivirusScanner(quarantine_dir=quarantine_dir)
    quarantine = QuarantineManager(quarantine_dir=quarantine_dir)
    remediator = AntivirusRemediator(quarantine=quarantine)
    target = Path(DEFAULT_SANDBOX_DIR)

    print(safe_console_text(f"{APP_NAME} v{APP_VERSION} — Interactive Antivirus CLI"))
    print(
        f"Document support: DOCX={caps.docx} PDF={caps.pdf} "
        f"XLSX={caps.xlsx} PPTX={caps.pptx} ODF/RTF/TXT=True"
    )

    while True:
        print("\nMenu:")
        print(f"  1. Scan directory ({target})")
        print("  2. Change target directory")
        print("  3. Recover & clean threats")
        print("  4. List quarantine")
        print("  5. Launch Workbench GUI")
        print("  6. Exit")
        try:
            choice = input("Select (1-6): ").strip()
        except (EOFError, RuntimeError, KeyboardInterrupt):
            return 0

        if choice == "1":
            _print_scan_summary(scanner.scan([target]))
        elif choice == "2":
            try:
                new_path = input("Enter directory path: ").strip()
            except (EOFError, RuntimeError, KeyboardInterrupt):
                return 0
            if new_path:
                target = Path(new_path)
        elif choice == "3":
            try:
                confirm = (
                    input(f"Recover & quarantine threats in '{target}'? [y/N]: ").strip().lower()
                )
            except (EOFError, RuntimeError, KeyboardInterrupt):
                return 0
            if confirm in {"y", "yes"}:
                rep = remediator.recover(target, quarantine_threats=True)
                print(json.dumps(rep.to_dict(), indent=2))
            else:
                print("Cancelled.")
        elif choice == "4":
            records = quarantine.list_records()
            if not records:
                print("Quarantine is empty.")
            for rec in records:
                print(f"  {rec.quarantine_id} | {rec.original_path} | {rec.reason}")
        elif choice == "5":
            return _launch_gui(target, quarantine_dir)
        elif choice == "6":
            return 0
        else:
            print("Invalid option.")


def _launch_gui(
    target: Path | None,
    quarantine_dir: Path | None,
    *,
    theme: str | None = None,
    reduce_motion: bool | None = None,
    backend: str = "auto",
) -> int:
    if backend in {"auto", "qt"}:
        try:
            from odyssey.qt_gui import launch_qt_workbench

            return launch_qt_workbench(
                initial_target=target,
                quarantine_dir=quarantine_dir,
                initial_theme=theme,
                reduce_motion=reduce_motion,
            )
        except Exception as exc:
            if backend == "qt":
                print(f"[WARN] Qt 6 GUI unavailable ({exc}); falling back to Tkinter/CLI.")

    try:
        from odyssey.gui.workbench import OdysseyWorkbenchGUI

        app = OdysseyWorkbenchGUI(
            initial_target=target,
            quarantine_dir=quarantine_dir,
            initial_theme=theme,
            reduce_motion=reduce_motion,
        )
        app.run()
        return 0
    except Exception as exc:
        print(f"[WARN] GUI unavailable ({exc}); falling back to interactive CLI.")
        return _run_interactive(quarantine_dir or Path(DEFAULT_QUARANTINE_DIR))


def _handle_watch(args: argparse.Namespace, quarantine_dir: Path) -> int:
    if not args.target.is_dir():
        print(f"[ERROR] Watch directory does not exist: {args.target}", file=sys.stderr)
        return 2
    watcher = SandboxWatcher(
        args.target,
        quarantine_dir=quarantine_dir,
        poll_interval=args.interval,
    )
    if not args.output_json:
        print(
            safe_console_text(
                f"{APP_NAME} — Watching '{args.target}' (interval={args.interval}s, Ctrl+C to stop)"
            )
        )

    def _emit(event: WatchEvent) -> None:
        if args.output_json:
            print(json.dumps(event.to_dict()), flush=True)
        else:
            tag = "ALERT" if event.threats_found > 0 else "INFO"
            print(
                safe_console_text(
                    f"[{event.timestamp}] [{tag}] {event.event_type.upper()} "
                    f"{event.file_path} — {event.summary}"
                ),
                flush=True,
            )

    try:
        watcher.watch(_emit, duration_seconds=args.duration)
    except KeyboardInterrupt:
        watcher.stop()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Execute `odyssey-av` CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    explicit_qdir: Path | None = args.quarantine_dir
    quarantine_dir: Path = explicit_qdir or Path(DEFAULT_QUARANTINE_DIR)

    if args.command is None:
        return _run_interactive(quarantine_dir)

    if args.command == "gui":
        return _launch_gui(
            args.target,
            explicit_qdir,
            theme=args.theme,
            reduce_motion=args.reduce_motion,
            backend=args.backend,
        )

    if args.command == "watch":
        return _handle_watch(args, quarantine_dir)

    if args.command == "scan":
        targets = args.target if args.target else [Path(DEFAULT_SANDBOX_DIR)]
        missing = [t for t in targets if not t.is_dir()]
        if missing:
            for m in missing:
                print(f"[ERROR] Scan target directory does not exist: {m}", file=sys.stderr)
            return 2
        scanner = AntivirusScanner(quarantine_dir=quarantine_dir)
        report = scanner.scan(targets)
        if args.report_json is not None:
            export_json_report(report, args.report_json)
        if args.report_csv is not None:
            export_csv_report(report, args.report_csv)
        if args.report_md is not None:
            export_markdown_report(report, args.report_md)
        if args.report_html is not None:
            export_html_report(report, args.report_html)
        if args.output_json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            _print_scan_summary(report)
        return 0

    if args.command == "recover":
        if not args.yes:
            if sys.stdin is None:
                reply = ""
            else:
                try:
                    reply = input(f"Recover & clean '{args.target}'? [y/N]: ").strip().lower()
                except (EOFError, RuntimeError, KeyboardInterrupt):
                    reply = ""
            if reply not in {"y", "yes"}:
                print("Cancelled.")
                return 1
        quarantine = QuarantineManager(quarantine_dir=quarantine_dir)
        remediator = AntivirusRemediator(quarantine=quarantine)
        rec_report = remediator.recover(
            args.target,
            restore_snapshot=not args.no_snapshot_restore,
            remove_artifacts=not args.keep_artifacts,
            quarantine_threats=bool(args.quarantine_threats),
        )
        if args.output_json:
            print(json.dumps(rec_report.to_dict(), indent=2))
        else:
            print(
                safe_console_text(
                    f"{APP_NAME} — Recovery Complete ({rec_report.duration_seconds:.2f}s)"
                )
            )
            print(f"  Snapshot restored : {rec_report.snapshot_files_restored}")
            print(f"  Files decrypted   : {rec_report.files_decrypted}")
            print(f"  Files disinfected : {rec_report.files_disinfected}")
            print(f"  Locked restored   : {rec_report.locked_files_restored}")
            print(f"  Artifacts removed : {rec_report.artifacts_removed}")
            print(f"  Quarantined       : {rec_report.files_quarantined}")
            for err in rec_report.errors:
                print(f"  [ERROR] {err}", file=sys.stderr)
        return 0 if not rec_report.errors else 1

    if args.command == "quarantine":
        quarantine = QuarantineManager(quarantine_dir=quarantine_dir)
        if args.quarantine_action == "list":
            records = quarantine.list_records()
            if args.output_json:
                print(json.dumps([r.to_dict() for r in records], indent=2))
            elif not records:
                print("Quarantine is empty.")
            else:
                for rec in records:
                    print(f"{rec.quarantine_id} | {rec.file_size}B | {rec.original_path}")
            return 0
        if args.quarantine_action == "restore":
            try:
                restored = quarantine.restore_item(
                    args.quarantine_id,
                    destination=args.destination,
                    overwrite=bool(args.overwrite),
                )
                print(f"Restored to: {restored}")
                return 0
            except (KeyError, FileNotFoundError, FileExistsError, ValueError) as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                return 1
        if args.quarantine_action == "purge":
            if args.purge_all:
                count = quarantine.purge_all()
                print(f"Purged {count} quarantined item(s).")
                return 0
            if not args.quarantine_id:
                print("[ERROR] Specify a quarantine_id or --all.", file=sys.stderr)
                return 2
            try:
                quarantine.purge_item(args.quarantine_id)
                print(f"Purged {args.quarantine_id}.")
                return 0
            except (KeyError, ValueError, OSError) as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
