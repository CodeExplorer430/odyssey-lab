<p align="center">
  <img src="docs/assets/odyssey_logo.png" alt="Odyssey Security Lab Trojan-Shield Emblem" width="148" />
</p>

<h1 align="center">Odyssey Security Lab (<code>odyssey-lab</code>)</h1>

<p align="center">
  <strong>Cross-Platform Educational Malware Simulator, Classical Cryptanalysis Lab &amp; Antivirus Workbench</strong><br/>
  National Teachers College (NTC) &bull; PC7: Information Assurance and Security 1 &bull; Windows &bull; macOS &bull; Linux
</p>

<p align="center">
  <a href="https://github.com/CodeExplorer430/odyssey-lab/actions/workflows/ci.yml"><img src="https://github.com/CodeExplorer430/odyssey-lab/actions/workflows/ci.yml/badge.svg" alt="Verify Odyssey Security Lab CI" /></a>
  <a href="https://github.com/CodeExplorer430/odyssey-lab/releases/tag/v4.1.3"><img src="https://img.shields.io/badge/release-v4.1.3-d4af37?style=flat" alt="Release v4.1.3" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab?style=flat" alt="Python 3.10+" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-14b8a6?style=flat" alt="MIT License" /></a>
</p>

> **Academic Safety Notice**: Built exclusively for cybersecurity education inside an isolated virtual machine or sandbox directory. Implements only classical classroom ciphers (Caesar/ROT13, Atbash, Baconian, Substitution, Vigenère) and enforces hard sandbox confinement with zero permanent data loss.

---

## Live Demo

### Desktop Sidebar Dashboard (`odyssey-lab`)

Launch the modern native **PySide6 (Qt 6)** 7-view desktop workbench on Windows, macOS, or Linux (automatically falls back to the Tkinter Sidebar Dashboard when Qt is not installed, or interactive CLI when headless):

```bash
odyssey-lab
# or: python -m odyssey
# optional backend override: odyssey-lab --backend {auto,qt,tk}
```

<p align="center">
  <img src="docs/assets/gui_dark_preview.png" alt="Odyssey Security Lab — Qt 6 Sidebar Dashboard (Aegean Obsidian)" width="96%" />
  <br/>
  <em>Aegean Obsidian (Dark) — Native Qt 6 Sidebar Dashboard, Rich Finding Cards, Severity Pills, Visual Summary Cards &amp; Floating Toast</em>
</p>

<p align="center">
  <img src="docs/assets/gui_cipher_lab_preview.png" alt="Odyssey Security Lab — Cipher Lab & Interactive Frequency Chart" width="96%" />
  <br/>
  <em>Interactive Cipher Lab — Vigenère Encryption, Live Index of Coincidence (0.0447), Heuristic Auto-Detector &amp; Hoverable QPainter A–Z Frequency Chart</em>
</p>

<details>
<summary><strong>Preview Settings (6 Themes) &amp; Marble Parchment Light Theme</strong></summary>
<p align="center">
  <img src="docs/assets/gui_settings_preview.png" alt="Odyssey Security Lab — Settings & 6 Theme Swatches" width="96%" />
  <br/><br/>
  <img src="docs/assets/gui_light_preview.png" alt="Odyssey Security Lab — Simulator Studio (Marble Parchment Light Theme)" width="96%" />
</p>
</details>

### End-to-End CLI Walkthrough

```bash
# 1. Run non-destructive (or snapshot-backed reversible-replace) simulation inside an isolated sandbox
odyssey-sim --target ./odyssey_test_environment --init-sandbox --seed-samples --cipher vigenere --key ODYSSEY

# 2. Scan sandbox & export standalone HTML, Markdown, CSV, and JSON forensic reports
odyssey-av scan --target ./odyssey_test_environment \
  --report-html ./forensic_report.html \
  --report-md ./forensic_report.md \
  --report-csv ./forensic_report.csv \
  --report-json ./forensic_report.json

# 3. Monitor a sandbox in real time (cross-platform polling watcher)
odyssey-av watch --target ./odyssey_test_environment --interval 0.75

# 4. Recover, decrypt, disinfect, restore SHA-256 snapshots & quarantine threats
odyssey-av recover --target ./odyssey_test_environment --quarantine-threats

# 5. Inspect, SHA-256-verify restore, or purge quarantined items
odyssey-av quarantine list
odyssey-av quarantine restore <quarantine_id>
odyssey-av quarantine purge --all
```

Sample CLI scan & recovery output:

```text
Odyssey Security Lab — Antivirus Scan Report
============================================================
Scanned roots   : /tmp/odyssey_demo_sandbox
Files scanned   : 17
Encrypted found : 4
Infected found  : 4
Artifacts found : 5
Total findings  : 13

Odyssey Security Lab — Recovery Complete (0.01s)
  Snapshot restored : 0
  Files decrypted   : 0
  Files disinfected : 4
  Locked restored   : 0
  Artifacts removed : 5
  Quarantined       : 8

No threats detected. Target directory is clean.
```

---

## Why "Odyssey"?

Named by **Rhence Bryan G. Tavera** after Homer's ancient Greek epic, *The Odyssey*, where Odysseus devised the **Trojan Horse**—the historical origin of the term *Trojan* in cybersecurity. Our custom emblem pairs the Trojan Horse silhouette inside a Greek Hoplite defense shield to reflect both halves of Information Assurance: studying threat mechanics responsibly to engineer resilient defenses.

---

## Key Capabilities

- **Modern Native Qt 6 Desktop Dashboard (`odyssey-lab` v4.1.3)**:
  1. **Scanner & Monitor**: Animated KPI cards, searchable & live-count filter-chip **Finding Cards** (`All`, `High`, `Encrypted`, `Infected`, `Artifacts`) with severity pills & inline SHA-256 copy, one-click **Analyze in Cipher Lab** handoff, **Visual Summary Cards / Structured Tree / Syntax-Highlighted Raw JSON** inspector, color-coded Activity & Watch Log, real-time Watch toggle, and HTML/Markdown/CSV/JSON report export.
  2. **Quarantine Vault**: Rich **Quarantine Cards** with human-readable timestamps, inline Copy SHA, and SHA-256 tamper-checked Restore and Purge (`shutil.move` cross-device safe) with instant sidebar badge sync.
  3. **Simulator Studio**: Custom vector-chevron dropdowns, checkmark `ModernCheckBox` controls, unified `SegmentedBar` safety mode switch, optional safe educational popup preview, `--recursive` support, and structured Visual Summary run cards.
  4. **Cipher Lab**: Interactive encrypt/decrypt across all 5 classical ciphers, live **Index of Coincidence (IoC)**, automatic heuristic detection (Caesar/ROT13, Atbash, Baconian, **Monoalphabetic Substitution**, and **Vigenère with Friedman key-length estimation**), and anti-aliased hoverable `QPainter` A–Z frequency chart.
  5. **Inspector & Snapshots**: Live OS/Python/VM status, expanded document format readiness (32 text/code/RTF formats, built-in stdlib `.odt`/`.ods`/`.odp` with bounded ZIP-bomb stream cap, optional `.docx`/`.pdf`/`.xlsx`/`.pptx`), and `.odyssey_snapshot/` restore cards.
  6. **Settings**: Persistent OS-native preferences (`settings.json`), preferred & recent sandbox directories, **6 WCAG AA+ visual theme swatch cards**, animated `ToggleSwitch` controls, font scaling (`90%–140%`), Reduce Motion, and toast notification toggle.
  7. **About Odyssey**: Project lore, NTC attribution, safety guarantees, and full keyboard shortcuts.
- **Native Qt 6 Polish & Fast Keyboard Ergonomics**: Collapsible scale-responsive sidebar (`Ctrl+B`, persisted), **`Ctrl+K` Command Palette**, TopBar **Sandbox Guard Pill** (`Protected` / `Unmarked` / `Missing`), anti-aliased vector stroke icons, native dropdowns, thin themed scrollbars, auto-hiding status progress bar, `QtArcSpinner`, and automatic fallback to the Tkinter Sidebar Dashboard (`--backend tk`) or interactive CLI when headless.
- **All 5 Classical Ciphers**: Caesar (`shift 1–25`), ROT13, Atbash, Baconian (lossless 5-bit A/B), Substitution, and Vigenère, backed by statistical/pattern cryptanalysis (`odyssey.crypto.detector`).
- **Strict P0 Safety Architecture**: `SandboxGuard` canonical path confinement, symlink rejection, system/home root blocklist, `.odyssey_sandbox` marker enforcement, read-only cross-OS VM detection, and mandatory SHA-256 snapshots in `reversible-replace` mode.
- **Cross-Platform Packaging**: Pure Python `>=3.10` stdlib core (zero mandatory runtime deps), optional `[gui]` extra (`PySide6-Essentials>=6.7.0`), optional `[documents]` extra (`python-docx`, `pypdf`, `openpyxl`, `python-pptx`), PyInstaller spec (`packaging/odyssey.spec`), and ready-to-use Windows/macOS/Linux launchers.

---

## Installation

### Using `uv` (Recommended)

```bash
uv venv
uv pip install -e ".[documents,gui]"
```

For contributors and verification gates:

```bash
uv pip install -e ".[dev,documents,gui]"
```

### Standard `pip` (Windows / macOS / Linux)

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -e ".[documents,gui]"
```

---

## Verification & Quality Gates

Run the deterministic local verification gate (mirrored identically in GitHub Actions across `ubuntu-latest`, `macos-latest`, and `windows-latest`):

```bash
uv run --no-sync python scripts/verify.py
```

Verifies zero errors and zero warnings across:
1. First-party Python file-size ceiling (`<= 500` physical lines)
2. Bundled branding assets & package markers (`odyssey_logo.svg`, PNG/ICO icons, `py.typed`, `LICENSE`, `CHANGELOG.md`)
3. Internal Markdown relative link integrity
4. `ruff format --check` and `ruff check`
5. `mypy --strict`
6. `pytest -W error -v`

---

## Documentation & Academic Deliverables

- [Architecture & Mermaid Flowcharts](docs/ARCHITECTURE.md)
- [NTC PC7 Project Report (Markdown)](docs/PROJECT_REPORT.md) | [Printable Project Report (PDF)](docs/Odyssey-Security-Lab-Project-Report.pdf)
- [PC7 Oral Defense Slide Deck (PDF)](docs/Odyssey-Security-Lab-Defense-Deck.pdf) | [5–10 Minute Demo Script](docs/DEMO_SCRIPT.md)
- [API & CLI Reference](docs/API_REFERENCE.md)
- [Cross-Platform Packaging & Launchers](docs/PACKAGING.md)
- [Original NTC Course Specification (PDF)](docs/reference/ntc-pc7-ias1-project-specification.pdf)
- [Changelog](CHANGELOG.md) | [MIT License](LICENSE) | [Engineering Contract (AGENTS.md)](AGENTS.md)

## Academic Attribution

- **Course**: PC7 — Information Assurance and Security 1
- **Institution**: National Teachers College (NTC)
- **Student / Project Owner**: Rhence Bryan G. Tavera (BSIT)
- **Engineering Mentor / Contributor**: Miguel Harvey N. Velasco
- **License**: [MIT](LICENSE) (Educational Use Only)
