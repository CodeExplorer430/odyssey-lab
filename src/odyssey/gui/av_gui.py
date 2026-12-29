"""Backward-compatible alias exposing `AntivirusGUI` -> `OdysseyWorkbenchGUI`."""

from odyssey.gui.workbench import OdysseyWorkbenchGUI

AntivirusGUI = OdysseyWorkbenchGUI

__all__ = ["AntivirusGUI", "OdysseyWorkbenchGUI"]
