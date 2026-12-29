"""Safety guardrails: sandbox confinement, snapshots, VM detection, and consent."""

from odyssey.safety.consent import request_educational_consent
from odyssey.safety.environment import detect_virtual_environment
from odyssey.safety.sandbox import (
    SandboxGuard,
    SandboxSecurityError,
    SnapshotManager,
)

__all__ = [
    "SandboxGuard",
    "SandboxSecurityError",
    "SnapshotManager",
    "detect_virtual_environment",
    "request_educational_consent",
]
