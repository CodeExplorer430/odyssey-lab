#!/usr/bin/env python3
"""Deterministic local and CI verification gate for Odyssey Security Lab."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_PHYSICAL_LINES = 500
WARN_PHYSICAL_LINES = 400
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
HTML_LOCAL_REF_RE = re.compile(r"""(?:src|href)=["']([^"'#]+)(?:#[^"']*)?["']""")
EXTERNAL_PREFIXES: tuple[str, ...] = ("http://", "https://", "mailto:", "file://", "data:")
REQUIRED_ASSETS: tuple[str, ...] = (
    "src/odyssey/assets/odyssey_logo.svg",
    "src/odyssey/assets/odyssey_logo.png",
    "src/odyssey/assets/odyssey_icon_64.png",
    "src/odyssey/assets/odyssey_icon_256.png",
    "src/odyssey/assets/odyssey.ico",
    "src/odyssey/py.typed",
    "LICENSE",
    "CHANGELOG.md",
)


def check_required_assets(repo_root: Path = REPO_ROOT) -> list[str]:
    """Verify bundled visual branding assets and package markers exist."""
    missing: list[str] = []
    for rel in REQUIRED_ASSETS:
        path = repo_root / rel
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(rel)
    return missing


def check_file_sizes(repo_root: Path = REPO_ROOT) -> list[str]:
    """Verify handwritten first-party Python source files stay within 500 lines."""
    errors: list[str] = []
    warnings: list[str] = []
    scan_dirs = [repo_root / "src", repo_root / "scripts"]

    for base in scan_dirs:
        if not base.exists():
            continue
        for py_file in sorted(base.rglob("*.py")):
            line_count = len(py_file.read_text(encoding="utf-8").splitlines())
            rel = py_file.relative_to(repo_root)
            if line_count > MAX_PHYSICAL_LINES:
                errors.append(f"{rel}: {line_count} lines exceeds limit ({MAX_PHYSICAL_LINES})")
            elif line_count > WARN_PHYSICAL_LINES:
                warnings.append(
                    f"{rel}: {line_count} lines exceeds advisory ({WARN_PHYSICAL_LINES})"
                )

    for warn in warnings:
        print(f"[WARN] {warn}")
    return errors


def check_markdown_links(repo_root: Path = REPO_ROOT) -> list[str]:
    """Verify relative Markdown and HTML img/a links resolve to existing paths."""
    errors: list[str] = []
    md_files = [
        repo_root / "README.md",
        repo_root / "AGENTS.md",
        repo_root / "CHANGELOG.md",
        *sorted((repo_root / "docs").rglob("*.md")),
    ]

    for md_file in md_files:
        if not md_file.exists():
            continue
        content = md_file.read_text(encoding="utf-8")
        targets = [m.group(1).strip() for m in MARKDOWN_LINK_RE.finditer(content)]
        targets.extend(m.group(1).strip() for m in HTML_LOCAL_REF_RE.finditer(content))
        for target in targets:
            if not target or target.startswith(EXTERNAL_PREFIXES):
                continue
            resolved = (md_file.parent / target).resolve()
            if not resolved.exists():
                rel = md_file.relative_to(repo_root)
                errors.append(f"{rel}: broken relative link -> {target}")

    return errors


def check_line_endings(repo_root: Path = REPO_ROOT) -> list[str]:
    """Enforce LF on source/docs/Unix launchers and CRLF on Windows batch launchers."""
    errors: list[str] = []
    lf_targets: list[Path] = [
        repo_root / "README.md",
        repo_root / "AGENTS.md",
        repo_root / "CHANGELOG.md",
        repo_root / "Makefile",
        repo_root / "pyproject.toml",
        *sorted((repo_root / "src").rglob("*.py")),
        *sorted((repo_root / "tests").rglob("*.py")),
        *sorted((repo_root / "scripts").rglob("*.py")),
        *sorted((repo_root / "docs").rglob("*.md")),
    ]
    launcher_dir = repo_root / "packaging" / "launchers"
    if launcher_dir.is_dir():
        for ext in ("*.sh", "*.command", "*.ps1", "*.desktop"):
            lf_targets.extend(sorted(launcher_dir.glob(ext)))

    for path in lf_targets:
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if b"\r" in raw:
            errors.append(f"{path.relative_to(repo_root)}: expected LF line endings (found CR)")

    if launcher_dir.is_dir():
        for bat in sorted(launcher_dir.glob("*.bat")):
            raw = bat.read_bytes()
            stripped = raw.replace(b"\r\n", b"")
            if b"\n" in stripped or b"\r" in stripped:
                errors.append(f"{bat.relative_to(repo_root)}: expected CRLF line endings")

    return errors


def run_step(name: str, cmd: list[str]) -> bool:
    """Execute a verification command and report status."""
    print(f"\n==> {name}: {' '.join(cmd)}")
    completed = subprocess.run(cmd, cwd=REPO_ROOT, check=False)
    if completed.returncode != 0:
        print(f"[FAIL] {name} exited with code {completed.returncode}")
        return False
    print(f"[PASS] {name}")
    return True


def main() -> int:
    """Run all deterministic verification gates."""
    print("Odyssey Security Lab — Deterministic Verification Gate")
    print(f"Repository: {REPO_ROOT}")
    print(f"Python: {sys.version.split()[0]}")

    size_errors = check_file_sizes()
    if size_errors:
        print("\n[FAIL] File size limit exceeded:")
        for err in size_errors:
            print(f"  - {err}")
        return 1
    print("\n[PASS] Source file size check (<= 500 physical lines)")

    asset_errors = check_required_assets()
    if asset_errors:
        print("\n[FAIL] Missing or empty required assets/markers:")
        for err in asset_errors:
            print(f"  - {err}")
        return 1
    print("[PASS] Bundled assets and package markers check")

    link_errors = check_markdown_links()
    if link_errors:
        print("\n[FAIL] Broken Markdown/HTML links:")
        for err in link_errors:
            print(f"  - {err}")
        return 1
    print("[PASS] Markdown & HTML relative link integrity")

    eol_errors = check_line_endings()
    if eol_errors:
        print("\n[FAIL] Line ending hygiene violations:")
        for err in eol_errors:
            print(f"  - {err}")
        return 1
    print("[PASS] Line ending hygiene check (LF / .bat CRLF)")

    py = sys.executable
    steps: list[tuple[str, list[str]]] = [
        ("Ruff format check", [py, "-m", "ruff", "format", "--check", "src", "tests", "scripts"]),
        ("Ruff lint check", [py, "-m", "ruff", "check", "src", "tests", "scripts"]),
        ("Mypy strict type check", [py, "-m", "mypy", "src", "tests"]),
        ("Pytest (warnings as errors)", [py, "-m", "pytest", "-W", "error", "-v"]),
    ]

    for name, cmd in steps:
        if not run_step(name, cmd):
            return 1

    print("\n[SUCCESS] All deterministic verification gates passed with zero errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
