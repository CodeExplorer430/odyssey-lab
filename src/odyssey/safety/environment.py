"""Cross-platform read-only VM/sandbox detector (defensive safety gate only)."""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

from odyssey.models import EnvironmentStatus

_HYPERVISOR_TOKENS: tuple[str, ...] = (
    "vmware",
    "virtualbox",
    "vbox",
    "qemu",
    "kvm",
    "xen",
    "hyper-v",
    "virtual machine",
    "parallels",
    "bochs",
    "innotek",
    "utm",
    "wsl",
)


def _run_readonly_probe(cmd: list[str], timeout: float = 2.0) -> str:
    """Run a bounded read-only system probe, returning stdout or empty string."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def _detect_linux() -> tuple[list[str], str]:
    indicators: list[str] = []
    if Path("/.dockerenv").exists():
        indicators.append("container:/.dockerenv")
    if Path("/run/.containerenv").exists():
        indicators.append("container:/run/.containerenv")
    for marker in ("/proc/vz", "/proc/xen", "/sys/bus/vmbus", "/usr/bin/VBoxService"):
        if Path(marker).exists():
            indicators.append(f"path:{marker}")

    for dmi_file in (
        Path("/sys/class/dmi/id/product_name"),
        Path("/sys/class/dmi/id/sys_vendor"),
        Path("/sys/class/dmi/id/board_vendor"),
    ):
        text = _read_text_safe(dmi_file).lower()
        for token in _HYPERVISOR_TOKENS:
            if token in text:
                indicators.append(f"dmi:{dmi_file.name}={token}")
                break

    cpuinfo = _read_text_safe(Path("/proc/cpuinfo")).lower()
    if "hypervisor" in cpuinfo:
        indicators.append("cpuinfo:hypervisor")

    return indicators, "linux-dmi-procfs"


def _detect_macos() -> tuple[list[str], str]:
    indicators: list[str] = []
    hv_present = _run_readonly_probe(["sysctl", "-n", "kern.hv_vmm_present"])
    if hv_present == "1":
        indicators.append("sysctl:kern.hv_vmm_present=1")

    cpu_features = _run_readonly_probe(["sysctl", "-n", "machdep.cpu.features"]).upper()
    if "VMM" in cpu_features.split():
        indicators.append("sysctl:machdep.cpu.features=VMM")

    hw_model = _run_readonly_probe(["sysctl", "-n", "hw.model"]).lower()
    for token in _HYPERVISOR_TOKENS:
        if token in hw_model:
            indicators.append(f"sysctl:hw.model={token}")
            break

    return indicators, "macos-sysctl"


def _detect_windows() -> tuple[list[str], str]:
    indicators: list[str] = []
    system_drive = os.environ.get("SYSTEMDRIVE", "C:")
    prog_files = os.environ.get("PROGRAMFILES", f"{system_drive}\\Program Files")
    username = os.environ.get("USERNAME", "").lower()
    if (
        username == "wdagutilityaccount"
        or Path(f"{system_drive}\\Users\\WDAGUtilityAccount").exists()
    ):
        indicators.append("windows-sandbox:WDAGUtilityAccount")

    for guest_path in (
        Path(prog_files) / "VMware" / "VMware Tools",
        Path(prog_files) / "Oracle" / "VirtualBox Guest Additions",
        Path(prog_files) / "Parallels" / "Parallels Tools",
    ):
        if guest_path.exists():
            indicators.append(f"guest-tools:{guest_path}")

    plat = platform.platform().lower()
    for token in _HYPERVISOR_TOKENS:
        if token in plat:
            indicators.append(f"platform:{token}")
            break

    return indicators, "windows-env-platform"


def detect_virtual_environment() -> EnvironmentStatus:
    """Detect whether Odyssey is executing inside a VM, container, or sandbox."""
    os_name = platform.system()
    summary = platform.platform()

    if os_name == "Linux":
        indicators, method = _detect_linux()
    elif os_name == "Darwin":
        indicators, method = _detect_macos()
    elif os_name == "Windows":
        indicators, method = _detect_windows()
    else:
        indicators, method = [], "generic-platform"

    if not indicators:
        lowered = summary.lower()
        for token in _HYPERVISOR_TOKENS:
            if token in lowered:
                indicators.append(f"platform:{token}")
                break

    return EnvironmentStatus(
        os_name=os_name,
        platform_summary=summary,
        is_virtualized=bool(indicators),
        indicators=tuple(dict.fromkeys(indicators)),
        detection_method=method,
    )
