"""Bundled visual branding assets for Odyssey Security Lab."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

ASSETS_PACKAGE = "odyssey.assets"
REQUIRED_ASSET_FILES: tuple[str, ...] = (
    "odyssey_logo.svg",
    "odyssey_logo.png",
    "odyssey_icon_64.png",
    "odyssey_icon_256.png",
    "odyssey.ico",
)


def get_asset_path(filename: str) -> Path:
    """Resolve a bundled asset path safely across wheels, editable installs, and bundles."""
    asset = resources.files(ASSETS_PACKAGE).joinpath(filename)
    return Path(str(asset))


def get_logo_svg() -> str:
    """Read the bundled Trojan-Shield SVG markup as UTF-8 text."""
    return resources.files(ASSETS_PACKAGE).joinpath("odyssey_logo.svg").read_text(encoding="utf-8")


def get_icon_png_path(size: int = 64) -> Path:
    """Return path to the bundled PNG icon (64 or 256 px)."""
    name = "odyssey_icon_256.png" if size >= 128 else "odyssey_icon_64.png"
    return get_asset_path(name)


def get_ico_path() -> Path:
    """Return path to the bundled multi-resolution Windows `.ico` icon."""
    return get_asset_path("odyssey.ico")
