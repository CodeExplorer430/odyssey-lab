"""Generate publication-grade NTC PC7 Academic Project Report PDF."""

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
OUTPUT_PDF = ROOT / "docs" / "Odyssey-Security-Lab-Project-Report.pdf"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from _report_diagrams import architecture_svg, workflow_svg  # noqa: E402
from odyssey.constants import APP_NAME, APP_VERSION, COURSE_NAME, INSTITUTION  # noqa: E402

_REPORT_CSS = """
  @page { size: A4; margin: 14mm 14mm 14mm 14mm; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #0F172A;
    background: #FFFFFF;
    font-size: 9.4pt;
    line-height: 1.48;
  }
  .hero {
    display: flex;
    align-items: center;
    gap: 18px;
    background: #0F172A;
    color: #F8FAFC;
    padding: 18px 20px;
    border-radius: 12px;
    border-bottom: 4px solid #D4AF37;
    margin-bottom: 14px;
  }
  .hero svg { width: 68px; height: 68px; flex-shrink: 0; }
  .hero h1 { margin: 0; font-size: 17pt; color: #E5C158; letter-spacing: -0.02em; }
  .hero code { background: rgba(255,255,255,0.14); color: #F8FAFC; padding: 1px 6px; }
  .hero .sub { margin: 4px 0 0; font-size: 9.2pt; color: #CBD5E1; }
  .meta-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6px 16px;
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 14px;
    font-size: 9pt;
  }
  .meta-grid strong { color: #0F172A; }
  .meta-grid span { color: #334155; }
  h2 {
    font-size: 12pt;
    color: #0F172A;
    border-bottom: 2px solid #D4AF37;
    padding-bottom: 3px;
    margin: 14px 0 8px;
    break-after: avoid;
  }
  p { margin: 0 0 7px; }
  ul, ol { margin: 0 0 8px; padding-left: 18px; }
  li { margin-bottom: 4px; }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px;
    font-size: 8.6pt;
    break-inside: avoid;
  }
  th, td { border: 1px solid #CBD5E1; padding: 5px 8px; text-align: left; vertical-align: top; }
  th { background: #0F172A; color: #E5C158; font-weight: 700; }
  tr:nth-child(even) td { background: #F8FAFC; }
  code {
    font-family: "JetBrains Mono", "Consolas", monospace;
    font-size: 8.2pt;
    background: #F1F5F9;
    padding: 1px 4px;
    border-radius: 4px;
    color: #0F172A;
  }
  .diagram { margin: 8px 0 10px; break-inside: avoid; }
  .figure-grid { display: grid; grid-template-columns: 1fr; gap: 10px; margin: 8px 0; }
  figure {
    margin: 0;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 7px;
    background: #F8FAFC;
    break-inside: avoid;
  }
  figure img { width: 100%; height: auto; border-radius: 6px; display: block; }
  figcaption {
    margin-top: 5px;
    font-size: 8.3pt;
    color: #475569;
    text-align: center;
    font-weight: 600;
  }
  .callout {
    background: #F0FDFA;
    border: 1px solid #0F766E;
    border-radius: 8px;
    padding: 9px 12px;
    margin: 8px 0;
    break-inside: avoid;
  }
  .page-break { break-before: page; }
  footer {
    margin-top: 16px;
    padding-top: 8px;
    border-top: 1px solid #CBD5E1;
    font-size: 8pt;
    color: #64748B;
    text-align: center;
  }
"""


def _b64_png(filename: str) -> str:
    data = base64.b64encode((ASSETS_DIR / filename).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build_report_html() -> str:
    """Compile the complete styled HTML5 academic project report."""
    logo_svg = LOGO_SVG_PATH.read_text(encoding="utf-8")
    shot_dark = _b64_png("gui_dark_preview.png")
    shot_cipher = _b64_png("gui_cipher_lab_preview.png")
    shot_settings = _b64_png("gui_settings_preview.png")
    shot_light = _b64_png("gui_light_preview.png")
    esc = html.escape
    arch = architecture_svg()
    flow = workflow_svg()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(APP_NAME)} v{esc(APP_VERSION)} — Academic Project Report</title>
<style>{_REPORT_CSS}</style>
</head>
<body>
  <div class="hero">
    {logo_svg}
    <div>
      <h1>{esc(APP_NAME)} (<code>odyssey-lab</code> v{esc(APP_VERSION)})</h1>
      <p class="sub">
        <strong>Code vs. Code: Creating a Simple Virus and Developing an Antivirus</strong><br/>
        {esc(INSTITUTION)} &bull; {esc(COURSE_NAME)}
      </p>
    </div>
  </div>

  <div class="meta-grid">
    <div><strong>Student / Project Owner:</strong> <span>Rhence Bryan G. Tavera (BSIT)</span></div>
    <div><strong>Engineering Contributor:</strong> <span>Miguel Harvey N. Velasco</span></div>
    <div><strong>Platforms:</strong> <span>Windows, macOS, Linux (Python 3.10+)</span></div>
    <div>
      <strong>Repository:</strong> <span>github.com/CodeExplorer430/odyssey-lab (MIT)</span>
    </div>
  </div>

  <h2>1. Executive Summary &amp; NTC Requirement Compliance</h2>
  <p>
    <strong>Odyssey Security Lab</strong> demonstrates offensive malware behavior simulation and
    defensive antivirus engineering inside a strictly confined, non-destructive academic laboratory.
    Named after Homer&rsquo;s ancient Greek epic <em>The Odyssey</em>&mdash;where Odysseus conceived
    the Trojan Horse&mdash;the platform pairs a sandboxed simulator (<code>odyssey-sim</code>) with
    a multi-layer antivirus workbench (<code>odyssey-av</code> and the unified PySide6 Qt 6 desktop
    interface <code>odyssey-lab</code>).
  </p>
  <table>
    <thead>
      <tr><th>NTC PC7 Requirement</th><th>Odyssey Implementation</th><th>Verification</th></tr>
    </thead>
    <tbody>
      <tr>
        <td>Non-destructive virus behaviors (duplication, popups, temp lock, logging)</td>
        <td><code>OdysseySimulator</code> creates disjoint encrypted &amp; marker copies, bounded
          popup previews, <code>finally</code>-guaranteed temporary locks, and structured logs.</td>
        <td>59 tests passing</td>
      </tr>
      <tr>
        <td>Classical cryptology (Caesar, Baconian, Substitution, Atbash)</td>
        <td>Full implementation of Caesar/ROT13, Atbash, lossless 5-bit Baconian, Keyword
          Substitution, plus bonus polyalphabetic Vigen&egrave;re.</td>
        <td>Round-trip &amp; IoC</td>
      </tr>
      <tr>
        <td>Custom antivirus (scan indicators, decrypt payload, neutralize, feedback)</td>
        <td>3-layer <code>AntivirusScanner</code>, payload auto-decryption, SHA-256 quarantine
          vault, order-safe recovery, <code>SandboxWatcher</code>, and HTML/MD/CSV/JSON export.</td>
        <td>12 E2E flows</td>
      </tr>
      <tr>
        <td>Virtual environment &amp; strict containment</td>
        <td><code>SandboxGuard</code> blocks system/home roots &amp; symlinks, requires
          <code>.odyssey_sandbox</code>, checks cross-OS VM markers, and snapshots via SHA-256.</td>
        <td>Negative tests</td>
      </tr>
    </tbody>
  </table>

  <div class="callout">
    <strong>Core P0 Safety Invariant:</strong> Odyssey operates 100% offline with zero OS
    persistence, zero network/C2 traffic, zero privilege escalation, and classical classroom
    ciphers only. Default mode is <code>non-destructive</code>; optional
    <code>reversible-replace</code> captures a verified SHA-256 snapshot before touching any file.
  </div>

  <div class="page-break"></div>
  <h2>2. System Architecture &amp; End-to-End Workflows</h2>
  <p>
    Shared safety, cryptographic, and multi-format document primitives are isolated cleanly from
    the simulator, antivirus engine, and cross-platform UIs.
  </p>
  <div class="diagram">{arch}</div>
  <div class="diagram">{flow}</div>

  <h2>3. Cryptology Techniques &amp; Heuristic Cryptanalysis</h2>
  <table>
    <thead>
      <tr>
        <th>Cipher</th><th>Mechanism</th><th>Key Space</th><th>Cryptanalytic Weakness</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Caesar / ROT13</strong></td>
        <td><code>E(x) = (x + k) mod 26</code> (<code>k &isin; 1..25</code>; ROT13: 13).</td>
        <td>25 shifts</td>
        <td>Broken via brute force and English chi-squared frequency scoring.</td>
      </tr>
      <tr>
        <td><strong>Atbash</strong></td>
        <td>Alphabet mirror: <code>E(x) = 25 - x</code> (<code>A&harr;Z</code>).</td>
        <td>1 mapping</td>
        <td>Zero key secrecy; flagged instantly by mirrored frequency test.</td>
      </tr>
      <tr>
        <td><strong>Baconian</strong></td>
        <td>5-bit <code>A</code>/<code>B</code> tokens with hex-escaped punctuation.</td>
        <td>Fixed table</td>
        <td>5-char binary alphabet detected at 95% confidence by pattern ratio.</td>
      </tr>
      <tr>
        <td><strong>Substitution</strong></td>
        <td>Keyword-derived 26-letter permutation (default: <code>ODYSSEY</code>).</td>
        <td>26! &approx; 4&times;10<sup>26</sup></td>
        <td>Preserves letter multiplicities; retains English-like IoC (&ge;0.052).</td>
      </tr>
      <tr>
        <td><strong>Vigen&egrave;re</strong> <em>(ext.)</em></td>
        <td>
          Repeating shifts: <code>E<sub>i</sub>(x) = (x + k<sub>i mod m</sub>) mod 26</code>.
        </td>
        <td>26<sup>m</sup></td>
        <td>Flattens frequencies (IoC &approx; 0.044); key length via Friedman column-IoC.</td>
      </tr>
    </tbody>
  </table>
  <div class="callout">
    <strong>Friedman IoC &amp; Key-Length Estimation:</strong> <code>odyssey.crypto.detector</code>
    computes <code>IoC = &Sigma;n<sub>i</sub>(n<sub>i</sub>-1) / N(N-1)</code>. Substitution
    preserves plaintext IoC (<code>0.0596</code>), distinguishing it from polyalphabetic
    Vigen&egrave;re (<code>0.0447</code>), where <code>estimate_vigenere_key_length()</code>
    averages coset IoC across <code>k &isin; 2..12</code> and estimates <code>~7</code> for
    <code>ODYSSEY</code>.
  </div>

  <div class="page-break"></div>
  <h2>4. Desktop Workbench Visual Evidence (PySide6 Qt 6)</h2>
  <div class="figure-grid">
    <figure>
      <img src="{shot_dark}" alt="Scanner and Monitor Dark Theme" />
      <figcaption>
        Figure 1 — Scanner &amp; Monitor (Aegean Obsidian): KPIs, live filter counts,
        Finding Cards, Visual Summary inspector, Protected Sandbox Pill, and Toast.
      </figcaption>
    </figure>
    <figure>
      <img src="{shot_cipher}" alt="Cipher Lab Frequency Analysis" />
      <figcaption>
        Figure 2 — Cipher Lab: Vigen&egrave;re encryption, live IoC (0.0447), estimated
        key length (~7), and QPainter A–Z frequency chart vs. English baseline.
      </figcaption>
    </figure>
  </div>

  <div class="page-break"></div>
  <div class="figure-grid">
    <figure>
      <img src="{shot_light}" alt="Simulator Studio Light Theme" />
      <figcaption>
        Figure 3 — Simulator Studio (Marble Parchment Light): Custom vector-chevron dropdowns,
        ModernCheckBox controls, SegmentedBar mode switch, and Visual Summary cards.
      </figcaption>
    </figure>
    <figure>
      <img src="{shot_settings}" alt="Settings and 6 WCAG Themes" />
      <figcaption>
        Figure 4 — Persistent Settings: 6 WCAG AA+ theme swatch cards, animated ToggleSwitch
        controls, 90%–140% font scaling, and OS-native preferences storage.
      </figcaption>
    </figure>
  </div>

  <div class="page-break"></div>
  <h2>5. Verification, Security Controls &amp; 3-OS CI Evidence</h2>
  <ul>
    <li><strong>Deterministic Verification Gate (<code>scripts/verify.py</code>):</strong> Enforces
      <code>&le;500</code> physical lines per module, bundled assets, Markdown link integrity,
      <code>ruff format</code>, <code>ruff check</code>, <code>mypy --strict</code> (0 errors,
      0 <code># type: ignore</code> across 90 files), and <code>pytest -W error</code>.</li>
    <li><strong>Automated Test Suite (59/59 passing):</strong> Covers all 5 ciphers, Substitution
      &amp; Vigen&egrave;re cryptanalysis, <code>SandboxGuard</code> escape/symlink rejection,
      5 MiB file &amp; OpenDocument ZIP-bomb size caps, SHA-256 snapshot/quarantine tamper checks,
      legacy v2.2 regression recovery, 12 CLI E2E flows, and headless Qt 6 UI suites.</li>
    <li><strong>Cross-Platform GitHub Actions CI (6/6 passing):</strong> Verified green on
      <code>ubuntu-latest</code>, <code>macos-latest</code>, and <code>windows-latest</code> across
      Python 3.10 and 3.12, plus automated PyInstaller release packaging.</li>
  </ul>

  <h2>6. Ethical Reflection &amp; Responsible Disclosure</h2>
  <p>
    Developing both a simulated threat and its companion defense reinforces a core principle of
    Information Assurance: <strong>studying offensive mechanics is ethical only when bounded by
    informed consent, technical containment, and defensive intent.</strong>
  </p>
  <ol>
    <li><strong>Hard Containment Over Trust:</strong> <code>SandboxGuard</code> programmatically
      blocks system/home roots and symlinks, enforces <code>.odyssey_sandbox</code> markers, and
      captures SHA-256 pre-run snapshots before any file replacement.</li>
    <li><strong>Legal Compliance (RA 10175):</strong> Under the Philippine <em>Cybercrime
      Prevention Act of 2012 (Republic Act No. 10175)</em>, unauthorized access and data
      interference are criminal offenses. Odyssey remains offline, non-persistent, and strictly
      confined to authorized academic sandboxes.</li>
    <li><strong>Cryptographic Literacy:</strong> Watching statistical cryptanalysis break classical
      ciphers immediately illustrates why production systems require vetted authenticated
      encryption (e.g., AES-GCM, ChaCha20-Poly1305) rather than obscurity.</li>
    <li><strong>Defense-in-Depth:</strong> Layering filename indicators, static signatures,
      heuristic cryptanalysis, file-size DoS caps, SHA-256 verification, and real-time monitoring
      mirrors production Endpoint Detection &amp; Response (EDR) engineering.</li>
  </ol>

  <footer>
    {esc(APP_NAME)} v{esc(APP_VERSION)} &bull; {esc(INSTITUTION)} ({esc(COURSE_NAME)}) &bull;
    Rhence Bryan G. Tavera &amp; Miguel Harvey N. Velasco
  </footer>
</body>
</html>
"""


def _find_browser() -> str | None:
    for candidate in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def main() -> int:
    """Render docs/Odyssey-Security-Lab-Project-Report.pdf."""
    browser = _find_browser()
    if browser is None:
        print("Error: google-chrome or chromium is required to render the PDF.", file=sys.stderr)
        return 1

    html_content = build_report_html()
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "project_report.html"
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
