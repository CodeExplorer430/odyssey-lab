"""Cross-platform persistent user preferences for Odyssey Security Lab."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from odyssey.constants import DEFAULT_QUARANTINE_DIR, DEFAULT_SANDBOX_DIR
from odyssey.crypto.registry import SUPPORTED_CIPHERS
from odyssey.gui.palettes import THEME_ORDER
from odyssey.models import SimulationMode

MAX_RECENT_SANDBOXES = 6
_VALID_MODES: frozenset[str] = frozenset(m.value for m in SimulationMode)


def default_config_path() -> Path:
    """Return the OS-native user configuration file path."""
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "OdysseySecurityLab" / "settings.json"
    if sys.platform == "darwin":
        return (
            Path.home() / "Library" / "Application Support" / "OdysseySecurityLab" / "settings.json"
        )
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "odyssey-lab" / "settings.json"


@dataclass
class UserPreferences:
    """Persisted desktop workbench and simulator settings."""

    preferred_sandbox_dir: str = DEFAULT_SANDBOX_DIR
    recent_sandbox_dirs: list[str] = field(default_factory=list)
    quarantine_dir: str = DEFAULT_QUARANTINE_DIR
    theme: str = "dark"
    font_scale: float = 1.0
    reduce_motion: bool = False
    default_cipher: str = "rot13"
    default_mode: str = "non-destructive"
    recursive_default: bool = False
    watch_interval: float = 0.75
    report_view_mode: str = "summary"
    notifications_enabled: bool = True
    sidebar_collapsed: bool = False

    def record_sandbox(self, path: Path | str) -> None:
        """Set preferred sandbox directory and prepend it to recent history."""
        normalized = str(Path(path))
        self.preferred_sandbox_dir = normalized
        deduped = [p for p in self.recent_sandbox_dirs if p != normalized]
        self.recent_sandbox_dirs = [normalized, *deduped][:MAX_RECENT_SANDBOXES]

    def apply_overrides(
        self,
        *,
        initial_target: Path | None = None,
        quarantine_dir: Path | None = None,
        initial_theme: str | None = None,
        reduce_motion: bool | None = None,
        font_scale: float | None = None,
    ) -> None:
        """Apply optional CLI/launch overrides onto loaded preferences."""
        if initial_target is not None:
            self.record_sandbox(initial_target)
        if quarantine_dir is not None:
            self.quarantine_dir = str(quarantine_dir)
        if initial_theme is not None and initial_theme in THEME_ORDER:
            self.theme = initial_theme
        if reduce_motion is not None:
            self.reduce_motion = reduce_motion
        if font_scale is not None:
            self.font_scale = round(max(0.9, min(1.4, font_scale)), 2)

    def to_dict(self) -> dict[str, Any]:
        """Serialize preferences to a JSON-safe dictionary."""
        return asdict(self)


def load_preferences(config_path: Path | None = None) -> UserPreferences:
    """Load saved user preferences, falling back safely to defaults on error."""
    target = config_path or default_config_path()
    if not target.is_file():
        return UserPreferences()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return UserPreferences()
        defaults = UserPreferences()
        recents = raw.get("recent_sandbox_dirs", [])
        clean_recents = (
            [str(p) for p in recents if isinstance(p, str) and p.strip()][:MAX_RECENT_SANDBOXES]
            if isinstance(recents, list)
            else []
        )
        font_scale = float(raw.get("font_scale", defaults.font_scale))
        watch_interval = float(raw.get("watch_interval", defaults.watch_interval))
        view_mode = str(raw.get("report_view_mode", defaults.report_view_mode))
        if view_mode not in {"summary", "tree", "json"}:
            view_mode = defaults.report_view_mode
        theme = str(raw.get("theme", defaults.theme))
        if theme not in THEME_ORDER:
            theme = defaults.theme
        default_cipher = str(raw.get("default_cipher", defaults.default_cipher))
        if default_cipher not in SUPPORTED_CIPHERS:
            default_cipher = defaults.default_cipher
        default_mode = str(raw.get("default_mode", defaults.default_mode))
        if default_mode not in _VALID_MODES:
            default_mode = defaults.default_mode
        return UserPreferences(
            preferred_sandbox_dir=str(
                raw.get("preferred_sandbox_dir", defaults.preferred_sandbox_dir)
            ),
            recent_sandbox_dirs=clean_recents,
            quarantine_dir=str(raw.get("quarantine_dir", defaults.quarantine_dir)),
            theme=theme,
            font_scale=round(max(0.9, min(1.4, font_scale)), 2),
            reduce_motion=bool(raw.get("reduce_motion", defaults.reduce_motion)),
            default_cipher=default_cipher,
            default_mode=default_mode,
            recursive_default=bool(raw.get("recursive_default", defaults.recursive_default)),
            watch_interval=round(max(0.25, min(10.0, watch_interval)), 2),
            report_view_mode=view_mode,
            notifications_enabled=bool(
                raw.get("notifications_enabled", defaults.notifications_enabled)
            ),
            sidebar_collapsed=bool(raw.get("sidebar_collapsed", defaults.sidebar_collapsed)),
        )
    except (OSError, TypeError, ValueError):
        return UserPreferences()


def save_preferences(prefs: UserPreferences, config_path: Path | None = None) -> Path:
    """Persist user preferences atomically to disk in UTF-8 JSON format."""
    target = config_path or default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(prefs.to_dict(), indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix=".settings_", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_path, target)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return target
