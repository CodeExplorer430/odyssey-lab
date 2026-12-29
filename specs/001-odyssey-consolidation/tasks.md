# Tasks — Spec 001: Odyssey Security Lab Consolidation

- [x] T01: Clean workspace clutter, drop legacy `virus.py`/`antivirus.py`, archive renamed reference PDF (`docs/reference/ntc-pc7-ias1-project-specification.pdf`).
- [x] T02: Add PEP 621 `pyproject.toml`, `.gitignore`, `.gitattributes`, `Makefile`, `scripts/verify.py`, and v4.0 governance files.
- [x] T03: Implement shared core (`constants`, `models`, `logging_utils`, `crypto/*`, `safety/*`, `documents/*`).
- [x] T04: Implement simulator (`simulator/engine.py`, `simulator/artifacts.py`) and antivirus (`antivirus/signatures.py`, `scanner.py`, `quarantine.py`, `remediation.py`).
- [x] T05: Implement cross-platform CLIs (`odyssey-sim`, `odyssey-av`) and thread-safe Tkinter GUI (`gui/av_gui.py`).
- [x] T06: Add comprehensive pytest suite (`tests/`) and 3-OS GitHub Actions CI (`.github/workflows/ci.yml`).
- [x] T07: Write synchronized documentation & NTC deliverables (`README.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/API_REFERENCE.md`).
- [x] T08: Execute `scripts/verify.py` and isolated E2E CLI smoke tests; reconcile Gate B1 evidence.
