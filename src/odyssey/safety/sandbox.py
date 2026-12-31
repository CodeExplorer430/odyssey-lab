"""Hard sandbox confinement and SHA-256 snapshot management."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from odyssey.constants import (
    APP_NAME,
    APP_VERSION,
    SANDBOX_MARKER_FILE,
    SNAPSHOT_DIR_NAME,
    SNAPSHOT_MANIFEST_FILE,
)
from odyssey.logging_utils import calculate_sha256, utc_now_iso


class SandboxSecurityError(PermissionError):
    """Raised when an operation violates Odyssey sandbox confinement rules."""


def _forbidden_exact_roots() -> tuple[Path, ...]:
    """Return sensitive directories forbidden as an exact sandbox root."""
    roots: list[Path] = [Path.home().resolve(), Path("/").resolve()]
    if os.name == "nt":
        system_drive = os.environ.get("SYSTEMDRIVE", "C:")
        roots.extend(
            [Path(f"{system_drive}\\").resolve(), Path(f"{system_drive}\\Users").resolve()]
        )
    else:
        roots.append(Path("/var"))
    return tuple(roots)


def _forbidden_system_trees() -> tuple[Path, ...]:
    """Return OS system trees where both root and all subdirectories are forbidden."""
    if os.name == "nt":
        system_drive = os.environ.get("SYSTEMDRIVE", "C:")
        return (
            Path(f"{system_drive}\\Windows"),
            Path(f"{system_drive}\\Program Files"),
            Path(f"{system_drive}\\Program Files (x86)"),
        )
    return (
        Path("/etc"),
        Path("/usr"),
        Path("/bin"),
        Path("/sbin"),
        Path("/System"),
        Path("/Library"),
        Path("/Applications"),
    )


def _is_forbidden_sandbox_root(candidate: Path) -> bool:
    """Return True if candidate is a forbidden system/home directory or OS subtree."""
    resolved = candidate.resolve()
    if resolved == resolved.parent:
        return True
    for forbidden in _forbidden_exact_roots():
        try:
            if resolved == forbidden.resolve():
                return True
        except OSError:
            continue
    for tree in _forbidden_system_trees():
        try:
            tree_resolved = tree.resolve()
            if resolved == tree_resolved or resolved.is_relative_to(tree_resolved):
                return True
        except OSError:
            continue
    return False


class SandboxGuard:
    """Enforces strict path confinement and symlink rejection within a sandbox."""

    def __init__(self, root: Path, *, require_marker: bool = True) -> None:
        if root.is_symlink():
            raise SandboxSecurityError(f"Sandbox root must not be a symlink: {root}")
        resolved = root.resolve()
        if _is_forbidden_sandbox_root(resolved):
            raise SandboxSecurityError(f"Refusing dangerous sandbox root: {resolved}")
        if not resolved.exists() or not resolved.is_dir():
            raise SandboxSecurityError(f"Sandbox directory does not exist: {resolved}")
        marker = resolved / SANDBOX_MARKER_FILE
        if marker.is_symlink():
            raise SandboxSecurityError(f"Sandbox marker must not be a symlink: {marker}")
        if require_marker and not marker.is_file():
            raise SandboxSecurityError(
                f"Directory '{resolved}' is not marked as an Odyssey sandbox "
                f"(missing '{SANDBOX_MARKER_FILE}'). Initialize with --init-sandbox."
            )
        self._root = resolved

    @property
    def root(self) -> Path:
        """Canonicalized sandbox root path."""
        return self._root

    @classmethod
    def initialize(cls, target_dir: Path) -> SandboxGuard:
        """Create (if needed) and mark a safe isolated sandbox directory."""
        if target_dir.is_symlink():
            raise SandboxSecurityError(f"Sandbox root must not be a symlink: {target_dir}")
        resolved = target_dir.resolve()
        if _is_forbidden_sandbox_root(resolved):
            raise SandboxSecurityError(f"Refusing dangerous sandbox root: {resolved}")
        resolved.mkdir(parents=True, exist_ok=True)
        marker = resolved / SANDBOX_MARKER_FILE
        if marker.is_symlink():
            raise SandboxSecurityError(f"Sandbox marker must not be a symlink: {marker}")
        if not marker.exists():
            payload = {
                "application": APP_NAME,
                "version": APP_VERSION,
                "initialized_at": utc_now_iso(),
                "purpose": "Isolated educational sandbox directory",
            }
            marker.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return cls(resolved, require_marker=True)

    def assert_confined(self, target_path: Path) -> Path:
        """Verify target_path lies strictly inside sandbox root with no symlinks."""
        candidate = target_path if target_path.is_absolute() else self._root / target_path

        if candidate.is_symlink():
            raise SandboxSecurityError(f"Refusing symlink inside sandbox: {candidate}")

        resolved = candidate.resolve()
        if not resolved.is_relative_to(self._root):
            raise SandboxSecurityError(
                f"Path escapes sandbox boundary: {resolved} is outside {self._root}"
            )
        if resolved == self._root:
            return resolved

        # Check every parent segment inside sandbox root for symlinks (stops above root)
        for parent in candidate.parents:
            try:
                parent_resolved = parent.resolve()
            except OSError:
                break
            if not parent_resolved.is_relative_to(self._root):
                break
            if parent.is_symlink():
                raise SandboxSecurityError(f"Refusing symlink parent path: {parent}")
            if parent_resolved == self._root:
                break

        return resolved


class SnapshotManager:
    """Captures and restores byte-identical pre-run sandbox snapshots."""

    def __init__(self, guard: SandboxGuard) -> None:
        self._guard = guard
        self._base_dir = guard.root / SNAPSHOT_DIR_NAME

    @property
    def base_dir(self) -> Path:
        """Directory holding snapshot bundles inside the sandbox."""
        return self._base_dir

    def _resolve_snapshot_dir(self, run_id: str) -> Path:
        """Validate run_id stays directly inside the snapshot directory."""
        if not run_id or run_id in {".", ".."} or "/" in run_id or "\\" in run_id:
            raise SandboxSecurityError(f"Invalid snapshot run_id: {run_id!r}")
        base_resolved = self._guard.assert_confined(self._base_dir)
        snap_dir = self._guard.assert_confined(self._base_dir / run_id)
        if snap_dir.parent != base_resolved:
            raise SandboxSecurityError(f"Snapshot directory escapes base: {snap_dir}")
        return snap_dir

    def create_snapshot(self, run_id: str, files: list[Path]) -> Path:
        """Copy all target files verbatim with SHA-256 digests before mutation."""
        snap_dir = self._resolve_snapshot_dir(run_id)
        files_dir = snap_dir / "files"
        files_dir.mkdir(parents=True, exist_ok=True)

        entries: list[dict[str, Any]] = []
        for src in files:
            confined_src = self._guard.assert_confined(src)
            if not confined_src.is_file():
                continue
            rel_path = confined_src.relative_to(self._guard.root)
            dest = self._guard.assert_confined(files_dir / rel_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(confined_src, dest)
            entries.append(
                {
                    "relative_path": rel_path.as_posix(),
                    "sha256": calculate_sha256(confined_src),
                    "size_bytes": confined_src.stat().st_size,
                }
            )

        manifest = {
            "run_id": run_id,
            "created_at": utc_now_iso(),
            "file_count": len(entries),
            "files": entries,
        }
        manifest_path = snap_dir / SNAPSHOT_MANIFEST_FILE
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest_path

    def list_snapshots(self) -> list[str]:
        """List available snapshot run IDs ordered oldest to newest."""
        if self._base_dir.is_symlink() or not self._base_dir.is_dir():
            return []
        run_ids: list[str] = []
        for child in sorted(self._base_dir.iterdir()):
            if child.is_symlink() or not child.is_dir():
                continue
            manifest_file = child / SNAPSHOT_MANIFEST_FILE
            if not manifest_file.is_symlink() and manifest_file.is_file():
                run_ids.append(child.name)
        return run_ids

    def snapshot_entry_count(self, run_id: str) -> int:
        """Return total number of files recorded in the given snapshot manifest."""
        snap_dir = self._resolve_snapshot_dir(run_id)
        manifest_path = snap_dir / SNAPSHOT_MANIFEST_FILE
        if manifest_path.is_symlink() or not manifest_path.is_file():
            return 0
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = manifest.get("files", [])
        return len(files) if isinstance(files, list) else 0

    def restore_snapshot(self, run_id: str | None = None) -> tuple[int, int]:
        """Restore files from a snapshot and verify SHA-256 digests.

        Returns:
            Tuple of (restored_file_count, verified_hash_count).
        """
        snapshots = self.list_snapshots()
        if not snapshots:
            return 0, 0
        chosen = run_id if run_id is not None else snapshots[-1]
        snap_dir = self._resolve_snapshot_dir(chosen)
        manifest_path = snap_dir / SNAPSHOT_MANIFEST_FILE
        if manifest_path.is_symlink() or not manifest_path.is_file():
            return 0, 0

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files_dir = snap_dir / "files"
        restored = 0
        verified = 0

        for entry in manifest.get("files", []):
            if not isinstance(entry, dict) or "relative_path" not in entry:
                continue
            rel = Path(entry["relative_path"])
            if rel.is_absolute() or ".." in rel.parts:
                raise SandboxSecurityError(f"Unsafe snapshot relative_path: {rel}")
            backup_file = self._guard.assert_confined(files_dir / rel)
            target_file = self._guard.assert_confined(self._guard.root / rel)
            if not backup_file.is_file():
                continue
            expected_sha = entry.get("sha256")
            if not isinstance(expected_sha, str) or not expected_sha.strip():
                # Refuse to restore entries lacking an integrity digest
                continue
            if calculate_sha256(backup_file) != expected_sha:
                # Refuse to overwrite user files with a tampered snapshot backup
                continue
            target_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup_file, target_file)
            restored += 1
            if calculate_sha256(target_file) == expected_sha:
                verified += 1

        return restored, verified
