"""Shared constants for Odyssey Security Lab."""

from __future__ import annotations

APP_NAME = "Odyssey Security Lab"
APP_VERSION = "4.1.3"
INSTITUTION = "National Teachers College"
COURSE_NAME = "PC7: Information Assurance and Security 1"
MAX_CONTENT_SCAN_BYTES = 5 * 1024 * 1024  # 5 MiB safety cap for full-text scans

# Primary signature plus legacy v2.x signature for full backward detection compatibility
VIRUS_SIGNATURE = "ODYSSEY_LAB_V3_NTC"
LEGACY_VIRUS_SIGNATURE = "ODYSSEY_VIRUS_2025_NTC"
ALL_SIGNATURES: tuple[str, ...] = (VIRUS_SIGNATURE, LEGACY_VIRUS_SIGNATURE)

# Sandbox & quarantine filenames/directories
DEFAULT_SANDBOX_DIR = "odyssey_test_environment"
DEFAULT_QUARANTINE_DIR = "odyssey_antivirus_quarantine"
SANDBOX_MARKER_FILE = ".odyssey_sandbox"
SNAPSHOT_DIR_NAME = ".odyssey_snapshot"
SNAPSHOT_MANIFEST_FILE = "snapshot_manifest.json"

INFECTION_MARKER_FILE = ".odyssey_infection_marker"
ENCRYPTED_PAYLOAD_FILE = "odyssey_encrypted_payload.dat"
ENCRYPTION_MANIFEST_FILE = "odyssey_encryption_manifest.json"
INFECTION_MANIFEST_FILE = "odyssey_infection_manifest.json"
SIMULATOR_LOG_FILE = "odyssey_activity.log"
ANTIVIRUS_LOG_FILE = "antivirus_activity.log"

ENCRYPTED_SUFFIX = "_ODYSSEY_ENCRYPTED"
INFECTED_SUFFIX = "_ODYSSEY_INFECTED"
RECOVERED_SUFFIX = "_RECOVERED"
LOCKED_PREFIX = "ODYSSEY_LOCKED_"

TEXT_EXTENSIONS: tuple[str, ...] = (
    ".txt",
    ".md",
    ".csv",
    ".tsv",
    ".json",
    ".xml",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".sql",
    ".html",
    ".css",
    ".rtf",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".cs",
    ".go",
    ".rs",
    ".php",
    ".rb",
    ".sh",
    ".ps1",
    ".bat",
)
OPENDOC_EXTENSIONS: tuple[str, ...] = (".odt", ".ods", ".odp")
OFFICE_EXTENSIONS: tuple[str, ...] = (".docx", ".pdf", ".xlsx", ".pptx")
SUPPORTED_EXTENSIONS: tuple[str, ...] = TEXT_EXTENSIONS + OPENDOC_EXTENSIONS + OFFICE_EXTENSIONS

ARTIFACT_FILENAMES: frozenset[str] = frozenset(
    {
        INFECTION_MARKER_FILE,
        ENCRYPTED_PAYLOAD_FILE,
        ENCRYPTION_MANIFEST_FILE,
        INFECTION_MANIFEST_FILE,
        SIMULATOR_LOG_FILE,
        ANTIVIRUS_LOG_FILE,
        "virus_activity.log",
    }
)

DEFAULT_SUBSTITUTION_KEYWORD = "ODYSSEY"

EDUCATIONAL_MESSAGES: tuple[str, ...] = (
    "Odyssey Security Lab - Non-Destructive Educational Simulation",
    "Classical Cryptography Demonstration - National Teachers College",
    "PC7 Information Assurance and Security 1 - Malware Analysis & Antivirus Lab",
)
