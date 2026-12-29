"""Antivirus detection, quarantine management, recovery, and real-time watch engines."""

from odyssey.antivirus.quarantine import QuarantineManager
from odyssey.antivirus.remediation import AntivirusRemediator
from odyssey.antivirus.scanner import AntivirusScanner
from odyssey.antivirus.signatures import SignatureDatabase
from odyssey.antivirus.watcher import SandboxWatcher, WatchEvent

__all__ = [
    "AntivirusRemediator",
    "AntivirusScanner",
    "QuarantineManager",
    "SandboxWatcher",
    "SignatureDatabase",
    "WatchEvent",
]
