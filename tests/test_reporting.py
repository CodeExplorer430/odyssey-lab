"""Tests for JSON, Markdown, and standalone XSS-safe HTML forensic report exporters."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from odyssey.models import ScanReport, ThreatFinding, ThreatSeverity
from odyssey.reporting import (
    export_csv_report,
    export_html_report,
    export_json_report,
    export_markdown_report,
)


def test_report_exporters_escape_untrusted_filenames_and_embed_svg(tmp_path: Path) -> None:
    evil_name = '/tmp/<script>alert("xss")</script>_ODYSSEY_ENCRYPTED.txt'
    report = ScanReport(
        scanned_roots=[str(tmp_path)],
        started_at="2026-12-29T00:00:00+00:00",
        duration_seconds=0.042,
        files_scanned=3,
        encrypted_files_found=1,
        infected_files_found=0,
        artifacts_found=1,
        document_types_scanned={".txt": 2, ".json": 1},
        findings=[
            ThreatFinding(
                finding_type="encrypted_file",
                file_path=evil_name,
                severity=ThreatSeverity.HIGH,
                description="Encrypted artifact <img src=x onerror=alert(1)>",
                file_hash="a" * 64,
                document_type=".txt",
            )
        ],
        decrypted_payload={"virus_identification": {"name": "Odyssey Security Lab"}},
    )

    json_out = export_json_report(report, tmp_path / "out" / "report.json")
    csv_out = export_csv_report(report, tmp_path / "out" / "report.csv")
    md_out = export_markdown_report(report, tmp_path / "out" / "report.md")
    html_out = export_html_report(report, tmp_path / "out" / "report.html")

    parsed_json = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed_json["threats_detected"] == 1

    with csv_out.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][:3] == ["severity", "finding_type", "file_path"]
    assert len(rows) == 2
    assert rows[1][0] == "HIGH"
    assert rows[1][1] == "encrypted_file"

    # CSV formula injection (CWE-1236) neutralization across all dangerous prefixes
    formula_report = ScanReport(
        scanned_roots=[str(tmp_path)],
        started_at="2026-12-31T00:00:00+00:00",
        findings=[
            ThreatFinding(
                finding_type="encrypted_file",
                file_path="=CMD|' /C calc'!A0_ODYSSEY_ENCRYPTED.txt",
                severity=ThreatSeverity.HIGH,
                description="+SUM(1,1) | pipe",
            ),
            ThreatFinding(
                finding_type="encrypted_file",
                file_path="-2+3",
                severity=ThreatSeverity.HIGH,
                description="@SUM(A1:A2)",
            ),
            ThreatFinding(
                finding_type="encrypted_file",
                file_path="\t=tab_attack",
                severity=ThreatSeverity.HIGH,
                description="\r=cr_attack",
            ),
        ],
    )
    formula_csv = export_csv_report(formula_report, tmp_path / "out" / "formula.csv")
    with formula_csv.open("r", encoding="utf-8", newline="") as handle:
        f_rows = list(csv.reader(handle))
    assert f_rows[1][2].startswith("'=")
    assert f_rows[1][6].startswith("'+")
    assert f_rows[2][2].startswith("'-")
    assert f_rows[2][6].startswith("'@")
    assert f_rows[3][2].startswith("'\t")
    assert f_rows[3][6].startswith("'\r")

    formula_md = export_markdown_report(formula_report, tmp_path / "out" / "formula.md")
    assert r"\|" in formula_md.read_text(encoding="utf-8")

    md_text = md_out.read_text(encoding="utf-8")
    assert "# Odyssey Security Lab" in md_text
    assert "aaaaaaaaaaaaaaaa" in md_text
    assert "Decrypted Simulator Payload" in md_text

    html_text = html_out.read_text(encoding="utf-8")
    assert "<svg" in html_text
    assert "<script>alert" not in html_text
    assert "&lt;script&gt;alert" in html_text
    assert "<img src=x" not in html_text
    assert "&lt;img src=x" in html_text


def test_markdown_sanitization_dynamic_fence_and_html_print_styles(tmp_path: Path) -> None:
    report = ScanReport(
        scanned_roots=[f"{tmp_path}/bad`root\nline2"],
        started_at="2026-12-31T00:00:00+00:00",
        files_scanned=1,
        findings=[
            ThreatFinding(
                finding_type="encrypted_file",
                file_path="evil`\npath|name.txt",
                severity=ThreatSeverity.HIGH,
                description="line1\nline2 `code` | pipe",
            )
        ],
        decrypted_payload={"note": "breakout ``` fence test"},
    )
    md_out = export_markdown_report(report, tmp_path / "safe.md")
    md_text = md_out.read_text(encoding="utf-8")
    assert "````json" in md_text
    assert "evil\\` path\\|name.txt" in md_text
    assert "line1 line2 \\`code\\` \\| pipe" in md_text

    html_out = export_html_report(report, tmp_path / "print.html")
    html_text = html_out.read_text(encoding="utf-8")
    assert "@media print" in html_text
    assert "--text: #0f172a;" in html_text
