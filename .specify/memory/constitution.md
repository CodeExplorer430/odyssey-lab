# Project Constitution — Odyssey Security Lab (`odyssey-lab`)

**Version:** 1.0  
**Status:** Active  
**Authority:** Project Owner & NTC PC7 Course Specification (`docs/reference/ntc-pc7-ias1-project-specification.pdf`)

## 1. Purpose & Ethical Mandate

Odyssey Security Lab exists strictly for cybersecurity education: hands-on study of classical cryptography, observable non-destructive malware behaviors in an isolated sandbox, and defensive antivirus engineering (detection, decryption, quarantine, and lossless recovery).

## 2. Six-Level Control Profile (v4.0)

| Level | Priority | Mandatory Control | Verification Method |
|---|---|---|---|
| 1. Business / Academic | P0 | Full alignment with NTC PC7 PDF deliverables and ethical guidelines; no malicious weaponization. | Spec traceability matrix + manual review |
| 2. Product / Functional | P0 | All 4 classical ciphers (Caesar/ROT13, Atbash, Baconian, Substitution), non-destructive default mode, reversible snapshot-backed replacement mode, multi-method AV scan/quarantine/recovery. | Unit, integration, and E2E CLI tests |
| 3. Experience / Interface | P1 | Thread-safe cross-platform Tkinter GUI + full CLI fallback + UTF-8/ASCII-safe terminal output + safe destructive confirmations. | Headless GUI queue tests + CLI E2E tests |
| 4. Quality / Cross-OS | P0 | Python `>=3.10` support on Windows, macOS, and Linux; zero warnings (`pytest -W error`, `mypy --strict`, `ruff`). | `scripts/verify.py` + 3-OS CI matrix |
| 5. Application / Code | P0 | `SandboxGuard` path confinement & symlink rejection; `<= 500` physical lines per handwritten Python file; typed dataclasses; zero import-time side effects. | Negative security tests + `scripts/verify.py` |
| 6. Operations / Hygiene | P1 | Reproducible `pyproject.toml` packaging, LF line endings, `.gitignore` excluding runtime logs/sandboxes, human-only remote push/merge. | Git hygiene audit + CI workflow |

## 3. Immutable Prohibitions

- No destructive deletion of user files without a SHA-256-verified pre-run sandbox snapshot.
- No traversal outside an explicitly guarded sandbox directory.
- No OS persistence, network exfiltration, C2, privilege escalation, or security-tool evasion.
