# Acceptance & Gate Checklist — Spec 001 (Historical v3.0 Archive)

> **Archive Note**: This checklist captures the original v3.0 consolidation baseline (33 tests). For current v4.2.0 verification gates and 3-OS release status, see `CHANGELOG.md` and `.specify/memory/constitution.md`.

## Gate A: Ready for Implementation
- [x] User approved consolidation scope, naming (`odyssey-lab`), safety modes, 4 ciphers, v4.0 governance, and dropping legacy root shims.
- [x] Reference PDF archived cleanly at `docs/reference/ntc-pc7-ias1-project-specification.pdf`.

## Gate B1: Local Candidate Verification
- [x] All handwritten files under `src/` and `scripts/` are `<= 500` physical lines.
- [x] `ruff format --check src tests scripts` passes with 0 issues.
- [x] `ruff check src tests scripts` passes with 0 warnings/errors.
- [x] `mypy src tests` passes under `strict = true` with 0 issues.
- [x] `pytest -W error -v` passes all 33 unit, security, legacy-regression, GUI-logic, and CLI E2E tests.
- [x] All internal Markdown links in `README.md` and `docs/` resolve to real files.
- [x] End-to-end CLI smoke test passes in temporary sandbox and leaves zero residual files.

## Gate B2: Integration Readiness (Human-Gated)
- [ ] Git working tree reviewed by owner before commit/push.
- [ ] GitHub Actions 3-OS matrix (`ubuntu-latest`, `macos-latest`, `windows-latest`) green on pushed head.
