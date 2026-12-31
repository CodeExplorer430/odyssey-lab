"""End-to-end CLI round-trip tests across all 6 cipher modes and both safety modes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from odyssey.cli.av_cli import main as av_main
from odyssey.cli.lab_cli import build_parser as lab_parser
from odyssey.cli.sim_cli import main as sim_main


@pytest.mark.parametrize(
    "cipher", ["rot13", "caesar", "atbash", "baconian", "substitution", "vigenere"]
)
@pytest.mark.parametrize("mode", ["non-destructive", "reversible-replace"])
def test_full_cli_e2e_lifecycle(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    cipher: str,
    mode: str,
) -> None:
    sandbox = tmp_path / f"box_{cipher}_{mode}"
    quarantine = tmp_path / f"q_{cipher}_{mode}"

    sim_args = [
        "--target",
        str(sandbox),
        "--init-sandbox",
        "--seed-samples",
        "--cipher",
        cipher,
        "--shift",
        "7",
        "--key",
        "ODYSSEY",
        "--mode",
        mode,
        "--lock-seconds",
        "0",
        "--no-gui",
        "--yes-sandbox-consent",
        "--allow-non-vm",
        "--json",
    ]
    assert sim_main(sim_args) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["files_encrypted"] == 4

    # Scan detects threats
    assert (
        av_main(["--quarantine-dir", str(quarantine), "scan", "--target", str(sandbox), "--json"])
        == 0
    )
    scan1 = json.loads(capsys.readouterr().out)
    assert scan1["threats_detected"] > 0
    assert scan1["decrypted_payload"] is not None

    # Recover & clean
    assert (
        av_main(
            [
                "--quarantine-dir",
                str(quarantine),
                "recover",
                "--target",
                str(sandbox),
                "--quarantine-threats",
                "--yes",
                "--json",
            ]
        )
        == 0
    )
    rec = json.loads(capsys.readouterr().out)
    assert rec["errors"] == []
    assert (sandbox / "student_notes.txt").is_file()

    # Re-scan confirms zero threats remain
    assert (
        av_main(["--quarantine-dir", str(quarantine), "scan", "--target", str(sandbox), "--json"])
        == 0
    )
    scan2 = json.loads(capsys.readouterr().out)
    assert scan2["threats_detected"] == 0

    # Quarantine list + purge via CLI
    assert av_main(["--quarantine-dir", str(quarantine), "quarantine", "list", "--json"]) == 0
    q_items = json.loads(capsys.readouterr().out)
    assert len(q_items) > 0
    assert av_main(["--quarantine-dir", str(quarantine), "quarantine", "purge", "--all"]) == 0
    capsys.readouterr()
    assert av_main(["--quarantine-dir", str(quarantine), "quarantine", "list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_cli_report_exports_and_watch_subcommand(tmp_path: Path) -> None:
    sandbox = tmp_path / "report_box"
    quarantine = tmp_path / "report_q"
    assert (
        sim_main(
            [
                "--target",
                str(sandbox),
                "--init-sandbox",
                "--seed-samples",
                "--cipher",
                "vigenere",
                "--key",
                "ODYSSEY",
                "--lock-seconds",
                "0",
                "--no-gui",
                "--yes-sandbox-consent",
                "--allow-non-vm",
            ]
        )
        == 0
    )

    html_path = tmp_path / "forensic.html"
    md_path = tmp_path / "forensic.md"
    csv_path = tmp_path / "forensic.csv"
    json_path = tmp_path / "forensic.json"
    assert (
        av_main(
            [
                "--quarantine-dir",
                str(quarantine),
                "scan",
                "--target",
                str(sandbox),
                "--report-html",
                str(html_path),
                "--report-md",
                str(md_path),
                "--report-csv",
                str(csv_path),
                "--report-json",
                str(json_path),
            ]
        )
        == 0
    )
    assert html_path.is_file() and "<svg" in html_path.read_text(encoding="utf-8")
    assert md_path.is_file() and "## Summary Metrics" in md_path.read_text(encoding="utf-8")
    assert csv_path.is_file() and "severity,finding_type" in csv_path.read_text(encoding="utf-8")
    assert json_path.is_file()

    # Nonexistent target must fail fast with exit code 2 (not silently report clean)
    assert av_main(["scan", "--target", str(tmp_path / "does_not_exist")]) == 2
    assert av_main(["watch", "--target", str(tmp_path / "does_not_exist")]) == 2

    # --version flag exposed on all three CLIs
    with pytest.raises(SystemExit) as exc_info:
        lab_parser().parse_args(["--version"])
    assert exc_info.value.code == 0

    assert (
        av_main(
            [
                "--quarantine-dir",
                str(quarantine),
                "watch",
                "--target",
                str(sandbox),
                "--interval",
                "0.25",
                "--duration",
                "0.3",
                "--json",
            ]
        )
        == 0
    )


def test_cli_safety_exit_codes_init_order_and_quarantine_subcommand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from odyssey.cli.av_cli import build_parser as av_parser
    from odyssey.cli.sim_cli import build_parser as sim_parser
    from odyssey.models import EnvironmentStatus

    # --version exposed on sim_cli and av_cli
    for parser_fn in (sim_parser, av_parser):
        with pytest.raises(SystemExit) as exc_info:
            parser_fn().parse_args(["--version"])
        assert exc_info.value.code == 0

    # --init-sandbox must NOT create folder or marker when non-VM gate blocks execution
    monkeypatch.setattr(
        "odyssey.cli.sim_cli.detect_virtual_environment",
        lambda: EnvironmentStatus(os_name="Linux", platform_summary="test", is_virtualized=False),
    )
    blocked_dir = tmp_path / "should_not_exist"
    rc = sim_main(
        [
            "--target",
            str(blocked_dir),
            "--init-sandbox",
            "--no-gui",
            "--yes-sandbox-consent",
        ]
    )
    assert rc == 2
    assert not blocked_dir.exists()

    # quarantine subcommands accept --quarantine-dir after subcommand and handle errors
    qdir = tmp_path / "cli_q"
    assert av_main(["quarantine", "list", "--quarantine-dir", str(qdir), "--json"]) == 0
    assert av_main(["quarantine", "purge", "--quarantine-dir", str(qdir)]) == 2
    assert av_main(["quarantine", "purge", "missing_id", "--quarantine-dir", str(qdir)]) == 1
    assert av_main(["recover", "--target", str(Path.home()), "--yes"]) == 1
