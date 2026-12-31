"""Security & cross-platform tests for SandboxGuard, SnapshotManager, and VM detection."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import SandboxGuard, SandboxSecurityError, SnapshotManager


def test_sandbox_guard_rejects_unmarked_and_dangerous_roots(tmp_path: Path) -> None:
    unmarked = tmp_path / "plain_dir"
    unmarked.mkdir()
    with pytest.raises(SandboxSecurityError, match="not marked"):
        SandboxGuard(unmarked, require_marker=True)

    with pytest.raises(SandboxSecurityError, match="dangerous sandbox root"):
        SandboxGuard.initialize(Path.home())

    with pytest.raises(SandboxSecurityError, match="dangerous sandbox root"):
        SandboxGuard.initialize(Path("/"))


def test_sandbox_guard_rejects_path_escape_and_symlinks(tmp_path: Path) -> None:
    sandbox = tmp_path / "safe_box"
    outside = tmp_path / "outside.txt"
    outside.write_text("sensitive", encoding="utf-8")

    guard = SandboxGuard.initialize(sandbox)
    with pytest.raises(SandboxSecurityError, match="escapes sandbox"):
        guard.assert_confined(outside)

    with pytest.raises(SandboxSecurityError, match="escapes sandbox"):
        guard.assert_confined(sandbox / ".." / "outside.txt")

    link_path = sandbox / "sneaky_link.txt"
    try:
        os.symlink(outside, link_path)
    except OSError:
        pytest.skip("Symlink creation requires elevated privileges on this OS")

    with pytest.raises(SandboxSecurityError, match="symlink"):
        guard.assert_confined(link_path)


def test_snapshot_manager_captures_and_restores_byte_identical_files(sandbox_dir: Path) -> None:
    guard = SandboxGuard(sandbox_dir)
    binary_file = sandbox_dir / "binary_sample.bin"
    original_bytes = b"\x00\x01ODYSSEY_BINARY_PAYLOAD\xff\xfe"
    binary_file.write_bytes(original_bytes)

    manager = SnapshotManager(guard)
    manager.create_snapshot("run_test_01", [binary_file, sandbox_dir / "notes.txt"])
    assert manager.list_snapshots() == ["run_test_01"]

    binary_file.unlink()
    assert not binary_file.exists()

    restored, verified = manager.restore_snapshot("run_test_01")
    assert restored == 2
    assert verified == 2
    assert binary_file.read_bytes() == original_bytes

    # Tampered backup must NOT overwrite clean target file
    backup_bin = manager.base_dir / "run_test_01" / "files" / "binary_sample.bin"
    backup_bin.write_bytes(b"TAMPERED_PAYLOAD")
    restored2, verified2 = manager.restore_snapshot("run_test_01")
    assert restored2 == 1
    assert verified2 == 1
    assert binary_file.read_bytes() == original_bytes


def test_cross_platform_vm_detection_mocks() -> None:
    with (
        patch("platform.system", return_value="Darwin"),
        patch(
            "odyssey.safety.environment._run_readonly_probe",
            side_effect=["1", "FPU VMM", "MacBookPro"],
        ),
    ):
        status = detect_virtual_environment()
        assert status.os_name == "Darwin"
        assert status.is_virtualized is True
        assert "sysctl:kern.hv_vmm_present=1" in status.indicators

    with (
        patch("platform.system", return_value="Windows"),
        patch.dict(os.environ, {"USERNAME": "WDAGUtilityAccount"}),
    ):
        status = detect_virtual_environment()
        assert status.os_name == "Windows"
        assert status.is_virtualized is True
        assert "windows-sandbox:WDAGUtilityAccount" in status.indicators

    with (
        patch("platform.system", return_value="Linux"),
        patch("odyssey.safety.environment._read_text_safe", return_value="QEMU Standard PC"),
    ):
        status = detect_virtual_environment()
        assert status.os_name == "Linux"
        assert status.is_virtualized is True


def test_sandbox_guard_subtrees_self_check_symlink_loop_and_snapshot_bounds(tmp_path: Path) -> None:
    import json

    forbidden_sub = (
        Path("C:\\Windows\\odyssey_sub") if os.name == "nt" else Path("/etc/odyssey_sub")
    )
    with pytest.raises(SandboxSecurityError, match="dangerous sandbox root"):
        SandboxGuard.initialize(forbidden_sub)

    sandbox = tmp_path / "loop_box"
    guard = SandboxGuard.initialize(sandbox)
    # Self-check of sandbox root must succeed cleanly (including macOS /tmp -> /private/tmp)
    assert guard.assert_confined(sandbox) == guard.root

    # SnapshotManager rejects path-traversal run_ids and empty sha256 manifest tampering
    sample = sandbox / "data.txt"
    sample.write_text("clean", encoding="utf-8")
    manager = SnapshotManager(guard)
    with pytest.raises(SandboxSecurityError, match="Invalid snapshot run_id"):
        manager.create_snapshot("../escape", [sample])

    manifest_path = manager.create_snapshot("run_valid", [sample])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][0]["sha256"] = ""
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    restored, verified = manager.restore_snapshot("run_valid")
    assert restored == 0 and verified == 0

    # Internal symlink loop pointing back to sandbox root must be rejected
    loop_link = sandbox / "loop"
    try:
        os.symlink(guard.root, loop_link)
    except OSError:
        pytest.skip("Symlinks require elevated privileges")
    with pytest.raises(SandboxSecurityError, match="symlink"):
        guard.assert_confined(loop_link / "data.txt")


def test_consent_handles_eof_and_none_stdin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from odyssey.models import SimulationMode
    from odyssey.safety.consent import request_educational_consent

    monkeypatch.setattr("sys.stdin", None)
    assert (
        request_educational_consent(
            target_dir=tmp_path,
            mode=SimulationMode.NON_DESTRUCTIVE,
            cipher_name="rot13",
            prefer_gui=False,
        )
        is False
    )

    monkeypatch.setattr("sys.stdin", object())
    monkeypatch.setattr("builtins.input", lambda _prompt: "CONSENT")
    assert (
        request_educational_consent(
            target_dir=tmp_path,
            mode=SimulationMode.NON_DESTRUCTIVE,
            cipher_name="rot13",
            prefer_gui=False,
        )
        is True
    )
