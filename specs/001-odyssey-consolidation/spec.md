# Spec 001 — Odyssey Security Lab Consolidation & Cross-Platform Refactor

**Spec ID:** `001-odyssey-consolidation`  
**Status:** Completed (Historical v3.0 Baseline — superseded by v4.x; see `.specify/memory/constitution.md` and `CHANGELOG.md` for current v4.2.0 architecture)  
**Source Authority:** NTC PC7 PDF (`docs/reference/ntc-pc7-ias1-project-specification.pdf`) & User Decisions (2026-12-29)

## 1. Requirements Traceability

| Req ID | Source | Requirement | Acceptance Criterion |
|---|---|---|---|
| REQ-01 | NTC PDF §E1 | Non-destructive default virus simulation (duplication, bounded popup loop, temp lock/rename, activity logging) | Originals remain byte-identical in `non_destructive` mode; temp locks always unlock (including on interrupt). |
| REQ-02 | User Decision A3 | Optional `reversible_replace` mode backed by automatic pre-run sandbox snapshot | Pre-run SHA-256 snapshot stored under `<sandbox>/.odyssey_snapshot/`; AV restores byte-identical originals. |
| REQ-03 | NTC PDF §E1 + A3 | Support all 4 classical ciphers: Caesar/ROT13, Atbash, Baconian, Substitution | Lossless round-trip encrypt/decrypt + metadata persistence for all 4 ciphers. |
| REQ-04 | NTC PDF §E2 | Antivirus multi-layer scanner (filename/artifact patterns, signatures, document analysis, cipher heuristics) | Deduplicated single-pass scan, counter reset per run, accurate `document_types_scanned`, heuristic detection for Caesar/ROT13/Atbash/Baconian. |
| REQ-05 | NTC PDF §E2 | Antivirus payload decryption, quarantine (with restore & purge), and recovery | Cross-device `shutil.move()`, SHA-256 verified quarantine restore, clean marker disinfection without double-pollution, legacy v2.2 artifact support. |
| REQ-06 | NTC PDF §C/F | Strict sandbox confinement & cross-platform VM/sandbox safety gate | `SandboxGuard` rejects system/home/root paths, missing `.odyssey_sandbox` marker, and symlinks; read-only VM detection for Windows, macOS, Linux. |
| REQ-07 | User Request | Multi-document format support without deprecated libraries | Text/code files always supported; optional `python-docx`, `pypdf` (replacing `PyPDF2`), `openpyxl`, `python-pptx` degrade gracefully. |
| REQ-08 | User Request | Cross-platform CLI (`odyssey-sim`, `odyssey-av`) & thread-safe Tkinter GUI | Zero Tk calls from worker threads (`queue.Queue` + `root.after`); full CLI fallback when headless. |
| REQ-09 | v4.0 Framework | Modular package (`<=500` physical lines/file), strict typing, zero warnings, deterministic verify script & 3-OS CI | `python scripts/verify.py` passes with 0 errors and 0 warnings; `.github/workflows/ci.yml` targets Ubuntu, macOS, Windows. |
| REQ-10 | NTC PDF §G | Academic deliverables synchronized with codebase | `README.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/API_REFERENCE.md`, and `docs/reference/ntc-pc7-ias1-project-specification.pdf`. |

## 2. Explicit Non-Goals

- No modern cryptographic ransomware or irreversible file destruction.
- No OS persistence, network communication/C2, privilege escalation, or security-tool evasion.
- No legacy root `virus.py` or `antivirus.py` shims (dropped per user approval).
