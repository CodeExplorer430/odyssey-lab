# Decision Log — Spec 001

| ID | Date | Decision | Rationale |
|---|---|---|---|
| ADR-001 | 2026-12-29 | Consolidate into `simple_virus_and_antivirus/` as **Odyssey Security Lab** (`odyssey-lab` / `odyssey`), drop legacy root `virus.py` & `antivirus.py`. | Preserves full Git commit history while removing monolithic clutter and dead stubs; modern console scripts (`odyssey-sim`, `odyssey-av`) provide clean cross-OS UX. |
| ADR-002 | 2026-12-29 | Default to `non_destructive` mode; support optional `reversible_replace` mode with mandatory SHA-256 pre-run snapshot. | Satisfies NTC PDF's explicit "non-destructive" rule while preserving the realistic replacement recovery exercise with zero risk of permanent file loss. |
| ADR-003 | 2026-12-29 | Implement all 4 NTC classical ciphers (Caesar/ROT13, Atbash, Baconian, Substitution) plus statistical/pattern heuristic detector. | Covers every cipher option in the professor's spec and replaces the broken `is_rot13_encrypted()` stub. |
| ADR-004 | 2026-12-29 | Replace deprecated `PyPDF2` with `pypdf` and keep all Office/PDF dependencies optional (`[documents]`). | Eliminates deprecation warnings (v4.0 zero-warning standard) while keeping core simulator/antivirus zero-dependency on stdlib. |
| ADR-005 | 2026-12-29 | Enforce `SandboxGuard` path confinement, symlink rejection, and read-only cross-OS VM/sandbox detection. | Guarantees academic safety across Windows, macOS, and Linux without anti-analysis evasion. |
