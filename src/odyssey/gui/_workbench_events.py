"""Worker event dispatcher helper for OdysseyWorkbenchGUI."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from odyssey.gui.controller import GuiEvent
from odyssey.models import RecoveryReport, ScanReport, SimulationReport

if TYPE_CHECKING:
    from odyssey.gui.workbench import OdysseyWorkbenchGUI


def dispatch_tk_event(gui: OdysseyWorkbenchGUI, event: GuiEvent) -> None:
    """Apply a single worker `GuiEvent` on the Tk main thread."""
    if event.kind == "log":
        level, msg = event.payload
        gui._scanner_tab.append_log(str(level), str(msg))
    elif event.kind == "progress":
        pct, msg = event.payload
        gui._status_bar.set_progress(int(pct), str(msg))
    elif event.kind == "status":
        gui._status_bar.set_status(str(event.payload))
    elif event.kind == "scan_complete":
        report: ScanReport = event.payload
        gui._scanner_tab.display_report(report)
        gui._header_bar.refresh_sandbox_status()
        gui._inspector_tab.refresh()
        title = "Scan Cancelled" if report.cancelled else "Scan Complete"
        lvl = (
            "info"
            if report.cancelled
            else ("warning" if report.threats_detected > 0 else "success")
        )
        gui._notify(
            title,
            f"Scanned {report.files_scanned} file(s); {report.threats_detected} finding(s).",
            lvl,
        )
    elif event.kind == "recovery_complete":
        rec: RecoveryReport = event.payload
        gui._scanner_tab.clear_results()
        gui._quarantine_tab.refresh()
        gui._header_bar.refresh_sandbox_status()
        gui._inspector_tab.refresh()
        title = "Recovery Cancelled" if rec.cancelled else "Recovery Complete"
        msg = (
            "Stopped cleanly at a safe phase boundary."
            if rec.cancelled
            else (
                f"Restored {rec.snapshot_files_restored} snapshot(s), "
                f"quarantined {rec.files_quarantined} threat(s)."
            )
        )
        gui._notify(title, msg, "info" if rec.cancelled else "success")
    elif event.kind == "sim_complete":
        sim_rep: SimulationReport = event.payload
        gui._simulator_tab.display_report(sim_rep)
        gui._header_bar.refresh_sandbox_status()
        gui._inspector_tab.refresh()
        title = "Simulation Cancelled" if sim_rep.cancelled else "Simulation Complete"
        gui._notify(
            title,
            f"Created {sim_rep.files_encrypted} encrypted artifact(s) "
            f"({sim_rep.cipher_name.upper()}).",
            "info" if sim_rep.cancelled else "success",
        )
    elif event.kind == "watch_event":
        gui._scanner_tab.append_watch_event(event.payload)
        if event.payload.threats_found > 0:
            gui._notify(
                "Threat Detected",
                f"{Path(event.payload.file_path).name}: {event.payload.summary}",
                "warning",
            )
    elif event.kind == "watch_stopped":
        gui._scanner_tab.set_watching(False)
        gui._status_bar.set_active(gui._controller.is_busy, reduce_motion=gui._motion.reduce_motion)
        gui._status_bar.set_status("Ready")
    elif event.kind == "error":
        gui._notify("Operation Error", str(event.payload), "error")
    elif event.kind == "idle":
        gui._set_busy(False)
