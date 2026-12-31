# AGENTS.md — Odyssey Security Lab (`odyssey-lab`)

Always-on shared engineering contract for AI agents and human contributors, derived from the AI-Driven Software Engineering Instructions v4.0 framework.

## 1. Mission & Non-Negotiable Safety Boundary

Odyssey Security Lab is an **academic cybersecurity simulator and companion antivirus suite** created for National Teachers College (PC7: Information Assurance and Security 1).

**P0 Safety Invariants (NEVER waive or weaken):**
1. **Strict sandbox confinement**: Every simulator write, rename, or replacement MUST pass `SandboxGuard.assert_confined()` (`Path.resolve()`, symlink rejection, refusal of system/root/home paths, and `.odyssey_sandbox` marker enforcement).
2. **Zero permanent user data loss**: Default simulation mode is strictly `non_destructive` (creates copies alongside untouched originals). Optional `reversible_replace` mode MUST capture a SHA-256-verified pre-run sandbox snapshot before touching any file.
3. **Classical ciphers only**: Support only classroom ciphers (Caesar/ROT13, Atbash, Baconian, Substitution, Vigenère). Never introduce strong cryptographic ransomware, OS persistence (Registry/cron/systemd/LaunchAgents), C2/networking, privilege escalation, or AV evasion.
4. **Defensive environment checks only**: Cross-platform VM/sandbox detection (Windows, macOS, Linux) exists solely as a safety gate warning users outside an isolated VM/sandbox.

## 2. Repository Map & Authoritative Sources

- Constitution & 6-level controls: `.specify/memory/constitution.md`
- Active specification package: `specs/001-odyssey-consolidation/` (`spec.md`, `plan.md`, `tasks.md`, `decision-log.md`, `checklist.md`)
- NTC assignment specification: `docs/reference/ntc-pc7-ias1-project-specification.pdf`
- Architecture & academic docs: `docs/ARCHITECTURE.md`, `docs/PROJECT_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/API_REFERENCE.md`
- Package source: `src/odyssey/` (`assets/`, `crypto/`, `safety/`, `documents/`, `simulator/`, `antivirus/`, `reporting/`, `cli/`, `qt_gui/`, `gui/`, `config.py`)
- Deterministic verifier: `scripts/verify.py`

## 3. Engineering Profile & Quality Standards

- **Toolchain**: Python `>=3.10`, managed via `uv` or standard PEP 621 `pip` (`pyproject.toml`). Cross-platform target: Windows, macOS, Linux.
- **File-size policy (v4.0 Section 6)**: Handwritten first-party Python files in `src/` and `scripts/` MUST stay `<= 500` physical lines (warning threshold: `400` physical lines).
- **Zero-warning state**: Treat all linter, type-checker, deprecation, and pytest warnings as errors (`pytest -W error`, `mypy --strict`, `ruff check`). Never add blanket suppressions.
- **Thread safety**: GUI views MUST NEVER mutate widgets from background threads; marshal all worker events via Qt `Signal` slots (`QtLabWorker`) or `queue.Queue` + `root.after()` (Tkinter fallback).
- **Cross-platform hygiene**: Use `pathlib.Path`, `shutil.move()`, explicit UTF-8 file I/O, ASCII-safe console fallbacks, and LF line endings (`.gitattributes`).

## 4. Authoritative Verification Gate

Run before declaring local readiness (Gate B1) and mirrored identically in `.github/workflows/ci.yml`:

```bash
uv run --no-sync python scripts/verify.py
```

`scripts/verify.py` executes in order:
1. Source file line-count audit (`<= 500` physical lines)
2. Bundled assets and package markers check
3. Internal Markdown relative link validation across `README.md` and `docs/`
4. `ruff format --check src tests scripts`
5. `ruff check src tests scripts`
6. `mypy src tests`
7. `pytest -W error -v`

## 5. Authority, Git & Handoff Rules

- Local edits and local verification are permitted within approved task scope.
- **Human-only gates**: Never force-push shared history, never bypass branch protection, never auto-merge or publish/push to remote without explicit human authorization.
- Keep commits scoped, clean, and free of runtime logs or temporary sandbox directories.
- Report exact commands executed, tool versions, pass/fail/skip statuses, and remaining risks in handoffs.
