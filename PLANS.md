# PLANS.md — Execution & Gate Discipline

Follow the v4.0 spec-driven lifecycle for material changes:

`Discover -> Baseline -> Specify -> Plan -> Analyze -> Authorize -> Implement -> Verify -> Reconcile -> Review -> Integrate`

## Lifecycle Gates

- **Gate A (Ready)**: Approved scope, spec/tasks, safety invariants, and acceptance criteria recorded under `specs/<id>-<slug>/`.
- **Gate B1 (Local Candidate Verified)**: All requirements traced to code and tests, `uv run python scripts/verify.py` passes with zero errors and zero warnings, docs synchronized, and working tree clean of runtime artifacts.
- **Gate B2 (Integration Ready)**: Cross-OS GitHub Actions matrix (`ubuntu-latest`, `macos-latest`, `windows-latest`) green on exact head commit and human review completed.

## Rules

1. Update approved specifications before changing tests or contracts.
2. Never weaken a legitimate test or safety assertion to pass a gate.
3. Preserve unrelated user work and clean up temporary sandboxes after verification.
