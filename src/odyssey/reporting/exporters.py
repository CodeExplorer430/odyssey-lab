"""Forensic report exporters in JSON, CSV, Markdown, and standalone styled HTML."""

from __future__ import annotations

import csv
import html
import json
import re
from pathlib import Path

from odyssey.assets import get_logo_svg
from odyssey.constants import APP_NAME, APP_VERSION, COURSE_NAME, INSTITUTION
from odyssey.models import ScanReport


def export_json_report(report: ScanReport, output_path: Path) -> Path:
    """Write a structured UTF-8 JSON forensic scan report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return output_path


_CSV_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_csv_cell(value: str) -> str:
    """Neutralize leading spreadsheet formula triggers (OWASP CWE-1236)."""
    if value and value[0] in _CSV_FORMULA_PREFIXES:
        return f"'{value}"
    return value


def export_csv_report(report: ScanReport, output_path: Path) -> Path:
    """Write findings as a UTF-8 CSV spreadsheet for SOC/classroom analysis."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "severity",
        "finding_type",
        "file_path",
        "document_type",
        "sha256",
        "cipher_hint",
        "description",
        "detected_at",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for finding in report.findings:
            writer.writerow(
                [
                    _sanitize_csv_cell(finding.severity.value),
                    _sanitize_csv_cell(finding.finding_type),
                    _sanitize_csv_cell(finding.file_path),
                    _sanitize_csv_cell(finding.document_type or ""),
                    _sanitize_csv_cell(finding.file_hash or ""),
                    _sanitize_csv_cell(finding.cipher_hint or ""),
                    _sanitize_csv_cell(finding.description),
                    _sanitize_csv_cell(finding.detected_at),
                ]
            )
    return output_path


_BACKTICK_RUN_RE = re.compile(r"`+")


def _sanitize_md_cell(value: str) -> str:
    """Neutralize newlines, pipes, and backticks in GFM table cells / inline code."""
    return value.replace("\r", " ").replace("\n", " ").replace("|", "\\|").replace("`", "\\`")


def _markdown_fence(content: str) -> str:
    """Return a backtick fence strictly longer than any backtick run in content."""
    longest = max((len(m.group(0)) for m in _BACKTICK_RUN_RE.finditer(content)), default=0)
    return "`" * max(3, longest + 1)


def render_markdown_report(report: ScanReport) -> str:
    """Render a clean GitHub-Flavored Markdown forensic scan report."""
    safe_roots = ", ".join(f"`{_sanitize_md_cell(r)}`" for r in report.scanned_roots) or "None"
    lines: list[str] = [
        f"# {APP_NAME} — Forensic Scan Report",
        "",
        f"- **Version**: `{APP_VERSION}`",
        f"- **Institution**: {INSTITUTION} ({COURSE_NAME})",
        f"- **Scan Timestamp**: `{report.started_at}`",
        f"- **Duration**: `{report.duration_seconds:.3f}s`",
        f"- **Scanned Roots**: {safe_roots}",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Files Scanned | {report.files_scanned} |",
        f"| Total Findings | {report.threats_detected} |",
        f"| Encrypted Files | {report.encrypted_files_found} |",
        f"| Infected Files | {report.infected_files_found} |",
        f"| Simulator Artifacts | {report.artifacts_found} |",
        "",
    ]

    if report.document_types_scanned:
        lines.extend(["## Document Types Scanned", "", "| Extension | Count |", "|---|---:|"])
        for ext, count in sorted(report.document_types_scanned.items()):
            lines.append(f"| `{_sanitize_md_cell(ext)}` | {count} |")
        lines.append("")

    lines.append("## Detailed Findings")
    lines.append("")
    if not report.findings:
        lines.append("No threats detected. Scanned target appears clean.")
    else:
        lines.extend(
            [
                "| # | Severity | Type | File Path | SHA-256 (prefix) | Description |",
                "|---:|---|---|---|---|---|",
            ]
        )
        for idx, finding in enumerate(report.findings, 1):
            short_hash = (finding.file_hash or "N/A")[:16]
            safe_path = _sanitize_md_cell(finding.file_path)
            safe_desc = _sanitize_md_cell(finding.description)
            lines.append(
                f"| {idx} | **{finding.severity.value}** | `{finding.finding_type}` | "
                f"`{safe_path}` | `{short_hash}` | {safe_desc} |"
            )

    if report.decrypted_payload is not None:
        payload_json = json.dumps(report.decrypted_payload, indent=2)
        fence = _markdown_fence(payload_json)
        lines.extend(
            [
                "",
                "## Decrypted Simulator Payload",
                "",
                f"{fence}json",
                payload_json,
                fence,
            ]
        )
    lines.append("")
    return "\n".join(lines)


def export_markdown_report(report: ScanReport, output_path: Path) -> Path:
    """Write a Markdown forensic report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_markdown_report(report), encoding="utf-8")
    return output_path


def render_html_report(report: ScanReport) -> str:
    """Render a self-contained, XSS-safe styled HTML5 forensic scan report."""
    logo_svg = get_logo_svg()
    esc = html.escape

    rows_html: list[str] = []
    for idx, finding in enumerate(report.findings, 1):
        sev = finding.severity.value
        badge_cls = "sev-high" if sev == "HIGH" else ("sev-med" if sev == "MEDIUM" else "sev-low")
        short_hash = esc((finding.file_hash or "N/A")[:16])
        rows_html.append(
            "<tr>"
            f"<td>{idx}</td>"
            f'<td><span class="badge {badge_cls}">{esc(sev)}</span></td>'
            f"<td><code>{esc(finding.finding_type)}</code></td>"
            f"<td class='path-cell'><code>{esc(finding.file_path)}</code></td>"
            f"<td><code>{short_hash}</code></td>"
            f"<td>{esc(finding.description)}</td>"
            "</tr>"
        )

    findings_section = (
        '<p class="clean-banner">No threats detected. Target directory is clean.</p>'
        if not rows_html
        else (
            "<table><thead><tr>"
            "<th>#</th><th>Severity</th><th>Type</th><th>File</th>"
            "<th>SHA-256</th><th>Description</th>"
            "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table>"
        )
    )

    payload_html = ""
    if report.decrypted_payload is not None:
        pretty = esc(json.dumps(report.decrypted_payload, indent=2))
        payload_html = f"<h2>Decrypted Simulator Payload</h2><pre><code>{pretty}</code></pre>"

    roots_str = esc(", ".join(report.scanned_roots) or "(none)")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(APP_NAME)} — Forensic Scan Report</title>
<style>
  :root {{
    --bg: #0b1120; --surface: #131c31; --card: #1e293b; --border: #334155;
    --text: #f8fafc; --muted: #94a3b8; --gold: #d4af37; --teal: #14b8a6;
    --high: #ef4444; --med: #f59e0b; --ok: #22c55e;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif;
         background: var(--bg); color: var(--text); line-height: 1.5; padding: 2rem; }}
  .container {{ max-width: 1120px; margin: 0 auto; }}
  header {{ display: flex; align-items: center; gap: 1.25rem; background: var(--surface);
            border: 1px solid var(--border); border-radius: 14px; padding: 1.25rem 1.5rem; }}
  header svg {{ width: 64px; height: 64px; flex-shrink: 0; }}
  h1 {{ margin: 0; font-size: 1.5rem; color: var(--gold); }}
  .subtitle {{ margin: 0.25rem 0 0; color: var(--muted); font-size: 0.9rem; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
           gap: 1rem; margin: 1.5rem 0; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px;
           padding: 1rem 1.25rem; }}
  .card .label {{ font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em;
                  color: var(--muted); }}
  .card .value {{ font-size: 1.85rem; font-weight: 700; margin-top: 0.25rem; color: var(--text); }}
  .card.accent .value {{ color: var(--gold); }}
  .card.teal .value {{ color: var(--teal); }}
  h2 {{ margin-top: 2rem; color: var(--gold); font-size: 1.15rem; }}
  table {{ width: 100%; border-collapse: collapse; background: var(--surface);
           border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  th, td {{ padding: 0.7rem 0.85rem; text-align: left; border-bottom: 1px solid var(--border);
            font-size: 0.88rem; vertical-align: top; }}
  th {{ background: var(--card); color: var(--gold); font-weight: 600; }}
  .path-cell {{ word-break: break-all; max-width: 340px; }}
  .badge {{ display: inline-block; padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.75rem; font-weight: 700; }}
  .sev-high {{ background: rgba(239,68,68,0.18); color: #fca5a5; border: 1px solid var(--high); }}
  .sev-med {{ background: rgba(245,158,11,0.18); color: #fcd34d; border: 1px solid var(--med); }}
  .sev-low {{ background: rgba(20,184,166,0.18); color: #5eead4; border: 1px solid var(--teal); }}
  .clean-banner {{ padding: 1rem 1.25rem; border-radius: 10px; border: 1px solid var(--ok);
                   background: rgba(34,197,94,0.12); color: #86efac; }}
  pre {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
         padding: 1rem; overflow-x: auto; font-size: 0.84rem; }}
  footer {{ margin-top: 2.5rem; color: var(--muted); font-size: 0.8rem; text-align: center; }}
  @media print {{
    :root {{
      --bg: #ffffff; --surface: #ffffff; --card: #f8fafc; --border: #cbd5e1;
      --text: #0f172a; --muted: #475569; --gold: #735004; --teal: #0b5d56;
    }}
    body {{ background: #ffffff; color: #0f172a; padding: 1rem; }}
    header, .card, table, pre {{ background: #ffffff; border-color: #cbd5e1; }}
    th {{ background: #f1f5f9; color: #0f172a; }}
    .sev-high {{ background: #fef2f2; color: #991b1b; border-color: #b91c1c; }}
    .sev-med {{ background: #fffbeb; color: #92400e; border-color: #b45309; }}
    .sev-low {{ background: #f0fdfa; color: #0f766e; border-color: #0d9488; }}
    .clean-banner {{ background: #f0fdf4; color: #166534; border-color: #15803d; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    {logo_svg}
    <div>
      <h1>{esc(APP_NAME)} — Forensic Scan Report</h1>
      <p class="subtitle">{esc(INSTITUTION)} | {esc(COURSE_NAME)} | v{esc(APP_VERSION)}</p>
      <p class="subtitle">
        Roots: <code>{roots_str}</code> &bull;
        Timestamp: <code>{esc(report.started_at)}</code> &bull;
        Duration: {report.duration_seconds:.3f}s
      </p>
    </div>
  </header>

  <section class="kpis">
    <div class="card">
      <div class="label">Files Scanned</div>
      <div class="value">{report.files_scanned}</div>
    </div>
    <div class="card accent">
      <div class="label">Total Findings</div>
      <div class="value">{report.threats_detected}</div>
    </div>
    <div class="card teal">
      <div class="label">Encrypted Files</div>
      <div class="value">{report.encrypted_files_found}</div>
    </div>
    <div class="card">
      <div class="label">Infected Files</div>
      <div class="value">{report.infected_files_found}</div>
    </div>
    <div class="card">
      <div class="label">Artifacts</div>
      <div class="value">{report.artifacts_found}</div>
    </div>
  </section>

  <h2>Detection Findings</h2>
  {findings_section}
  {payload_html}

  <footer>Generated by {esc(APP_NAME)} v{esc(APP_VERSION)} — Educational Cybersecurity Lab</footer>
</div>
</body>
</html>
"""


def export_html_report(report: ScanReport, output_path: Path) -> Path:
    """Write a standalone HTML5 forensic report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_html_report(report), encoding="utf-8")
    return output_path
