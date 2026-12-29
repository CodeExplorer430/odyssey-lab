# Cross-Platform Packaging & Launcher Guide

Odyssey Security Lab (`odyssey-lab`) runs directly from Python (`>=3.10`) or can be bundled into a standalone desktop distribution on **Windows, macOS, and Linux** using PyInstaller.

## 1. Quick Launchers (No Build Required)

Ready-to-use launcher scripts live in `packaging/launchers/`:

| Platform | Launcher | Usage |
|---|---|---|
| Windows (CMD) | `packaging/launchers/launch_odyssey.bat` | Double-click or run from Command Prompt |
| Windows (PowerShell) | `packaging/launchers/launch_odyssey.ps1` | `.\packaging\launchers\launch_odyssey.ps1` |
| macOS | `packaging/launchers/launch_odyssey.command` | `chmod +x` then double-click in Finder |
| Linux | `packaging/launchers/launch_odyssey.sh` | `./packaging/launchers/launch_odyssey.sh` |
| Linux Desktop Entry | `packaging/launchers/odyssey-lab.desktop` | Copy into `~/.local/share/applications/` after installing `odyssey-lab` on `PATH` |

## 2. Building a Standalone PyInstaller Bundle

PyInstaller builds native executables for the **current host OS** (run on Windows for `.exe`, macOS for `.app`, Linux for ELF binary):

```bash
uv pip install -e ".[documents,gui,packaging]"
uv run pyinstaller packaging/odyssey.spec --clean --noconfirm
```

Outputs are placed in `dist/odyssey-lab/` (and `dist/Odyssey Security Lab.app` on macOS), bundling the native **PySide6 (Qt 6)** desktop UI, Tkinter fallback, and all Trojan-Shield branding assets automatically from `src/odyssey/assets/`.

> **Signing & Notarization Note**: Unsigned PyInstaller builds are suitable for local classroom VMs. Distributing signed binaries publicly requires an OS-specific code-signing certificate (Windows Authenticode / Apple Developer ID + notarization), which is outside this academic repository's scope.
