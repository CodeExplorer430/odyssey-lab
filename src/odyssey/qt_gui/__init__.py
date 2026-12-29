"""Modern 2026 PySide6 (Qt 6) native desktop UI for Odyssey Security Lab."""

from __future__ import annotations

__all__ = ["is_qt_available"]


def is_qt_available() -> bool:
    """Return True when PySide6 QtWidgets can be imported cleanly."""
    try:
        from PySide6 import QtWidgets  # noqa: F401

        return True
    except ImportError:
        return False
