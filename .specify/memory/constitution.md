# Project Constitution — Odyssey Security Lab (`odyssey-lab`)

**Version:** 2.0 (v4.x Baseline)  
**Status:** Active  
**Authority:** Project Owner & NTC PC7 Course Specification (`docs/reference/ntc-pc7-ias1-project-specification.pdf`)

## 1. Purpose & Ethical Mandate

Odyssey Security Lab exists strictly for cybersecurity education: hands-on study of classical cryptography, observable non-destructive malware behaviors in an isolated sandbox, and defensive antivirus engineering (detection, decryption, quarantine, real-time monitoring, and lossless recovery).

## 2. Six-Level Control Profile (v4.0)

| Level | Priority | Mandatory Control | Verification Method |
|---|---|---|---|
| 1. Business / Academic | P0 | Full alignment with NTC PC7 PDF deliverables and ethical guidelines; student-only attribution on academic deliverables; no malicious weaponization. | Spec traceability matrix + PDF review |
| 2. Product / Functional | P0 | All 5 classical ciphers (Caesar/ROT13, Atbash, Baconian, Substitution, plus Vigenère), non-destructive default mode, reversible SHA-256 snapshot-backed replacement mode, multi-layer AV scan/watch/quarantine/recovery with cooperative cancellation & streaming progress. | Unit, integration, and 12 CLI E2E tests |
| 3. Experience / Interface | P1 | Thread-safe cross-platform flagship PySide6 (Qt 6) Sidebar Dashboard + Tkinter fallback (`--backend tk`) + full CLI (`odyssey-lab`, `odyssey-sim`, `odyssey-av`); 6 WCAG AA+ themes, non-VM safety prompts, UTF-8/ASCII-safe output. | Headless Qt 6 & Tk controller suites + CLI E2E tests |
| 4. Quality / Cross-OS | P0 | Python `>=3.10` support on Windows, macOS, and Linux; zero warnings (`pytest -W error`, `mypy --strict` across Linux/win32/darwin, `ruff`). | `scripts/verify.py` + 3-OS CI & PyInstaller Release matrices |
| 5. Application / Code | P0 | `SandboxGuard` path confinement, symlink rejection & 5 MiB / ZIP-bomb DoS caps; `<= 400` advisory / `<= 500` hard physical lines per handwritten Python file; typed dataclasses; zero import-time side effects. | Negative security tests + `scripts/verify.py` |
| 6. Operations / Hygiene | P1 | Reproducible `pyproject.toml` packaging, LF line endings (`.bat` CRLF) enforced by `verify.py`, `.gitignore` excluding runtime logs/sandboxes, human-only remote push/merge. | `scripts/verify.py` + Git hygiene audit + CI workflow |

## 3. Immutable Prohibitions

- No destructive deletion of user files without a SHA-256-verified pre-run sandbox snapshot.
- No traversal outside an explicitly guarded sandbox directory.
- No OS persistence, network exfiltration, C2, privilege escalation, or security-tool evasion.
