"""Tests for persistent OS-native UserPreferences configuration."""

from __future__ import annotations

from pathlib import Path

from odyssey.config import (
    MAX_RECENT_SANDBOXES,
    UserPreferences,
    default_config_path,
    load_preferences,
    save_preferences,
)


def test_preferences_save_load_and_recent_history(tmp_path: Path) -> None:
    cfg = tmp_path / "odyssey" / "settings.json"
    prefs = UserPreferences(
        theme="spartan",
        font_scale=1.2,
        reduce_motion=True,
        default_cipher="vigenere",
        default_mode="reversible-replace",
        recursive_default=True,
        watch_interval=1.5,
        report_view_mode="tree",
        notifications_enabled=False,
        sidebar_collapsed=True,
    )
    for idx in range(MAX_RECENT_SANDBOXES + 3):
        prefs.record_sandbox(tmp_path / f"box_{idx}")

    save_preferences(prefs, cfg)
    loaded = load_preferences(cfg)

    assert loaded.theme == "spartan"
    assert loaded.font_scale == 1.2
    assert loaded.reduce_motion is True
    assert loaded.default_cipher == "vigenere"
    assert loaded.default_mode == "reversible-replace"
    assert loaded.recursive_default is True
    assert loaded.watch_interval == 1.5
    assert loaded.report_view_mode == "tree"
    assert loaded.notifications_enabled is False
    assert loaded.sidebar_collapsed is True
    assert len(loaded.recent_sandbox_dirs) == MAX_RECENT_SANDBOXES
    assert loaded.preferred_sandbox_dir.endswith(f"box_{MAX_RECENT_SANDBOXES + 2}")


def test_preferences_corrupt_and_missing_fallback_safely(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.json"
    assert load_preferences(missing).theme == "dark"

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    assert load_preferences(corrupt).theme == "dark"

    assert default_config_path().name == "settings.json"
