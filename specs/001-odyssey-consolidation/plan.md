# Plan — Spec 001: Odyssey Security Lab Consolidation

## Architecture Summary

Decompose legacy monolithic `virus.py` (1,259 LOC) and `antivirus.py` (2,615 LOC) into `src/odyssey/`:

1. `constants.py`, `models.py`, `logging_utils.py`: shared schema, version/signature constants, cross-platform console logging.
2. `crypto/`: `base.py`, `caesar.py`, `atbash.py`, `baconian.py`, `substitution.py`, `detector.py`, `registry.py`.
3. `safety/`: `sandbox.py` (`SandboxGuard` + `SnapshotManager`), `environment.py` (Linux/macOS/Windows read-only VM detector), `consent.py`.
4. `documents/`: `processor.py` (plain text + optional `python-docx`, `pypdf`, `openpyxl`, `python-pptx`).
5. `simulator/`: `engine.py` (phased pipeline without Phase 2/3 collision), `artifacts.py`.
6. `antivirus/`: `signatures.py`, `scanner.py`, `quarantine.py`, `remediation.py`.
7. `cli/` & `gui/`: `sim_cli.py`, `av_cli.py`, thread-safe `av_gui.py`.

## Risk Controls

- **Sandbox escape**: Mitigated by canonicalized `Path.resolve().is_relative_to()` + symlink rejection + forbidden system root blocklist + `.odyssey_sandbox` marker.
- **Data loss in `reversible_replace` mode**: Mitigated by mandatory SHA-256 snapshot capture before modifying any file.
- **Cross-OS GUI crash**: Mitigated by `queue.Queue` + `root.after()` marshaling and automatic headless CLI fallback.
- **Cross-device quarantine failure**: Mitigated by `shutil.move()` instead of `os.rename()`.
