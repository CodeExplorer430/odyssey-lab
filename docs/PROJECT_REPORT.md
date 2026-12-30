# Project Report — Odyssey Security Lab

**Course**: PC7 — Information Assurance and Security 1  
**Institution**: National Teachers College (NTC)  
**Title**: *Code vs. Code: Creating a Simple Virus and Developing an Antivirus*  
**Project Name**: Odyssey Security Lab (`odyssey-lab` v4.1.1)  
**Student / Author**: Rhence Bryan G. Tavera (BSIT)  
**Reference Specification**: [NTC PC7 Assignment Specification (PDF)](reference/ntc-pc7-ias1-project-specification.pdf)  
**Printable Academic PDF**: [Odyssey-Security-Lab-Project-Report.pdf](Odyssey-Security-Lab-Project-Report.pdf) (regenerated via `make report-pdf`)

---

## 1. Executive Summary

Odyssey Security Lab demonstrates both offensive simulation mechanics and defensive antivirus engineering in a safe, isolated academic environment. Named after Homer's *Odyssey*—where the Trojan Horse originated—the project pairs a strictly sandboxed educational simulator (`odyssey-sim`) with a multi-layer companion antivirus (`odyssey-av`) that runs identically across **Windows, macOS, and Linux**.

Every requirement from the NTC PC7 specification is satisfied:
1. **Non-destructive educational behaviors**: File duplication, bounded educational popup messages, temporary file renaming/locking, and comprehensive activity logging (plus an opt-in reversible replacement mode backed by an automatic SHA-256 snapshot).
2. **Classical cryptology**: Full implementation of all four classical ciphers listed in the assignment (Caesar/ROT13, Atbash, Baconian, and Substitution) alongside statistical/pattern cryptanalysis in the antivirus scanner.
3. **Antivirus detection & removal**: Signature matching, artifact recognition, document inspection, heuristic cipher detection, payload decryption, cross-device quarantine with SHA-256-verified restore/purge, and lossless file recovery.

---

## 2. How the Simulator and Antivirus Work

See [ARCHITECTURE.md](ARCHITECTURE.md) for the complete system architecture and Mermaid flowcharts.

### 2.1 Educational Simulator (`odyssey-sim`)
1. **Safety Gate**: Verifies `SandboxGuard` confinement (blocks system/home roots and symlinks; requires `.odyssey_sandbox`), requests explicit educational consent, and performs read-only cross-platform VM/sandbox detection (Linux DMI/procfs/container markers, macOS `sysctl`, Windows Sandbox `WDAGUtilityAccount` & hypervisor paths).
2. **Pre-Run Snapshot (Reversible-Replace Mode)**: When `--mode reversible-replace` is selected, copies every eligible target file verbatim into `.odyssey_snapshot/<run_id>/` with SHA-256 hashes before touching any file.
3. **File Duplication & Marker Injection**: Creates ciphered copies (`*_ODYSSEY_ENCRYPTED.*`) and disjoint marker-tagged duplicates (`*_ODYSSEY_INFECTED.*`) across 32 text/code formats, built-in `.rtf` & OpenDocument (`.odt`, `.ods`, `.odp`), and optional Office/PDF formats (`.docx`, `.pdf`, `.xlsx`, `.pptx`).
4. **Bounded Popup Loop**: Dynamically encrypts educational messages with the active cipher and shows ciphertext vs. plaintext via the Qt 6 Simulator Studio preview dialog, Tkinter popup loop, or structured headless CLI logs.
5. **Temporary File Lock**: Temporarily prefixes generated artifacts with `ODYSSEY_LOCKED_`, pauses briefly, and guarantees restoration inside a `finally` block even on interruption.
6. **Forensic Artifacts**: Generates `odyssey_encrypted_payload.dat`, `odyssey_encryption_manifest.json`, `odyssey_infection_manifest.json`, `.odyssey_infection_marker`, and `odyssey_activity.log`.

### 2.2 Companion Antivirus (`odyssey-av`)
1. **Deduplicated Scanner**: Canonicalizes scan roots (eliminating overlapping double-scans), skips quarantine/snapshot directories, tracks `document_types_scanned`, and runs signature, artifact, document, and heuristic checks.
2. **Payload & Marker Forensics**: Reads `.odyssey_infection_marker` and decrypts `odyssey_encrypted_payload.dat` automatically using embedded cipher metadata (with ROT13 fallback for legacy v2.x payloads).
3. **Quarantine Manager**: Moves detected threats safely across filesystems via `shutil.move()`, writes JSON metadata with SHA-256 digests, and supports integrity-checked **restore** and **purge**.
4. **Order-Safe Remediation**: Unlocks `ODYSSEY_LOCKED_*` files, restores byte-identical snapshots when available, decrypts any remaining ciphered files (stripping legacy v2.2 markers cleanly), disinfects infected files, and cleans up simulator artifacts.

---

## 3. Cryptology Techniques Implemented

All four classical ciphers specified in the NTC assignment are implemented in `src/odyssey/crypto/`:

| Cipher | Mechanism | Key Space | Self-Inverse? | Cryptanalytic Weakness Demonstrated |
|---|---|---|---|---|
| **Caesar / ROT13** | Shifts each ASCII letter by $k \in \{1..25\}$ ($E(x) = (x + k) \bmod 26$; ROT13 uses $k=13$). | 25 non-trivial shifts | Only at $k=13$ | Trivial brute force & English letter-frequency chi-squared analysis. |
| **Atbash** | Reverses alphabet ($E(x) = 25 - x$: `A↔Z`, `B↔Y`, …, `M↔N`). | 1 fixed mapping | Yes | Zero key secrecy; immediately broken by reversing letter order or frequency test. |
| **Baconian** | Encodes each letter as a 5-bit `A`/`B` sequence (`A=AAAAA` .. `Z=BBABB`), with case preserved and non-letters hex-escaped (`~xx`) for lossless round-trip. | Fixed 5-bit table | No | Highly recognizable 5-character binary alphabet (`{A, B}`) detected at 95% confidence by pattern inspection. |
| **Substitution** | Derives a 26-letter permutation from a keyword (default: `ODYSSEY`). | $26! \approx 4 \times 10^{26}$ | No | Preserves single-letter and digraph frequency distributions; vulnerable to frequency analysis. |
| **Vigenère** *(extension)* | Polyalphabetic cipher applying a repeating keyword of Caesar shifts ($E_i(x) = (x + k_{i \bmod m}) \bmod 26$). | $26^m$ for key length $m$ | No | Flattens single-letter frequency peaks, lowering Friedman's Index of Coincidence from `~0.067` toward `~0.044`, detectable via IoC analysis and Kasiski examination. |

### Heuristic Detection Engine (`odyssey.crypto.detector`)
When a file lacks explicit Odyssey headers or signatures, `detect_cipher()` evaluates:
1. **Baconian pattern ratio**: Detects 5-character `{A, B}` sequences (`95%` confidence).
2. **Chi-squared English frequency scoring**: Evaluates Atbash and all 25 Caesar shifts against standard English letter frequencies (`E=12.7%`, `T=9.1%`, `A=8.2%`, …), flagging ciphertext only when a candidate transformation dramatically lowers chi-squared distance over raw text.
3. **Monoalphabetic Substitution detection**: Identifies non-English ciphertexts retaining English-like Friedman Index of Coincidence (`IoC >= 0.052`) with high chi-squared deviation (`> 90`) after ruling out Caesar and Atbash.
4. **Polyalphabetic (Vigenère) detection & key-length estimation**: Identifies flattened frequency distributions (`0.032 <= IoC <= 0.055`) and estimates candidate key length via `estimate_vigenere_key_length()` using mean column IoC across cosets $k \in \{2..12\}$.

---

## 4. Verification & Engineering Quality Evidence

Odyssey Security Lab adopts the AI-Driven Software Engineering v4.0 verification discipline:
- **Deterministic Quality Gate (`scripts/verify.py`)**: Enforces `<= 500` physical lines per source module, `ruff format`, `ruff check`, `mypy --strict`, `pytest -W error`, and Markdown link integrity.
- **Automated Test Coverage (`tests/`)**:
  - Round-trip, invalid-input, heuristic detection (including Monoalphabetic Substitution & Vigenère key-length estimation), and IoC tests across all 5 classical ciphers.
  - Negative security tests verifying `SandboxGuard` rejects `/`, `$HOME`, unmarked directories, path traversal (`..`), and symlinks, plus 5 MiB oversized-file content scan guard.
  - Legacy v2.2 regression test proving clean recovery of polluted ROT13 files.
  - Quarantine SHA-256 tamper-detection, restore, and purge tests.
  - End-to-end CLI round-trips across all 6 cipher configurations × both simulation modes (`12` full E2E scenarios), plus HTML/Markdown/CSV/JSON report exports and live `SandboxWatcher`.
  - Headless PySide6 (Qt 6) & Tkinter GUI test suites covering all 7 views, 6 WCAG AA+ themes, collapsible sidebar, `Ctrl+K` Command Palette, and worker-thread safety.
- **Cross-Platform CI (`.github/workflows/ci.yml`)**: Runs the identical verification gate on `ubuntu-latest`, `macos-latest`, and `windows-latest` across Python 3.10 and 3.12.

---

## 5. Ethical Reflection

Building both a simulated threat and its corresponding defense reinforces a core principle of Information Assurance: **understanding attack mechanics is only ethical when bounded by strict consent, containment, and defensive purpose.**

1. **Responsible Containment**: Real-world malware causes financial, operational, and human harm. Enforcing `SandboxGuard` path confinement, symlink rejection, explicit consent, and SHA-256 snapshots demonstrates how security researchers engineer safe test harnesses that cannot accidentally escape into host systems or destroy data.
2. **Dual-Use Awareness & Legal Compliance**: Under the Philippine **Cybercrime Prevention Act of 2012 (Republic Act No. 10175)**, unauthorized access, data interference, and system interference are serious criminal offenses. Keeping Odyssey strictly non-destructive, offline, free of persistence or exploitation, and confined to authorized lab VMs upholds institutional ethics and statutory law.
3. **Why Classical Ciphers Fail in Practice**: Implementing Caesar/ROT13, Atbash, Baconian, and monoalphabetic Substitution—and then automatically identifying them with statistical analysis—illustrates why production security relies on vetted modern authenticated cryptography (e.g., AES-GCM, ChaCha20-Poly1305) rather than obscurity or classical ciphers.
4. **Defense-in-Depth**: Combining filename patterns, static signatures, document inspection, heuristic cryptanalysis, SHA-256 integrity checks, and reversible quarantine mirrors how real Endpoint Detection & Response (EDR) platforms layer multiple independent controls.
