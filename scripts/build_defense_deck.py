"""Generate 10-slide 16:9 NTC PC7 Oral Defense Presentation Deck PDF."""

from __future__ import annotations

import base64
import html
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "docs" / "assets"
LOGO_SVG_PATH = ROOT / "src" / "odyssey" / "assets" / "odyssey_logo.svg"
OUTPUT_PDF = ROOT / "docs" / "Odyssey-Security-Lab-Defense-Deck.pdf"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from _deck_slides import slides_1_to_5, slides_6_to_10  # noqa: E402
from _report_diagrams import architecture_svg, workflow_svg  # noqa: E402
from odyssey.constants import APP_NAME, APP_VERSION, COURSE_NAME, INSTITUTION  # noqa: E402

_DECK_CSS = """
  @page { size: 297mm 167mm; margin: 0; }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0;
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #0F172A; background: #0F172A;
    -webkit-print-color-adjust: exact; print-color-adjust: exact;
  }
  .slide {
    width: 297mm; height: 167mm; padding: 13mm 16mm 11mm;
    background: #FFFFFF; position: relative; overflow: hidden;
    display: flex; flex-direction: column; justify-content: space-between;
    break-after: page; page-break-after: always;
  }
  .slide:last-child { break-after: auto; page-break-after: auto; }
  .slide.dark {
    background: linear-gradient(135deg, #0B1120 0%, #111D35 60%, #16243D 100%);
    color: #F8FAFC;
  }
  .top-rule {
    position: absolute; top: 0; left: 0; right: 0; height: 4px;
    background: linear-gradient(90deg, #D4AF37 0%, #14B8A6 100%);
  }
  .hdr {
    display: flex; align-items: baseline; justify-content: space-between;
    border-bottom: 2px solid #D4AF37; padding-bottom: 5px; margin-bottom: 10px;
  }
  .hdr h2 { margin: 0; font-size: 20pt; color: #0F172A; letter-spacing: -0.02em; }
  .hdr h2 code { font-size: 16.5pt; padding: 1px 7px; }
  .slide.dark .hdr h2 { color: #E5C158; }
  .kicker {
    font-size: 8.5pt; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.1em; color: #0F766E;
  }
  .slide.dark .kicker { color: #5EEAD4; }
  .body { flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 10px; }
  .stack { display: flex; flex-direction: column; gap: 10px; }
  .cols-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: center; }
  .cols-2.stretch { align-items: stretch; }
  .cols-wide-img {
    display: grid; grid-template-columns: 0.92fr 1.28fr; gap: 16px; align-items: center;
  }
  .cols-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .card {
    background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 10px;
    padding: 12px 14px;
  }
  .card h3 { margin: 0 0 6px; font-size: 11.5pt; color: #0F172A; }
  .card p, .card li { margin: 0; font-size: 9.6pt; line-height: 1.45; color: #334155; }
  .card ul { margin: 4px 0 0; padding-left: 16px; }
  .card li { margin-bottom: 4px; }
  .card.teal { background: #F0FDFA; border-color: #0F766E; }
  .card.gold { background: #FEFCE8; border-color: #CA8A04; }
  .card.dark-box { background: rgba(255,255,255,0.06); border-color: rgba(212,175,55,0.35); }
  .card.dark-box h3 { color: #E5C158; }
  .card.dark-box p, .card.dark-box li { color: #CBD5E1; }
  .pill {
    display: inline-block; padding: 3px 9px; border-radius: 999px;
    font-size: 8.2pt; font-weight: 700; letter-spacing: 0.04em;
    background: rgba(212,175,55,0.16); color: #E5C158;
    border: 1px solid rgba(212,175,55,0.45);
  }
  .shot {
    border: 1px solid #CBD5E1; border-radius: 10px; padding: 6px;
    background: #F8FAFC; text-align: center;
  }
  .shot img {
    width: 100%; height: auto; max-height: 108mm; object-fit: contain; border-radius: 6px;
  }
  .shot .cap { margin-top: 4px; font-size: 8.2pt; color: #475569; font-weight: 600; }
  table { width: 100%; border-collapse: collapse; font-size: 8.8pt; }
  th, td { border: 1px solid #CBD5E1; padding: 5px 8px; text-align: left; }
  th { background: #0F172A; color: #E5C158; font-weight: 700; }
  tr:nth-child(even) td { background: #F8FAFC; }
  code {
    font-family: "JetBrains Mono", "Consolas", monospace; font-size: 8.4pt;
    background: #F1F5F9; padding: 1px 5px; border-radius: 4px; color: #0F172A;
  }
  .slide.dark code { background: rgba(255,255,255,0.12); color: #F8FAFC; }
  .hero-wrap { display: flex; align-items: center; gap: 28px; margin: auto 0; }
  .hero-logo svg { width: 128px; height: 128px; display: block; }
  .hero-title { margin: 8px 0 6px; font-size: 30pt; color: #E5C158; letter-spacing: -0.02em; }
  .hero-sub { margin: 0 0 14px; font-size: 13.5pt; color: #E2E8F0; line-height: 1.4; }
  .hero-meta {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px 24px;
    padding: 12px 16px; border-radius: 10px;
    background: rgba(255,255,255,0.06); border: 1px solid rgba(203,213,225,0.2);
    font-size: 9.6pt; color: #CBD5E1;
  }
  .hero-meta strong { color: #F8FAFC; }
  .kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .kpi-row.kpi-2 { grid-template-columns: repeat(2, 1fr); }
  .kpi {
    background: #0F172A; color: #F8FAFC; border-radius: 10px; padding: 10px 12px;
    border-top: 3px solid #D4AF37; text-align: center;
  }
  .kpi .num { font-size: 18pt; font-weight: 800; color: #E5C158; }
  .kpi .lbl { font-size: 8.2pt; color: #CBD5E1; margin-top: 2px; }
  .step-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
  .step {
    background: #F8FAFC; border: 1px solid #CBD5E1; border-top: 3px solid #0F766E;
    border-radius: 10px; padding: 11px 10px;
  }
  .step .t { font-size: 8pt; font-weight: 700; color: #0F766E; }
  .step h3 { margin: 4px 0 6px; font-size: 10.2pt; color: #0F172A; }
  .step p { margin: 0; font-size: 8.6pt; color: #334155; line-height: 1.4; }
  .ftr {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 8pt; color: #64748B; border-top: 1px solid #E2E8F0; padding-top: 5px;
  }
  .slide.dark .ftr { color: #94A3B8; border-top-color: rgba(255,255,255,0.14); }
"""


def _b64_png(filename: str) -> str:
    data = base64.b64encode((ASSETS_DIR / filename).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build_deck_html() -> str:
    """Compile the complete 10-slide HTML5 oral defense deck."""
    logo_svg = LOGO_SVG_PATH.read_text(encoding="utf-8")
    part1 = slides_1_to_5(
        app_name=APP_NAME,
        app_version=APP_VERSION,
        institution=INSTITUTION,
        course=COURSE_NAME,
        logo_svg=logo_svg,
        arch_svg=architecture_svg(),
        flow_svg=workflow_svg(),
        shot_light=_b64_png("gui_light_preview.png"),
    )
    part2 = slides_6_to_10(
        app_name=APP_NAME,
        app_version=APP_VERSION,
        institution=INSTITUTION,
        course=COURSE_NAME,
        shot_cipher=_b64_png("gui_cipher_lab_preview.png"),
        shot_dark=_b64_png("gui_dark_preview.png"),
        shot_settings=_b64_png("gui_settings_preview.png"),
    )
    esc = html.escape
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{esc(APP_NAME)} v{esc(APP_VERSION)} — PC7 Oral Defense Deck</title>\n"
        f"<style>{_DECK_CSS}</style>\n</head>\n<body>\n{part1}\n{part2}\n</body>\n</html>\n"
    )


def _find_browser() -> str | None:
    for candidate in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def main() -> int:
    """Render docs/Odyssey-Security-Lab-Defense-Deck.pdf."""
    browser = _find_browser()
    if browser is None:
        print("Error: google-chrome or chromium is required to render the PDF.", file=sys.stderr)
        return 1

    html_content = build_deck_html()
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "defense_deck.html"
        html_path.write_text(html_content, encoding="utf-8")
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={OUTPUT_PDF}",
            html_path.as_uri(),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0 or not OUTPUT_PDF.is_file():
            print(result.stderr, file=sys.stderr)
            return 1

    size_kb = OUTPUT_PDF.stat().st_size / 1024.0
    print(f"Generated {OUTPUT_PDF.relative_to(ROOT)} ({size_kb:.1f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
