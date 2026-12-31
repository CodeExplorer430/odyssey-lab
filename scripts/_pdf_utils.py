"""Shared headless-browser PDF rendering helpers for academic deliverables."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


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
