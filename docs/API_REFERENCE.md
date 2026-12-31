# API & CLI Reference — Odyssey Security Lab

## 1. Command-Line Interfaces

### `odyssey-lab`

```text
odyssey-lab [--version] [--target DIR] [--quarantine-dir DIR]
            [--theme {dark,spartan,cypress,light,daylight,high-contrast}]
            [--backend {auto,qt,tk}] [--reduce-motion]
```

Launches the unified 7-view **PySide6 (Qt 6)** desktop workbench by default (`--backend auto`), falling back seamlessly to the Tkinter Sidebar Dashboard (`--backend tk`) or interactive CLI when headless. Equivalent to `python -m odyssey`.

### `odyssey-sim`

```text
odyssey-sim [--version] [--target DIR] [--init-sandbox] [--seed-samples] [--recursive]
            [--cipher {rot13,caesar,atbash,baconian,substitution,vigenere}]
            [--shift INT] [--key WORD]
            [--mode {non-destructive,reversible-replace}]
            [--popups] [--max-popups INT] [--lock-seconds FLOAT]
            [--no-infect] [--no-gui]
            [--yes-sandbox-consent] [--allow-non-vm] [--json]
```

| Flag | Default | Description |
|---|---|---|
| `--target` | `odyssey_test_environment` | Sandbox directory to operate within. |
| `--init-sandbox` | `False` | Create directory and write `.odyssey_sandbox` guard marker. |
| `--seed-samples` | `False` | Populate benign sample `.txt`, `.md`, `.csv`, `.py` files. |
| `--cipher` | `rot13` | Classical cipher: `rot13`, `caesar`, `atbash`, `baconian`, `substitution`, or `vigenere`. |
| `--shift` | `13` | Shift (`1..25`) when `--cipher caesar`. |
| `--key` | `ODYSSEY` | Keyword when `--cipher substitution` or `--cipher vigenere`. |
| `--mode` | `non-destructive` | `non-destructive` keeps originals untouched; `reversible-replace` creates a SHA-256 snapshot first. |
| `--json` | `False` | Emit machine-readable JSON `SimulationReport`. |

### `odyssey-av`

```text
odyssey-av [--version] [--quarantine-dir DIR] [scan | watch | recover | quarantine | gui]
```

- `odyssey-av scan --target DIR [--target DIR2 ...] [--quarantine-dir DIR] [--json] [--report-json FILE] [--report-csv FILE] [--report-md FILE] [--report-html FILE]`
- `odyssey-av watch --target DIR [--quarantine-dir DIR] [--interval FLOAT] [--duration FLOAT] [--json]`
- `odyssey-av recover --target DIR [--quarantine-dir DIR] [--quarantine-threats] [--no-snapshot-restore] [--keep-artifacts] [--yes] [--json]`
- `odyssey-av quarantine list [--quarantine-dir DIR] [--json]`
- `odyssey-av quarantine restore <quarantine_id> [--quarantine-dir DIR] [--destination PATH] [--overwrite]`
- `odyssey-av quarantine purge [<quarantine_id> | --all] [--quarantine-dir DIR]`
- `odyssey-av gui [--target DIR] [--quarantine-dir DIR] [--theme {dark,spartan,cypress,light,daylight,high-contrast}] [--backend {auto,qt,tk}] [--reduce-motion]`

Running `odyssey-av` with no subcommand starts the interactive CLI menu.

---

## 2. Python Package Modules (`odyssey`)

| Module | Primary Symbols | Purpose |
|---|---|---|
| `odyssey.crypto` | `CaesarCipher`, `ROT13Cipher`, `AtbashCipher`, `BaconianCipher`, `SubstitutionCipher`, `VigenereCipher`, `compute_index_of_coincidence`, `compute_letter_frequencies`, `estimate_vigenere_key_length`, `create_cipher`, `detect_cipher` | Classical encryption/decryption and statistical/pattern cryptanalysis (including Substitution & Vigenère key-length estimation). |
| `odyssey.safety` | `SandboxGuard`, `SandboxSecurityError`, `SnapshotManager`, `detect_virtual_environment`, `request_educational_consent` | Path confinement, symlink blocking, SHA-256 snapshots, cross-OS VM detection, consent gate. |
| `odyssey.documents` | `DocumentProcessor`, `DocumentCapabilities`, `get_document_capabilities` | Plain text/code/RTF (32 types), built-in OpenDocument (`.odt`, `.ods`, `.odp`), and optional `.docx`, `.pdf` (`pypdf`), `.xlsx`, `.pptx` handling. |
| `odyssey.simulator` | `OdysseySimulator`, `seed_sample_files` | Sandboxed phased simulation engine (flat or `--recursive`). |
| `odyssey.antivirus` | `AntivirusScanner`, `AntivirusRemediator`, `QuarantineManager`, `SandboxWatcher`, `SignatureDatabase` | Multi-layer detection, real-time monitoring, cross-device quarantine, and order-safe recovery. |
| `odyssey.reporting` | `export_html_report`, `export_markdown_report`, `export_csv_report`, `export_json_report` | Standalone XSS-safe HTML5 (with SVG emblem), Markdown, CSV, and JSON forensic reports. |
| `odyssey.qt_gui` | `OdysseyQtWindow`, `launch_qt_workbench`, `FindingCardList`, `VisualSummaryPanel`, `FrequencyChartWidget`, `build_qss` | Flagship native PySide6 (Qt 6) 7-view Sidebar Dashboard with rich cards, QPainter charts, and all 6 WCAG AA+ themes. |
| `odyssey.gui` | `OdysseyWorkbenchGUI`, `GuiController`, `MotionManager`, `THEMES`, `contrast_ratio` | Zero-dependency Tkinter 7-view Sidebar Dashboard fallback with WCAG AA+ themes. |
| `odyssey.config` | `UserPreferences`, `load_preferences`, `save_preferences`, `default_config_path` | Cross-OS persistent JSON preferences (`~/.config`, `~/Library`, `%APPDATA%`). |
| `odyssey.assets` | `get_logo_svg`, `get_icon_png_path`, `get_ico_path` | Bundled Trojan-Shield branding assets (`SVG`, `PNG`, `ICO`). |
| `odyssey.models` | `SimulationConfig`, `SimulationReport`, `ScanReport`, `ThreatFinding`, `RecoveryReport`, `QuarantineRecord` | Typed immutable/structured domain dataclasses. |
