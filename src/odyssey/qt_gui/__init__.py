"""Modern 2026 PySide6 (Qt 6) native desktop UI for Odyssey Security Lab."""

from __future__ import annotations

import sys
from pathlib import Path

__all__ = ["launch_qt_workbench"]


def launch_qt_workbench(
    *,
    initial_target: Path | None = None,
    quarantine_dir: Path | None = None,
    initial_theme: str | None = None,
    reduce_motion: bool | None = None,
) -> int:
    """Create QApplication and run the native Qt 6 Odyssey Security Lab window."""
    from PySide6.QtWidgets import QApplication

    from odyssey.qt_gui.window import OdysseyQtWindow

    app = QApplication.instance() or QApplication(sys.argv)
    win = OdysseyQtWindow(
        initial_target=initial_target,
        quarantine_dir=quarantine_dir,
        initial_theme=initial_theme,
        reduce_motion=reduce_motion,
    )
    win.show()
    return int(app.exec())
