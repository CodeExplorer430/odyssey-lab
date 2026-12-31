# Video Demonstration Script (5–10 Minutes)

Structured presentation guide fulfilling Deliverable #4 of the [NTC PC7 Project Specification](reference/ntc-pc7-ias1-project-specification.pdf). Pair this live walkthrough with the companion 10-slide [PC7 Oral Defense Slide Deck (PDF)](Odyssey-Security-Lab-Defense-Deck.pdf).

## Preparation (Before Recording)

1. Open an isolated Virtual Machine (Windows Sandbox / VirtualBox / VMware / UTM) or container.
2. Activate the virtual environment with `odyssey-lab` installed (`uv pip install -e ".[documents,gui]"`).
3. Ensure `./odyssey_test_environment` does not exist yet so the demo starts clean.

---

## Segment 1 — Introduction & Safety Controls (0:00 – 1:30)

- Introduce the project (**Odyssey Security Lab**), course (**PC7: Information Assurance and Security 1**), and the Trojan Horse naming origin.
- Briefly highlight the safety architecture: `SandboxGuard` (blocks root/home/symlinks), cross-platform VM detection, non-destructive default mode, and SHA-256 snapshot protection.

## Segment 2 — Phase 1: Educational Simulator Demo (1:30 – 4:00)

Run the simulator with sample seeding and ROT13 (or another classical cipher such as Baconian/Atbash):

```bash
odyssey-sim --target ./odyssey_test_environment --init-sandbox --seed-samples --cipher rot13 --popups
```

Show on screen:
1. Educational consent prompt and VM environment check.
2. Created sample files remain **untouched** (non-destructive mode) alongside `*_ODYSSEY_ENCRYPTED.txt` and `*_ODYSSEY_INFECTED.*` copies.
3. Educational popup showing encrypted vs. decrypted message.
4. Generated forensic artifacts: `.odyssey_infection_marker`, `odyssey_encrypted_payload.dat`, manifests, and `odyssey_activity.log`.
5. Optional quick showcase of a second cipher (e.g., `--cipher baconian` or `--mode reversible-replace` showing `.odyssey_snapshot/`).

## Segment 3 — Phase 2: Antivirus Detection, Cipher Lab & Forensic Analysis (4:00 – 6:30)

Launch the unified native Qt 6 Workbench (`odyssey-lab`):

```bash
odyssey-lab --target ./odyssey_test_environment
```

Show on screen:
1. Point out the collapsible sidebar (`Ctrl+B`), `Protected` Sandbox Guard pill, and `Ctrl+K` Command Palette.
2. Click **Scan Sandbox** — highlight animated KPI cards, live filter chips (`All`, `High`, `Encrypted`, `Infected`, `Artifacts`), clickable **Finding Cards**, and the **Visual Summary / Structured Tree / Raw JSON** inspector showing decrypted `odyssey_encrypted_payload.dat`.
3. Select an encrypted finding and click **Analyze in Cipher Lab** — demonstrate live **Index of Coincidence (IoC)**, **A–Z frequency chart**, and automatic heuristic detection (Substitution vs. Vigenère with estimated key length).
4. Optional: click **Export Report** (HTML / Markdown / CSV / JSON) and toggle **Watch Sandbox** for live monitoring.

## Segment 4 — Recovery, Quarantine & Clean Re-Scan (6:30 – 8:30)

1. Click **Recover & Clean** — confirm threats are quarantined, encrypted/infected artifacts cleaned, and originals/snapshots verified intact.
2. Open **Quarantine Vault** in the sidebar (showing live item count badge) — demonstrate inspecting cards, copying SHA-256, restoring one item (with SHA-256 tamper verification), and purging.
3. Return to **Scanner & Monitor** and click **Scan Sandbox** again — verify **0 threats detected**.

## Segment 5 — Cross-Platform Quality & Ethical Closing (8:30 – 9:30)

- Mention automated verification (`uv run --no-sync python scripts/verify.py`) and 3-OS CI across Windows, macOS, and Linux.
- Conclude with ethical reflection: academic sandboxing, responsible disclosure, and respect for RA 10175.
