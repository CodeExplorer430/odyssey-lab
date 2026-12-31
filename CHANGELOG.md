# Changelog

All notable changes to **Odyssey Security Lab (`odyssey-lab`)** are documented here.

## [4.2.0] - 2026-12-31

### Added
- **Granular Per-File Progress & Cooperative Cancellation**: Added optional `progress_cb` and `cancel_event` to `AntivirusScanner.scan()`, `AntivirusRemediator.recover()`, and `OdysseySimulator.run()`, plus `cancelled: bool` on all three report models and a live **Cancel** button in both Qt 6 (`StatusBarWidget`) and Tkinter (`StatusBar`) status bars that stops at safe phase/file boundaries while preserving unlock and manifest invariants.
- **GUI Simulator Non-VM Confirmation Guard**: Cached read-only environment detection (`detect_virtual_environment()`) in both Qt 6 (`SimulatorView`) and Tkinter (`SimulatorTab`) now prompts an explicit confirmation modal when running outside a detected virtual machine, matching `odyssey-sim` CLI caution.
- **Tkinter Fallback Parity**: Added the top-bar **Sandbox Guard Status Badge** (`Protected` / `Unmarked` / `Missing`), one-click **Analyze in Cipher Lab** handoff from `ScannerTab`, and the **Preview educational popup** toggle in `SimulatorTab`.
- **Windows Companion Console Binary (`odyssey-cli.exe`)**: Updated `packaging/odyssey.spec` and `.github/workflows/release.yml` so the Windows standalone archive ships both `odyssey-lab.exe` (windowed GUI, no console flash) and `odyssey-cli.exe` (`console=True` sharing bundled DLLs for full PowerShell/CMD stdout).
- **Dynamic PDF Metrics & Verifier Hygiene**: Added `collect_repo_metrics()` to `scripts/_pdf_utils.py` so both academic PDFs pull live test and Mypy module counts automatically; extended `scripts/verify.py` with `check_line_endings()` (LF / `.bat` CRLF) and HTML `<img src>` / `AGENTS.md` / `CHANGELOG.md` link validation; added `coverage` and `install-packaging` targets to `Makefile`.

### Performance & Maintainability
- **25× Faster Heuristic Cipher Detection & Precomputed Vigenère**: Replaced 26× full-string Caesar/Atbash decryption in `crypto/detector.py` with a single $O(N)$ 26-letter frequency histogram + $O(26)$ index rotation (decrypting only the winning candidate once) and precomputed per-key-position lookup tables in `crypto/vigenere.py`.
- **Single-Walk Remediation & `os.scandir` Watcher**: Collapsed `AntivirusRemediator.recover()`'s three post-snapshot directory walks into a single `_classify_sandbox_files()` pass and migrated `SandboxWatcher._capture_state()` to recursive `os.scandir()`.
- **Paginated Qt Card Lists**: Added 100-item incremental batching (`Show 100 More` / `Show All`) to `FindingCardList` and `QuarantineCardList` for smooth rendering at 1,000+ entries.
- **Zero Advisory Line-Count Warnings (`<= 400` Lines)**: Split all 9 oversized `src/` modules (`remediation.py`, `stylesheet.py`, `workbench.py`, `chrome.py`, `window.py`, `av_cli.py`, `engine.py`, `summary_panel.py`, `view_settings.py`) plus `scanner.py` into focused sibling helpers so `scripts/verify.py` reports **0 `[WARN]` lines**.
- **Launchers & Governance Sync**: Added `--extra gui --extra documents` to the `uv run` fallback across all 4 launchers, documented the Linux `.desktop` `PATH` requirement in `docs/PACKAGING.md`, updated `.specify/memory/constitution.md` to v2.0, and marked `specs/001-odyssey-consolidation` as a completed v3.0 historical archive.

## [4.1.3] - 2026-12-31

### Fixed
- **Safety, DoS Caps & Quarantine Efficiency**: Confined recovery output paths (`_recover_docx`, `_recover_text`) and unlock targets (`_unlock_files`) through `SandboxGuard.assert_confined()`, filtered oversized files (`> MAX_CONTENT_SCAN_BYTES`) before `SnapshotManager.create_snapshot()`, merged `INFECTION_MANIFEST_FILE` across runs and confined loaded manifest keys, added decompressed archive & char caps to DOCX/PDF/PPTX extraction and Cipher Lab handoff, optimized `QuarantineManager.purge_all()` from $O(N^2)$ to $O(N)$, and used `SYSTEMDRIVE`/`PROGRAMFILES` in Windows VM detection.
- **Forensic Report Print & Markdown Hardening**: Overrode `:root` variables and badge/banner ink colors in HTML `@media print` (eliminating white-on-white printed KPIs), neutralized `\r`/`\n`/`` ` ``/`|` in GFM table cells and roots, and used dynamic code-fence length for `decrypted_payload`.
- **Qt 6 & Tkinter Polish + Module Headroom**: Fixed `QtLabWorker` watch stop/restart race and late event leak, removed nested `QScrollArea` in `QuarantineView` and normalized UTC timestamps, fixed `VisualSummaryPanel` tree parent-key filtering and single-pass `JsonSyntaxHighlighter`, debounced card search with `setUpdatesEnabled` and short-circuit `FindingCard.set_selected`, cleared `QIcon` cache on `aboutToQuit`, rejected Unicode digits (`"²"`) and caught `OSError` on sandbox init, fixed Tkinter `ToastManager` `<Leave>` timer leak & `ArcSpinner` destroy guard, added disabled `TEntry` theme map, cached VM detection in Tk `InspectorTab`, fixed Tk `FrequencyChartCanvas` animation deduplication, extracted `qt_gui/views_factory.py` and `install_tk_window_icon` for clean `< 480`-line headroom, and synced docs & PDFs (`75` tests, `92` mypy files).

## [4.1.2] - 2026-12-31

### Fixed
- **Qt 6 Animation Crash (`DeleteWhenStopped`)**: Cleared finished `QAbstractAnimation` references and guarded `.stop()` across `SidebarWidget`, `ToggleSwitch`, `AnimatedMetricCard`, `FadeStackedWidget`, and `FrequencyChartWidget`, preventing `RuntimeError: Internal C++ object already deleted` on repeated triggers with default `reduce_motion=False`.
- **Command Palette & Qt/Tk UX Polish**: Prevented double action execution in `CommandPaletteDialog`, added blur auto-dismiss and single-instance tracking, fixed `QPushButton:focus` specificity overrides, cleared stale Scanner selection & Tkinter findings after recovery, debounced Settings text-scale slider & cached VM probes, synced TopBar sandbox picker with Settings, fixed disabled Shift `ValueError` in Cipher Lab, fixed log export error toast level, added busy-state guards on shortcuts, and fixed 140% scale text clipping.
- **Light-Theme WCAG 2.1 AA Contrast**: Darkened `medium` (`#92400E`) and `ok` (`#166534`) in `light` and `daylight` themes (`>= 5.5:1` on `card` and `bg`) and expanded WCAG contrast tests across all severity tokens.
- **Core Safety, Recovery & Cryptanalysis Hardening**: Added `SandboxGuard(..., require_marker=False)` root protection to `AntivirusRemediator.recover()`, preserved snapshots & logged errors on partial backup tampering or missing `sha256`, fixed `SandboxGuard.assert_confined()` macOS `/tmp` self-check & internal symlink-loop traversal, deferred `--init-sandbox` folder creation until after consent/VM gates, fixed `KeyError` on `'ß'`/PDF ligatures (`ﬁ`/`ﬂ`) and 2-letter Vigenère classification in `crypto/detector.py`, guarded `_recover_docx()` exceptions/size cap, prevented binary stem-collision overwrite & line-1 indentation stripping in `_recover_text()`, added nested-brace RTF destination stripping, PPTX table extraction, and XLSX char cap.
- **Packaging, Launchers & Docs**: Added `collect_data_files("docx")` and `collect_data_files("pptx")` to `packaging/odyssey.spec`, fixed all 4 cross-OS launchers (`.venv` -> `PATH` -> `uv run` -> `python -m odyssey`), added `--version` to Windows release smoke test, normalized `README.md` to LF and `.bat` CRLF / `.ico` binary in `.gitattributes`, refactored PDF scripts below 400 lines, and synchronized both NTC PDFs (`72` tests, `91` mypy files).

## [4.1.1] - 2026-12-31

### Security & Safety Hardening
- **CSV Formula Injection Protection (CWE-1236)**: Sanitized spreadsheet formula prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`) in `export_csv_report()`.
- **Sandbox, Snapshot, Quarantine & Remediation Confinement**: Fixed macOS `/tmp -> /private/tmp` ancestor symlink false-rejection in `SandboxGuard.assert_confined()`, expanded `_is_forbidden_sandbox_root()` to block OS system subdirectories, verified snapshot SHA-256 digests *before* copying in `SnapshotManager.restore_snapshot()`, rejected symlinks and silent overwrites in `QuarantineManager`, and hardened `AntivirusRemediator` to prune quarantine, skip symlinks, enforce `MAX_CONTENT_SCAN_BYTES`, confine manifest paths, and preserve encrypted files if recovery fails.
- **Document & Crypto Hardening**: Embedded `Cipher-Metadata` in `write_encrypted_docx()` for non-ROT13 orphan recovery, fixed RTF `\pard` extraction corruption, enforced bounded stream reads for OpenDocument ZIP-bomb protection, ensured `openpyxl` workbooks close cleanly in `finally:`, caught `OverflowError` in `BaconianCipher.decrypt()`, and fixed Windows host false-positives in VM detection.

### Accessibility, UI & Packaging Fixes
- **High-Contrast & Light WCAG Contrast Fix**: Replaced `#FFD700` `selection_bg` in High Contrast with `#1F2937` (10.5:1–14.7:1 AAA across all foreground tokens) and darkened Marble Parchment `accent` to `#735004` (5.2:1+ on `selection_bg`). Added `StrongFocus` + `Enter`/`Space` keyboard selection to `FindingCard` and `_ThemeSwatchCard` plus checked focus rings on `ModernCheckBox` and `ToggleSwitch`.
- **Headless CLI & Standalone Bundles**: Removed top-level `tkinter` imports from `odyssey-av`, `odyssey-lab`, and `qt_gui/stylesheet.py`; added `docx`, `pypdf`, `openpyxl`, `pptx` to PyInstaller `hiddenimports`; updated all 4 cross-OS launchers to prefer `.venv` or pass `uv run --no-sync`; pinned `ref:` on `workflow_dispatch` in `release.yml`.
- **Qt 6 & Tkinter Lifecycle + Parity**: Guarded `QtLabWorker` shutdown & progress reset on error, preserved Scanner badge/spinner when watch stops, cleared stale findings after recovery, switched `ModernLogView` to incremental append + auto-scroll, cleaned animation/dialog QObject leaks (`DeleteWhenStopped` / `WA_DeleteOnClose`), added `--version` to all 3 CLIs, merged duplicate `infected_copy`/`infected_file` findings, added same-stem simulator disambiguation & `os.replace` temp locks, and backfilled CSV export & auto-detect into the Tkinter fallback.

## [4.1.0] - 2026-12-30

### Added
- **Collapsible Scale-Responsive Sidebar (`Ctrl+B`)**: Collapses smoothly into a `68px` icon-only rail with tooltips and group dividers, persisted via `sidebar_collapsed` in `settings.json`, with expanded width scaling dynamically with UI text scale (`90%–140%`).
- **`Ctrl+K` Command Palette**: Frameless keyboard-driven launcher for instant fuzzy navigation across all 7 views, quick actions, and all 6 themes.
- **Custom Anti-Aliased Qt Controls**: `StyledComboBox` (vector chevron), `ModernCheckBox` (vector checkmark), animated `ToggleSwitch` pills, unified `SegmentedBar` tracks, live sidebar count/`LIVE` badges, and TopBar **Sandbox Guard Pill** (`Protected` / `Unmarked` / `Missing`).
- **Monoalphabetic Substitution Detection & Vigenère Key-Length Estimator**: Extended `odyssey.crypto.detector` with monoalphabetic substitution heuristics (`IoC >= 0.052` + chi-squared deviation) and Friedman column-IoC Vigenère key-length estimation (`estimate_vigenere_key_length()`).
- **Scanner → Cipher Lab Handoff & CSV Forensic Export**: One-click *Analyze in Cipher Lab* on encrypted/heuristic findings, `export_csv_report()` (`--report-csv` CLI + GUI menu), 5 MiB scanner content-size safety guard (`MAX_CONTENT_SCAN_BYTES`), and opt-in safe Qt educational popup preview in Simulator Studio.

### Fixed
- **Sidebar Brand Label Background Box**: Made chrome child container widgets transparent inside `#Sidebar`, `#TopBar`, and `#StatusBar`.
- **Cipher Lab Stale Detection Pill**: Automatically refreshes heuristic detection badge on Encrypt, Decrypt, Swap, and external ciphertext loads.
- **Toast & Inspector Polish**: Scoped `#ToastCard` borders so icons never draw colored rectangles, fixed multi-line stacked toast height & filename wrapping, made `clear_layout()` recursive (eliminating Inspector overlap & duplicate Refresh buttons), fixed Qt pill `border-radius: 10px`, and cleaned `QComboBox` popup borders.
- **Live Badge & Guard Sync**: Quarantine Restore/Purge and Simulator *Initialize & Seed Sandbox* immediately update Sidebar badges and TopBar Sandbox Guard Pill.

## [4.0.0] - 2026-12-29

### Added
- **Modern Native PySide6 (Qt 6) Desktop UI (`odyssey.qt_gui`)**: Optional `[gui]` extra (`PySide6-Essentials>=6.7.0`) delivering native HiDPI/Wayland/macOS/Windows rendering with automatic fallback to Tkinter (`--backend tk`) or interactive CLI.
- **Rich Finding & Quarantine Card Lists**: Replaced legacy Treeview/listbox tables with searchable, filter-chip-driven `FindingCardList` (`All`, `High`, `Encrypted`, `Infected`, `Artifacts`) featuring severity pills, metadata badges, and inline SHA-256 copy, plus `QuarantineCardList` with inline Restore and Purge actions.
- **Visual Summary Cards (`VisualSummaryPanel`)**: Replaced monospace ASCII summary dumps with native Qt key-value cards, counter badge grids, searchable `QTreeWidget`, and syntax-highlighted `Raw JSON`.
- **Anti-Aliased `QPainter` Frequency Chart & Vector Stroke Icons**: Hoverable A–Z bar tooltips vs. English baseline markers in Cipher Lab, plus crisp `1.75px` vector stroke iconography (`odyssey.qt_gui.icons`) across all 7 views.
- **Smooth Qt 6 Micro-Interactions**: `QtArcSpinner`, `AnimatedMetricCard`, `FadeStackedWidget`, and stacked `QtToastOverlay` notifications honoring Reduce Motion.
- **Backend Selection Flag**: Added `--backend {auto,qt,tk}` to `odyssey-lab` and `odyssey-av gui`.

## [3.2.0] - 2026-12-29

### Added
- **Left Sidebar Navigation Dashboard**: Replaced top tabs with a grouped vertical sidebar (`Defense` / `Lab Tools` / `System`), context-aware Sandbox Quick-Selector with recent directories, and dedicated **Settings** view.
- **6 Curated WCAG AA+ Themes**: Added *Spartan Forge*, *Midnight Cypress*, and *Attic Daylight* alongside *Aegean Obsidian*, *Marble Parchment*, and *High Contrast*, selectable via interactive swatch cards in Settings.
- **Human-Readable JSON & Log Viewers**: Added `ReadableDataViewer` (`Readable Summary | Structured Tree | Raw JSON`) and `ReadableLogViewer` (color-coded level filters, keyword search, export).
- **Persistent User Preferences (`odyssey.config`)**: Saves preferred & recent sandbox directories, theme, font scale, Reduce Motion, default cipher/mode, report view mode, and toast notifications in OS-native config paths.
- **Improved Progress & Notifications**: Determinate `0–100%` progress bar, smooth `ArcSpinner`, and non-blocking in-window `ToastManager` notifications.
- **Expanded File Format Support**: Built-in zero-dependency OpenDocument (`.odt`, `.ods`, `.odp`), `.rtf`, `.yaml`/`.yml`, `.xml`, `.toml`, `.ini`, `.sql`, `.tsv`, and 15+ source-code extensions.

### Fixed
- **Wayland/XWayland Ghost Dropdown Overlay**: Replaced `ttk.Combobox` with focus-guarded `SafeDropdown` (`tk.Menubutton` + `PopupRegistry` auto-dismiss on `<FocusOut>`/`<Unmap>`/`<Configure>`/`<Escape>`) and inline `SegmentedControl`.
- **Unstyled White Tk Scrollbars & Dark Checkbox Hover**: Replaced `ScrolledText` with `ThemedText` + styled `TScrollbar` and mapped dark `TCheckbutton` active backgrounds.
- **Author Attribution**: Updated contributor name to **Miguel Harvey N. Velasco**.

## [3.1.0] - 2026-12-29

### Added
- **Odyssey Branding & Multi-OS Icons**: Custom Trojan Horse inside Greek Hoplite Shield emblem (`odyssey_logo.svg`, `odyssey_logo.png`, `odyssey_icon_64.png`, `odyssey_icon_256.png`, `odyssey.ico`) bundled under `src/odyssey/assets/`.
- **Unified Desktop Workbench (`odyssey-lab` & `python -m odyssey`)**:
  - Six modern tabs: Antivirus Scanner & Results, Simulator Studio, Cipher Lab & Cryptanalysis Playground (live A–Z frequency chart + Index of Coincidence), Quarantine Management, Environment & Snapshot Inspector, and About Odyssey.
  - Three WCAG AA+ themes (`Aegean Obsidian` dark, `Marble Parchment` light, `High Contrast`).
  - Smooth `root.after` UX animations (KPI counter roll-ups, Canvas frequency-bar easing, scanning pulse) with a **Reduce Motion** accessibility toggle.
  - Accessibility shortcuts (`Ctrl+1..6`, `Ctrl+S`, `Ctrl+R`, `Ctrl+T`, `Ctrl+=/-`/`0`, `F1`), dynamic font scaling (`90%–140%`), tooltips, and status announcements.
- **Vigenère Cipher** (`odyssey.crypto.vigenere`) + **Index of Coincidence** & letter-frequency helpers (`odyssey.crypto.detector`).
- **Real-Time Sandbox Monitor** (`odyssey-av watch` CLI + live GUI watch toggle).
- **Rich Forensic Reports** (`odyssey.reporting`): Standalone styled HTML report (embedded SVG logo + XSS-safe escaping) and Markdown report alongside JSON.
- **Standalone Packaging & Launchers**: PyInstaller `packaging/odyssey.spec`, Windows/macOS/Linux launchers, and `docs/PACKAGING.md`.
- **Optional `--recursive` Sandbox Mode**: Opt-in recursive sandbox file discovery with per-level `SandboxGuard` symlink verification.
- **Open-Source Hygiene**: Root `LICENSE` (MIT), `CHANGELOG.md`, PEP 561 `py.typed`, expanded Office/PDF tests, and README visual demo with live GUI screenshots.

## [3.0.0] - 2026-12-29

### Added
- Consolidated repository under `src/odyssey/` with PEP 621 `pyproject.toml`, `.gitignore`, `.gitattributes`, and AI-Driven Software Engineering v4.0 governance (`AGENTS.md`, `constitution.md`, `specs/001-*`, `scripts/verify.py`, 3-OS CI matrix).
- Full cross-platform support (Windows, macOS, Linux) with `SandboxGuard`, SHA-256 `SnapshotManager`, read-only cross-OS VM detector, all 4 NTC classical ciphers (Caesar/ROT13, Atbash, Baconian, Substitution), and statistical/pattern heuristic detection.
- Deduplicated antivirus scanner, cross-device quarantine with SHA-256 verified restore/purge, order-safe remediation (with legacy v2.2 compatibility), and NTC academic documentation.

### Removed
- Monolithic legacy root `virus.py` and `antivirus.py`, abandoned `virus_project/` stubs, untracked Windows `.venv/`, tracked runtime logs, and unrelated PowerShell maintenance script.

## [2.2.0] - 2025-06-23

- Initial NTC PC7 finals submission (`virus.py`, `antivirus.py`) with ROT13 multi-document support on Windows 10.
