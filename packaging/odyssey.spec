# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller specification for Odyssey Security Lab Workbench."""

from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).resolve().parent
ASSETS = ROOT / "src" / "odyssey" / "assets"
ICON_PATH = str(ASSETS / "odyssey.ico") if sys.platform.startswith("win") else str(ASSETS / "odyssey_icon_256.png")

a = Analysis(
    [str(ROOT / "src" / "odyssey" / "cli" / "lab_cli.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[
        (str(ASSETS / "odyssey_logo.svg"), "odyssey/assets"),
        (str(ASSETS / "odyssey_logo.png"), "odyssey/assets"),
        (str(ASSETS / "odyssey_icon_64.png"), "odyssey/assets"),
        (str(ASSETS / "odyssey_icon_256.png"), "odyssey/assets"),
        (str(ASSETS / "odyssey.ico"), "odyssey/assets"),
        *collect_data_files("docx"),
        *collect_data_files("pptx"),
    ],
    hiddenimports=[
        "odyssey.qt_gui",
        "odyssey.qt_gui.window",
        "odyssey.qt_gui.views_factory",
        "odyssey.qt_gui.nav_meta",
        "odyssey.qt_gui.controls",
        "odyssey.qt_gui.command_palette",
        "odyssey.gui.workbench",
        "odyssey.crypto.vigenere",
        "odyssey.reporting.exporters",
        "docx",
        "pypdf",
        "openpyxl",
        "pptx",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="odyssey-lab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON_PATH,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="odyssey-lab",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Odyssey Security Lab.app",
        icon=str(ASSETS / "odyssey_icon_256.png"),
        bundle_identifier="edu.ntc.odyssey-lab",
    )
