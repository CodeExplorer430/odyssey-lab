"""Shared headless-browser PDF rendering helpers for academic deliverables."""

from __future__ import annotations

import base64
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
    """Locate an installed Chromium/Chrome binary for headless PDF printing."""
    for candidate in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(candidate)
        if found:
            return found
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
