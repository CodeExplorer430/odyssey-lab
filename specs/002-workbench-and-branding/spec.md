# Spec 002 — Odyssey Workbench, Branding & Optional Features

**Spec ID:** `002-workbench-and-branding`  
**Status:** Approved  
**Predecessor:** `specs/001-odyssey-consolidation` (sealed)

## Requirements

| Req ID | Requirement | Acceptance Criterion |
|---|---|---|
| REQ-11 | Custom Odyssey Trojan-Shield emblem & multi-OS icons | Bundled `odyssey_logo.svg`, `odyssey_logo.png`, `odyssey_icon_64.png`, `odyssey_icon_256.png`, `odyssey.ico` verified in `scripts/verify.py`. |
| REQ-12 | Unified accessible animated Workbench GUI (`odyssey-lab`) | 6 tabs (Scanner, Simulator Studio, Cipher Lab, Quarantine, Inspector, About), 3 WCAG AA+ themes (`>=4.5:1` contrast tested), smooth `root.after` animations + Reduce Motion toggle, keyboard shortcuts, font scaling, every GUI module `<=500` lines. |
| REQ-13 | Vigenère cipher + Index of Coincidence | Lossless round-trip Vigenère, IoC calculation, letter-frequency distribution, polyalphabetic heuristic hint. |
| REQ-14 | Real-time sandbox monitor (`odyssey-av watch` + GUI toggle) | Cross-platform polling watcher detects create/modify/delete and flags Odyssey artifacts cleanly. |
| REQ-15 | Rich forensic report exports (HTML, Markdown, JSON) | Standalone HTML embeds SVG logo and safely HTML-escapes untrusted filenames; Markdown/JSON exports verified. |
| REQ-16 | Standalone packaging & cross-OS launchers + hygiene fixes | `packaging/odyssey.spec`, Windows/macOS/Linux launchers, `LICENSE`, `CHANGELOG.md`, `py.typed`, `--recursive` simulator mode, Office/PDF tests, README visual demo with screenshots. |
