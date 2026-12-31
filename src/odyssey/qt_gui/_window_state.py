"""Preference persistence, view-sync, and worker-completion helpers for OdysseyQtWindow."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from odyssey.antivirus.watcher import WatchEvent
from odyssey.config import UserPreferences, save_preferences
from odyssey.models import RecoveryReport, ScanReport, SimulationReport

if TYPE_CHECKING:
    from odyssey.qt_gui.window import OdysseyQtWindow


def refresh_recent_combo(win: OdysseyQtWindow) -> None:
    """Sync the TopBar recent-sandboxes dropdown from user preferences."""
    paths = list(dict.fromkeys([win._prefs.preferred_sandbox_dir, *win._prefs.recent_sandbox_dirs]))
    win.top_bar.set_recent_paths(paths)


def record_sandbox_path(win: OdysseyQtWindow, path: Path | str) -> None:
    """Persist a chosen sandbox path and sync TopBar + SettingsView."""
    win._prefs.record_sandbox(path)
    save_preferences(win._prefs, win._config_path)
    refresh_recent_combo(win)
    win.settings_view.sync_sandbox_dir(win._prefs.preferred_sandbox_dir)


def apply_motion_prefs(win: OdysseyQtWindow) -> None:
    """Propagate Reduce Motion and toast preferences across all Qt widgets."""
    rm = win._prefs.reduce_motion
    win._stack.reduce_motion = rm
    win.sidebar.reduce_motion = rm
    win.scanner_view.reduce_motion = rm
    win.cipher_view.set_reduce_motion(rm)
    win.settings_view.set_reduce_motion(rm)
    win.toasts.enabled = win._prefs.notifications_enabled
    win.toasts.reduce_motion = rm
    win._status_bar.set_spinning(
        win._worker.is_busy or win._worker.is_watching,
        reduce_motion=rm,
    )


def apply_saved_settings(
    win: OdysseyQtWindow,
    updated: UserPreferences,
    *,
    notify: bool = True,
) -> None:
    """Persist updated settings and synchronize all views, worker, and chrome."""
    updated.recent_sandbox_dirs = list(win._prefs.recent_sandbox_dirs)
    updated.sidebar_collapsed = win._prefs.sidebar_collapsed
    updated.record_sandbox(updated.preferred_sandbox_dir)
    win._prefs = updated
    save_preferences(win._prefs, win._config_path)
    win.top_bar.set_target_text(win._prefs.preferred_sandbox_dir)
    refresh_recent_combo(win)
    apply_motion_prefs(win)
    win._font_scale = win._prefs.font_scale
    win.sidebar.set_font_scale(win._font_scale)
    win.apply_theme(win._prefs.theme)
    win._worker.set_quarantine_dir(Path(win._prefs.quarantine_dir))
    win.quarantine_view.set_quarantine(win._worker.quarantine)
    win.scanner_view.set_default_view_mode(win._prefs.report_view_mode)
    win.simulator_view.set_defaults(
        cipher=win._prefs.default_cipher,
        mode=win._prefs.default_mode,
        recursive=win._prefs.recursive_default,
        view_mode=win._prefs.report_view_mode,
    )
    if notify:
        win._notify("Settings Saved", "Preferences persisted for future sessions.", "success")


def handle_scan_done(win: OdysseyQtWindow, report: ScanReport) -> None:
    win._last_finding_count = report.threats_detected
    win.scanner_view.display_report(report)
    win.sidebar.set_badge("scanner", report.threats_detected, live=win._worker.is_watching)
    win.top_bar.refresh_sandbox_status()
    win.inspector_view.refresh()
    if report.cancelled:
        win._notify(
            "Scan Cancelled",
            f"Stopped after {report.files_scanned} file(s) ({report.threats_detected} found).",
            "info",
        )
        return
    lvl = "warning" if report.threats_detected > 0 else "success"
    msg = f"Scanned {report.files_scanned} file(s); {report.threats_detected} finding(s)."
    win._notify("Scan Complete", msg, lvl)


def handle_recovery_done(win: OdysseyQtWindow, rec: RecoveryReport) -> None:
    win._last_finding_count = 0
    win.scanner_view.clear_results()
    win.sidebar.set_badge("scanner", 0, live=win._worker.is_watching)
    win.quarantine_view.refresh()
    win.top_bar.refresh_sandbox_status()
    win.inspector_view.refresh()
    if rec.cancelled:
        win._notify("Recovery Cancelled", "Stopped cleanly at a safe phase boundary.", "info")
        return
    snap, quar = rec.snapshot_files_restored, rec.files_quarantined
    win._notify("Recovery Complete", f"Restored {snap} snapshot(s), quarantined {quar}.", "success")


def handle_sim_done(win: OdysseyQtWindow, sim_rep: SimulationReport) -> None:
    win.simulator_view.display_report(sim_rep)
    win.top_bar.refresh_sandbox_status()
    win.inspector_view.refresh()
    if sim_rep.cancelled:
        win._notify(
            "Simulation Cancelled",
            f"Stopped safely after {sim_rep.files_encrypted} encrypted artifact(s).",
            "info",
        )
        return
    cnt = sim_rep.files_encrypted
    win._notify(
        "Simulation Complete",
        f"Created {cnt} encrypted artifact(s) ({sim_rep.cipher_name.upper()}).",
        "success",
    )


def handle_watch_event(win: OdysseyQtWindow, event: WatchEvent) -> None:
    win.scanner_view.append_watch_event(event)
    if event.threats_found > 0:
        name = Path(event.file_path).name
        win._notify("Threat Detected", f"{name}: {event.summary}", "warning")


def handle_watch_stopped(win: OdysseyQtWindow) -> None:
    win.scanner_view.set_watching(False)
    win.sidebar.set_badge("scanner", win._last_finding_count, live=False)
    win._status_bar.set_spinning(win._worker.is_busy, reduce_motion=win._prefs.reduce_motion)
    win._status_bar.set_status("Ready")
