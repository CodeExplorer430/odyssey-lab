# Architecture — Odyssey Security Lab (`odyssey-lab`)

## 1. Layered System Overview

Odyssey Security Lab separates shared cryptographic, safety, and document primitives from the educational simulator, antivirus engine, and user interfaces.

```mermaid
flowchart TB
    subgraph UI["User Interfaces (Windows / macOS / Linux)"]
        LabGUI["odyssey-lab PySide6 Qt 6 Workbench (7 views, Ctrl+K, 6 themes)"]
        TkGUI["Tkinter Sidebar Dashboard Fallback (--backend tk)"]
        SimCLI["odyssey-sim CLI"]
        AvCLI["odyssey-av CLI (scan / watch / recover / quarantine)"]
    end

    subgraph Engines["Domain Engines"]
        Sim["simulator.engine (OdysseySimulator)"]
        Scan["antivirus.scanner (AntivirusScanner)"]
        Watch["antivirus.watcher (SandboxWatcher)"]
        Rem["antivirus.remediation (AntivirusRemediator)"]
        Quar["antivirus.quarantine (QuarantineManager)"]
        Rep["reporting.exporters (HTML / MD / CSV / JSON)"]
    end

    subgraph Core["Shared Core Primitives"]
        Safety["safety (SandboxGuard, SnapshotManager, VM Detector, Consent)"]
        Crypto["crypto (Caesar/ROT13, Atbash, Baconian, Substitution, Vigenere, IoC & Detector)"]
        Docs["documents (32 Text/Code/RTF, OpenDocument ODT/ODS/ODP, DOCX, pypdf, XLSX, PPTX)"]
        Cfg["config & models & constants & logging_utils"]
    end

    LabGUI --> Sim
    LabGUI --> Scan
    LabGUI --> Watch
    LabGUI --> Rem
    LabGUI --> Quar
    LabGUI --> Rep
    TkGUI --> Sim
    TkGUI --> Scan
    TkGUI --> Watch
    TkGUI --> Rem
    TkGUI --> Quar
    TkGUI --> Rep
    TkGUI --> Cfg
    SimCLI --> Sim
    AvCLI --> Scan
    AvCLI --> Watch
    AvCLI --> Rem
    AvCLI --> Quar
    AvCLI --> Rep

    Sim --> Safety
    Sim --> Crypto
    Sim --> Docs
    Scan --> Crypto
    Scan --> Docs
    Watch --> Scan
    Rem --> Safety
    Rem --> Crypto
    Rem --> Docs
    Rem --> Quar
    LabGUI --> Cfg
```

## 2. Simulator Workflow Flowchart

```mermaid
flowchart TD
    Start["Start odyssey-sim"] --> Guard["SandboxGuard validates path, blocks system/home roots & symlinks, verifies .odyssey_sandbox"]
    Guard --> Consent["Consent Gate & Cross-OS VM Check"]
    Consent -->|Declined| Abort["Exit safely without changes"]
    Consent -->|Approved| Seed["Optional: seed benign sample files"]
    Seed --> Discover["Discover eligible non-symlink target files"]
    Discover --> ModeCheck{"Simulation Mode?"}
    ModeCheck -->|reversible-replace| Snap["SnapshotManager captures byte-identical SHA-256 pre-run backup"]
    ModeCheck -->|non-destructive| Infect["Create separate marker-injected copies (*_ODYSSEY_INFECTED.*)"]
    Snap --> Infect
    Infect --> Encrypt["Transform files with active classical cipher -> *_ODYSSEY_ENCRYPTED.*"]
    Encrypt --> Popups["Display bounded educational cipher/plaintext messages (GUI or CLI)"]
    Popups --> Lock["Temporary rename to ODYSSEY_LOCKED_* -> sleep -> guaranteed unlock in finally"]
    Lock --> Artifacts["Write ciphered payload (.dat), manifests (.json), marker, and activity log"]
    Artifacts --> Done["Return structured SimulationReport"]
```

## 3. Antivirus Detection & Recovery Flowchart

```mermaid
flowchart TD
    AvStart["Start odyssey-av"] --> Dedup["Deduplicate scan roots & prune quarantine/snapshot dirs"]
    Dedup --> Walk["Single-pass directory walk (skip symlinks & .odyssey_sandbox)"]
    Walk --> Layer1["Layer 1: Filename & Artifact Pattern Match"]
    Layer1 --> Layer2["Layer 2: Multi-Format Content & Signature Match (v3 + legacy v2.x)"]
    Layer2 --> Layer3["Layer 3: Heuristic Cryptanalysis (Baconian, Chi-Squared, Substitution IoC, Vigenere Key-Len)"]
    Layer3 --> Forensics["Decrypt .odyssey_infection_marker & odyssey_encrypted_payload.dat"]
    Forensics --> Report["Produce ScanReport (Qt 6 UI, CLI, HTML, Markdown, CSV, JSON)"]
    Report --> Recover{"Run Recovery?"}
    Recover -->|No| End["Complete"]
    Recover -->|Yes| Step1["Step 1: Unlock any lingering ODYSSEY_LOCKED_* files"]
    Step1 --> Step2["Step 2: Restore byte-identical snapshot (SHA-256 verified) if present"]
    Step2 --> Step3["Step 3: Decrypt remaining encrypted files & strip any legacy markers"]
    Step3 --> Step4["Step 4: Disinfect/remove infected copies & optionally quarantine threats"]
    Step4 --> Step5["Step 5: Clean simulator manifests, markers, payloads, and logs"]
    Step5 --> End
```

## 4. Safety & Thread-Safety Design Decisions

- **Path Confinement**: `SandboxGuard.assert_confined()` resolves every target path, walks parent segments to block symlinks, and confirms `resolved.is_relative_to(root)`.
- **Zero Double-Pollution**: Unlike legacy v2.2 (which injected markers in-place before encrypting and deleting the same file), v3 creates disjoint marker-injected copies and clean encrypted outputs, while the remediator still strips legacy markers for backward compatibility.
- **Thread-Safe Native Qt 6 & Tkinter GUIs**: `QtLabWorker` emits queued Qt signals (`Signal`) from daemon worker threads to `OdysseyQtWindow` on the Qt main thread, while the Tkinter fallback drains a thread-safe `queue.Queue` via `root.after(50)`.
- **Large-File Safety Guard**: `AntivirusScanner` enforces `MAX_CONTENT_SCAN_BYTES` (5 MiB) before deep text extraction and heuristic cryptanalysis, skipping hashing on oversized clean files while computing streaming SHA-256 digests lazily for matched findings and checking filenames/artifacts.
- **Cross-Platform Parity**: All path manipulation uses `pathlib.Path`, file moves across devices use `shutil.move()`, file I/O specifies `encoding="utf-8"`, and console output gracefully falls back to ASCII when running on legacy Windows `cp1252` terminals.
