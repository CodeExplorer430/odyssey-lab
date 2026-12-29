"""Human-readable label mappings and plain-English report formatters."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

CIPHER_LABELS: dict[str, str] = {
    "rot13": "ROT13 (Caesar Shift 13)",
    "caesar": "Caesar Cipher (Custom Shift)",
    "atbash": "Atbash (Alphabet Reversal)",
    "baconian": "Baconian (5-Bit A/B Code)",
    "substitution": "Substitution (Keyword Alphabet)",
    "vigenere": "Vigenere (Polyalphabetic Key)",
}

CIPHER_DESCRIPTIONS: dict[str, str] = {
    "rot13": "Shifts every letter by 13 places; applying it twice restores the original text.",
    "caesar": "Shifts ASCII letters by a custom key (1-25) while keeping case and punctuation.",
    "atbash": "Mirrors the alphabet (A <-> Z, B <-> Y); self-inverse with zero key secrecy.",
    "baconian": "Encodes each letter as a 5-character A/B pattern; preserves non-letters cleanly.",
    "substitution": "Builds a custom 26-letter permutation from a keyword (default: ODYSSEY).",
    "vigenere": "Applies a repeating keyword of Caesar shifts, flattening letter frequencies.",
}

MODE_LABELS: dict[str, str] = {
    "non-destructive": "Non-Destructive Copy (Safe Default)",
    "reversible-replace": "Reversible Replace (Auto-Snapshot)",
}

FINDING_TYPE_LABELS: dict[str, str] = {
    "encrypted_file": "Encrypted File",
    "infected_copy": "Marker-Tagged Copy",
    "infected_file": "Infected File Markers",
    "virus_artifact": "Simulator Artifact",
    "signature_match": "Signature Match",
    "heuristic_cipher": "Suspected Ciphertext (Heuristic)",
}


def cipher_label(name: str) -> str:
    """Return user-friendly display label for a cipher identifier."""
    return CIPHER_LABELS.get(name.lower(), name.upper())


def mode_label(mode: str) -> str:
    """Return user-friendly display label for a simulation mode."""
    return MODE_LABELS.get(mode.lower(), mode)


def finding_label(finding_type: str) -> str:
    """Return user-friendly display label for an antivirus finding type."""
    return FINDING_TYPE_LABELS.get(finding_type, finding_type.replace("_", " ").title())


def format_readable_summary(data: Mapping[str, Any], title: str = "Summary") -> str:
    """Convert structured Odyssey report/finding JSON into clean plain-English text."""
    lines: list[str] = [title, "=" * len(title), ""]

    # Simulation Report layout
    if "run_id" in data and "files_discovered" in data:
        lines.extend(
            [
                f"Run ID            : {data.get('run_id', 'N/A')}",
                f"Simulation Mode   : {mode_label(str(data.get('mode', '')))}",
                f"Cipher Used       : {cipher_label(str(data.get('cipher_name', '')))}",
                f"Sandbox Directory : {data.get('target_dir', 'N/A')}",
                f"Duration          : {float(data.get('duration_seconds', 0.0)):.2f} seconds",
                "",
                "Activity Summary",
                "----------------",
                f"  Eligible files found      : {data.get('files_discovered', 0)}",
                f"  Encrypted copies created  : {data.get('files_encrypted', 0)}",
                f"  Marker copies created     : {data.get('files_infected', 0)}",
                f"  Temporary locks restored  : {data.get('files_locked_and_restored', 0)}",
                f"  Pre-run SHA-256 snapshot  : "
                f"{data.get('snapshot_id') or 'Not needed (non-destructive)'}",
            ]
        )
        doc_types = data.get("document_types_processed")
        if isinstance(doc_types, Mapping) and doc_types:
            lines.extend(["", "Processed File Types", "--------------------"])
            for ext, count in sorted(doc_types.items()):
                lines.append(f"  {ext:<10} : {count} file(s)")
        warnings = data.get("warnings")
        if isinstance(warnings, list) and warnings:
            lines.extend(["", "Notices", "-------"])
            for warn in warnings:
                lines.append(f"  - {warn}")
        return "\n".join(lines)

    # Single Threat Finding layout
    if "finding_type" in data and "file_path" in data:
        fpath = str(data.get("file_path", ""))
        lines.extend(
            [
                f"Threat Category : {finding_label(str(data.get('finding_type', '')))}",
                f"Severity        : {data.get('severity', 'MEDIUM')}",
                f"File Name       : {Path(fpath).name}",
                f"Full Path       : {fpath}",
                f"Document Type   : {data.get('document_type') or 'Unknown'}",
                f"SHA-256 Digest  : {data.get('file_hash') or 'Not computed'}",
                f"Detected At     : {data.get('detected_at') or 'N/A'}",
                "",
                "Details",
                "-------",
                f"  {data.get('description', 'No additional details.')}",
            ]
        )
        indicators = data.get("indicators")
        if isinstance(indicators, list) and indicators:
            lines.extend(["", "Matched Indicators", "------------------"])
            for ind in indicators:
                lines.append(f"  - {ind}")
        return "\n".join(lines)

    # Scan Overview / Decrypted Payload layout
    if "scanned_roots" in data:
        roots = data.get("scanned_roots", [])
        root_str = ", ".join(str(r) for r in roots) if isinstance(roots, list) else str(roots)
        lines.extend(
            [
                f"Scanned Location  : {root_str or '(none)'}",
                f"Scan Duration     : {float(data.get('duration_seconds', 0.0)):.3f} seconds",
            ]
        )
        doc_types = data.get("document_types_scanned")
        if isinstance(doc_types, Mapping) and doc_types:
            lines.extend(["", "Scanned File Types", "------------------"])
            for ext, count in sorted(doc_types.items()):
                lines.append(f"  {ext:<10} : {count} file(s)")

        payload = data.get("decrypted_payload")
        if isinstance(payload, Mapping):
            vid = payload.get("virus_identification", {})
            crypto = payload.get("cryptographic_implementation", {})
            exec_meta = payload.get("execution_metadata", {})
            lines.extend(["", "Decrypted Simulator Payload", "---------------------------"])
            if isinstance(vid, Mapping):
                lines.append(
                    f"  Simulator  : {vid.get('name', 'Odyssey')} ({vid.get('version', '')})"
                )
                lines.append(f"  Signature  : {vid.get('signature', 'N/A')}")
            if isinstance(crypto, Mapping):
                algo = str(crypto.get("algorithm", "rot13"))
                lines.append(f"  Cipher     : {cipher_label(algo)}")
                if "shift" in crypto:
                    lines.append(f"  Shift      : {crypto['shift']}")
                if "key" in crypto:
                    lines.append(f"  Key        : {crypto['key']}")
            if isinstance(exec_meta, Mapping):
                lines.append(f"  Run ID     : {exec_meta.get('run_id', 'N/A')}")
                lines.append(f"  Encrypted  : {exec_meta.get('files_encrypted', 0)} file(s)")
        else:
            lines.extend(["", "No encrypted simulator payload was found in the scanned directory."])
        return "\n".join(lines)

    # Generic human-readable fallback for any arbitrary mapping
    for key, val in data.items():
        pretty_key = str(key).replace("_", " ").title()
        if isinstance(val, Mapping):
            lines.append(f"{pretty_key}:")
            for sub_k, sub_v in val.items():
                lines.append(f"  {str(sub_k).replace('_', ' ').title()}: {sub_v}")
        elif isinstance(val, list):
            joined = ", ".join(str(v) for v in val) if val else "(none)"
            lines.append(f"{pretty_key}: {joined}")
        else:
            lines.append(f"{pretty_key}: {val}")
    return "\n".join(lines)
