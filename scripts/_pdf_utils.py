"""Shared headless-browser PDF rendering and dynamic repo metrics helpers."""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_PYTEST_COLLECT_RE = re.compile(r"(\d+)\s+tests?\s+collected")


def collect_repo_metrics(repo_root: Path) -> tuple[int, int]:
    """Return `(test_count, mypy_file_count)` dynamically from the repository."""
    mypy_files = len(list((repo_root / "src").rglob("*.py"))) + len(
        list((repo_root / "tests").rglob("*.py"))
    )
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    test_count = 0
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=repo_root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        node_count = sum(1 for ln in proc.stdout.splitlines() if "::test_" in ln)
        if node_count > 0:
            test_count = node_count
        else:
            match = _PYTEST_COLLECT_RE.search(proc.stdout)
            if match:
                test_count = int(match.group(1))
    except OSError:
        test_count = 0

    if test_count <= 0:
        for test_file in (repo_root / "tests").rglob("test_*.py"):
            text = test_file.read_text(encoding="utf-8")
            test_count += sum(1 for line in text.splitlines() if line.startswith("def test_"))
    return test_count, mypy_files


def encode_png_data_uri(assets_dir: Path, filename: str) -> str:
    """Return a base64-encoded PNG data URI for embedding into standalone HTML."""
    data = base64.b64encode((assets_dir / filename).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def find_browser() -> str | None:
    """Locate an installed Chromium/Chrome/Edge binary across Linux, macOS, and Windows."""
    for candidate in ("google-chrome", "chromium", "chromium-browser", "msedge"):
        found = shutil.which(candidate)
        if found:
            return found
    extra_paths: tuple[Path, ...] = ()
    if sys.platform == "darwin":
        extra_paths = (
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        )
    elif sys.platform.startswith("win"):
        pf = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        pf86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        extra_paths = (
            pf / "Google" / "Chrome" / "Application" / "chrome.exe",
            pf86 / "Google" / "Chrome" / "Application" / "chrome.exe",
            pf / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
        )
    for path in extra_paths:
        if path.is_file():
            return str(path)
    return None


def render_html_to_pdf(
    html_content: str,
    *,
    output_pdf: Path,
    temp_filename: str,
    repo_root: Path,
) -> int:
    """Render an HTML document to PDF using headless Chrome/Chromium."""
    browser = find_browser()
    if browser is None:
        print("Error: google-chrome or chromium is required to render the PDF.", file=sys.stderr)
        return 1

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / temp_filename
        html_path.write_text(html_content, encoding="utf-8")
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={output_pdf}",
            html_path.as_uri(),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0 or not output_pdf.is_file():
            print(result.stderr, file=sys.stderr)
            return 1

    size_kb = output_pdf.stat().st_size / 1024.0
    print(f"Generated {output_pdf.relative_to(repo_root)} ({size_kb:.1f} KiB)")
    return 0
