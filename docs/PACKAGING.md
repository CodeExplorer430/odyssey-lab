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
| Linux Desktop Entry | `packaging/launchers/odyssey-lab.desktop` | Copy into `~/.local/share/applications/` and copy `src/odyssey/assets/odyssey_icon_256.png` to `~/.local/share/icons/hicolor/256x256/apps/odyssey-lab.png` |

> **Linux Desktop Entry `PATH` Note**: `odyssey-lab.desktop` invokes `Exec=odyssey-lab`, which expects `odyssey-lab` on your graphical session `PATH` (for example, symlinked into `~/.local/bin/odyssey-lab`) or an edited absolute path to `.venv/bin/odyssey-lab`.

## 2. Building a Standalone PyInstaller Bundle

PyInstaller builds native executables for the **current host OS** (run on Windows for `.exe`, macOS for `.app`, Linux for ELF binary):

```bash
uv pip install -e ".[documents,gui,packaging]"
uv run --no-sync pyinstaller packaging/odyssey.spec --clean --noconfirm
```

Outputs are placed in `dist/odyssey-lab/` (and `dist/Odyssey Security Lab.app` on macOS), bundling the native **PySide6 (Qt 6)** desktop UI, Tkinter fallback, Office/PDF parsers (`docx`, `pypdf`, `openpyxl`, `pptx`), and all Trojan-Shield branding assets automatically from `src/odyssey/assets/`.

- **Windows Dual Executables**: `dist/odyssey-lab/` ships both `odyssey-lab.exe` (windowed GUI with no console flash on double-click) and `odyssey-cli.exe` (console-attached executable sharing the exact same bundled DLLs for full PowerShell/CMD stdout output such as `odyssey-cli.exe --version` or `--help`).

## 3. Automated 3-OS GitHub Releases (`.github/workflows/release.yml`)

Pushing any `v*` tag (or running **Actions → Release Odyssey Security Lab Binaries → Run workflow** manually) automatically builds, smoke-tests, and attaches standalone bundles for all three operating systems plus `SHA256SUMS.txt`, the **Project Report PDF**, and the **10-Slide Oral Defense Deck PDF** to the GitHub Release:

| Platform | Release Asset | Verification |
|---|---|---|
| Linux (`x86_64`) | `odyssey-lab-linux-x86_64.tar.gz` | `sha256sum -c SHA256SUMS.txt` |
| macOS (`arm64`) | `odyssey-lab-macos-arm64.zip` (`Odyssey Security Lab.app`) | `shasum -a 256 -c SHA256SUMS.txt` |
| Windows (`x86_64`) | `odyssey-lab-windows-x86_64.zip` (`odyssey-lab.exe` + `odyssey-cli.exe`) | `Get-FileHash odyssey-lab-windows-x86_64.zip` |

> **Signing & Notarization Note**: Unsigned PyInstaller builds are suitable for local classroom VMs. Distributing signed binaries publicly requires an OS-specific code-signing certificate (Windows Authenticode / Apple Developer ID + notarization), which is outside this academic repository's scope.
