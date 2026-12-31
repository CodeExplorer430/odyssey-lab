"""Cross-platform logging and console output helpers."""

from __future__ import annotations

import contextlib
import hashlib
import logging
import sys
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

LogObserver = Callable[[str, str], None]


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def calculate_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file in fixed-size chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_console_text(text: str) -> str:
    """Ensure text can be encoded safely on the current stdout encoding."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
        return text
    except (UnicodeEncodeError, LookupError):
        return text.encode("ascii", errors="replace").decode("ascii")


class EventLogger:
    """Structured event logger with optional file sink and observer callbacks."""

    def __init__(self, name: str, log_file: Path | None = None) -> None:
        self._logger = logging.getLogger(name)
        self._log_file = log_file
        self._observers: list[LogObserver] = []
        self._lock = threading.Lock()

    def subscribe(self, observer: LogObserver) -> None:
        """Register an observer callback without duplicating subscriptions."""
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def unsubscribe(self, observer: LogObserver) -> None:
        """Remove an observer callback if registered."""
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def log(self, message: str, category: str = "INFO") -> None:
        """Record an event to file sink, standard logging, and observers."""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        line = f"[{timestamp}] [{category}] {message}"
        with self._lock:
            if self._log_file is not None:
                with contextlib.suppress(OSError):
                    self._log_file.parent.mkdir(parents=True, exist_ok=True)
                    with self._log_file.open("a", encoding="utf-8") as handle:
                        handle.write(f"{line}\n")
            observers = list(self._observers)

        level = logging.ERROR if category == "ERROR" else logging.INFO
        if category == "WARNING":
            level = logging.WARNING
        self._logger.log(level, "%s", message)

        for observer in observers:
            try:
                observer(category, message)
            except Exception:
                self._logger.debug("Log observer raised an error", exc_info=True)
