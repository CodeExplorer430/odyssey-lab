"""Cross-device safe quarantine manager with SHA-256 verified restore and purge."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from odyssey.constants import APP_NAME, APP_VERSION, ENCRYPTED_SUFFIX
from odyssey.logging_utils import EventLogger, calculate_sha256, utc_now_iso
from odyssey.models import QuarantineRecord


class QuarantineManager:
    """Manages quarantined threat files with integrity metadata and restore support."""

    def __init__(self, quarantine_dir: Path, logger: EventLogger | None = None) -> None:
        self._dir = quarantine_dir.resolve()
        self._logger = logger or EventLogger("odyssey.quarantine")

    @property
    def quarantine_dir(self) -> Path:
        """Resolved quarantine storage directory."""
        return self._dir

    def initialize(self) -> Path:
        """Ensure quarantine directory and metadata index file exist."""
        self._dir.mkdir(parents=True, exist_ok=True)
        info_path = self._dir / "quarantine_info.json"
        if not info_path.exists():
            info = {
                "created_at": utc_now_iso(),
                "application": APP_NAME,
                "version": APP_VERSION,
                "purpose": "Isolated educational antivirus quarantine",
            }
            info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
        return self._dir

    def quarantine_file(self, file_path: Path, reason: str) -> QuarantineRecord:
        """Move a detected file into quarantine safely across filesystems."""
        self.initialize()
        if file_path.is_symlink() or file_path.parent.is_symlink():
            raise ValueError(f"Refusing to quarantine symlink: {file_path}")
        source = file_path.resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Cannot quarantine missing file: {source}")

        file_hash = calculate_sha256(source)
        file_size = source.stat().st_size
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        qid = f"{stamp}_{uuid.uuid4().hex[:8]}"
        dest = self._dir / f"{qid}_{source.name}"

        shutil.move(str(source), str(dest))

        record = QuarantineRecord(
            quarantine_id=qid,
            original_path=str(source),
            quarantined_path=str(dest),
            quarantined_at=utc_now_iso(),
            reason=reason,
            sha256=file_hash,
            file_size=file_size,
            encrypted_file=ENCRYPTED_SUFFIX in source.name,
        )
        meta_path = self._meta_path(dest)
        meta_path.write_text(json.dumps(record.to_dict(), indent=2), encoding="utf-8")
        self._logger.log(f"Quarantined {source.name} -> {dest.name} ({reason})", "REMOVAL")
        return record

    def list_records(self) -> list[QuarantineRecord]:
        """List all quarantined file metadata records."""
        if not self._dir.is_dir():
            return []
        records: list[QuarantineRecord] = []
        for meta_path in sorted(self._dir.glob("*.metadata.json")):
            try:
                raw = json.loads(meta_path.read_text(encoding="utf-8"))
                records.append(QuarantineRecord(**raw))
            except (OSError, TypeError, ValueError) as exc:
                self._logger.log(f"Skipping unreadable metadata {meta_path.name}: {exc}", "WARNING")
        return records

    def restore_item(
        self,
        quarantine_id: str,
        *,
        destination: Path | None = None,
        verify_hash: bool = True,
        overwrite: bool = False,
    ) -> Path:
        """Restore a quarantined file back to its original (or custom) location."""
        record = self._find_record(quarantine_id)
        q_path = Path(record.quarantined_path).resolve()
        if not q_path.is_relative_to(self._dir):
            raise ValueError(f"Quarantined path escapes vault directory: {q_path}")
        if not q_path.is_file():
            raise FileNotFoundError(f"Quarantined payload missing: {q_path}")

        if verify_hash:
            actual_hash = calculate_sha256(q_path)
            if actual_hash != record.sha256:
                raise ValueError(
                    f"SHA-256 mismatch for quarantine item {quarantine_id}: "
                    f"expected {record.sha256}, got {actual_hash}"
                )

        target = destination if destination is not None else Path(record.original_path)
        if target.is_symlink():
            raise ValueError(f"Refusing to restore over symlink: {target}")
        target = target.resolve()
        if target.is_dir():
            raise ValueError(f"Refusing to restore over directory: {target}")
        if target.exists() and not overwrite:
            raise FileExistsError(
                f"Restore destination already exists: {target}. "
                "Specify a custom destination or overwrite=True."
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(q_path), str(target))

        meta_path = self._meta_path(q_path)
        if meta_path.exists():
            meta_path.unlink()

        self._logger.log(f"Restored quarantine item {quarantine_id} -> {target}", "SUCCESS")
        return target

    def _purge_record(self, record: QuarantineRecord) -> bool:
        q_path = Path(record.quarantined_path).resolve()
        if not q_path.is_relative_to(self._dir):
            raise ValueError(f"Quarantined path escapes vault directory: {q_path}")
        meta_path = self._meta_path(q_path)
        removed = False
        if q_path.exists():
            q_path.unlink()
            removed = True
        if meta_path.exists():
            meta_path.unlink()
        if removed:
            self._logger.log(f"Purged quarantine item {record.quarantine_id}", "REMOVAL")
        return removed

    def purge_item(self, quarantine_id: str) -> bool:
        """Permanently delete a single quarantined file and its metadata."""
        return self._purge_record(self._find_record(quarantine_id))

    def purge_all(self) -> int:
        """Permanently delete all quarantined files."""
        count = 0
        for record in self.list_records():
            if self._purge_record(record):
                count += 1
        return count

    def _find_record(self, quarantine_id: str) -> QuarantineRecord:
        for record in self.list_records():
            if record.quarantine_id == quarantine_id:
                return record
        raise KeyError(f"Quarantine item not found: {quarantine_id}")

    @staticmethod
    def _meta_path(quarantined_file: Path) -> Path:
        return Path(f"{quarantined_file}.metadata.json")
