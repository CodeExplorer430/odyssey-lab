"""Shared pytest fixtures for Odyssey Security Lab."""

from __future__ import annotations

from pathlib import Path

import pytest

from odyssey.safety.sandbox import SandboxGuard


@pytest.fixture
def sandbox_dir(tmp_path: Path) -> Path:
    """Create a freshly initialized, guarded sandbox directory with sample text files."""
    target = tmp_path / "odyssey_sandbox"
    guard = SandboxGuard.initialize(target)
    (guard.root / "notes.txt").write_text(
        "National Teachers College cybersecurity laboratory notes.\n"
        "Testing classical ciphers and antivirus recovery behavior.\n",
        encoding="utf-8",
    )
    (guard.root / "script.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    return guard.root
