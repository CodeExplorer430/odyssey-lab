"""Headless tests for GuiController, 6 WCAG themes, PopupRegistry, and summaries."""

from __future__ import annotations

import time
from pathlib import Path

from odyssey.gui import (
    THEMES,
    GuiController,
    GuiEvent,
    MotionManager,
    PopupRegistry,
    cipher_label,
    contrast_ratio,
    ease_out_cubic,
    finding_label,
    format_readable_summary,
)
from odyssey.models import SimulationConfig, SimulationMode


def test_all_six_themes_meet_wcag_aa_contrast_ratios() -> None:
    assert len(THEMES) == 6
    for key, pal in THEMES.items():
        assert contrast_ratio(pal.text, pal.bg) >= 4.5, f"{key}: text/bg"
        assert contrast_ratio(pal.text, pal.surface) >= 4.5, f"{key}: text/surface"
        assert contrast_ratio(pal.text, pal.card) >= 4.5, f"{key}: text/card"
        assert contrast_ratio(pal.text, pal.input_bg) >= 4.5, f"{key}: text/input_bg"
        assert contrast_ratio(pal.muted, pal.surface) >= 4.5, f"{key}: muted/surface"
        assert contrast_ratio(pal.muted, pal.card) >= 4.5, f"{key}: muted/card"
        assert contrast_ratio(pal.accent_fg, pal.accent) >= 4.5, f"{key}: accent_fg/accent"
        assert contrast_ratio(pal.accent, pal.surface) >= 4.5, f"{key}: accent/surface"
        assert contrast_ratio(pal.selection_fg, pal.selection_bg) >= 4.5, (
            f"{key}: selection_fg/selection_bg"
        )
        assert contrast_ratio(pal.text, pal.selection_bg) >= 4.5, f"{key}: text/selection_bg"
        assert contrast_ratio(pal.accent, pal.selection_bg) >= 4.5, f"{key}: accent/selection_bg"
        assert contrast_ratio(pal.secondary, pal.selection_bg) >= 4.5, (
            f"{key}: secondary/selection_bg"
        )
        assert contrast_ratio(pal.high, pal.card) >= 4.5, f"{key}: high/card"
        assert contrast_ratio(pal.medium, pal.card) >= 4.5, f"{key}: medium/card"
        assert contrast_ratio(pal.ok, pal.card) >= 4.5, f"{key}: ok/card"
        assert contrast_ratio(pal.high, pal.bg) >= 4.5, f"{key}: high/bg"
        assert contrast_ratio(pal.medium, pal.bg) >= 4.5, f"{key}: medium/bg"
        assert contrast_ratio(pal.ok, pal.bg) >= 4.5, f"{key}: ok/bg"


def test_motion_manager_reduce_motion_and_easing() -> None:
    assert ease_out_cubic(0.0) == 0.0
    assert ease_out_cubic(1.0) == 1.0
    assert 0.8 < ease_out_cubic(0.5) < 0.9

    frames: list[list[float]] = []
    motion = MotionManager(root=None, reduce_motion=True)
    motion.animate_series([0.0, 0.0], [0.5, 1.0], frames.append)
    assert frames == [[0.5, 1.0]]


def test_popup_registry_and_readable_summary_formatter() -> None:
    dismissed: list[str] = []
    registry = PopupRegistry(root=None)
    registry.register(lambda: dismissed.append("menu_1"))
    registry.register(lambda: dismissed.append("tooltip_1"))
    registry.dismiss_all()
    assert dismissed == ["menu_1", "tooltip_1"]

    assert "Vigenere" in cipher_label("vigenere")
    assert finding_label("encrypted_file") == "Encrypted File"
    summary = format_readable_summary(
        {
            "run_id": "run_001",
            "mode": "non-destructive",
            "cipher_name": "vigenere",
            "target_dir": "/tmp/box",
            "duration_seconds": 0.12,
            "files_discovered": 4,
            "files_encrypted": 4,
            "files_infected": 4,
            "files_locked_and_restored": 4,
            "snapshot_id": None,
        },
        title="Simulation Run Summary",
    )
    assert "Simulation Run Summary" in summary
    assert "Non-Destructive Copy" in summary
    assert "{" not in summary


def test_gui_controller_async_sim_scan_watch_and_recovery(
    sandbox_dir: Path, tmp_path: Path
) -> None:
    controller = GuiController(quarantine_dir=tmp_path / "gui_q")

    sim_cfg = SimulationConfig(
        target_dir=sandbox_dir,
        cipher_name="vigenere",
        cipher_key="ODYSSEY",
        mode=SimulationMode.NON_DESTRUCTIVE,
        lock_duration_seconds=0.0,
        require_consent=False,
        allow_non_vm=True,
    )
    assert controller.start_simulation(sim_cfg, init_sandbox=False) is True
    events = _wait_until(controller, "idle")
    sim_events = [e for e in events if e.kind == "sim_complete"]
    progress_events = [e for e in events if e.kind == "progress"]
    assert len(sim_events) == 1
    assert sim_events[0].payload.files_encrypted == 2
    assert any(p.payload[0] == 100 for p in progress_events)

    assert controller.start_scan([sandbox_dir]) is True
    events = _wait_until(controller, "idle")
    scan_events = [e for e in events if e.kind == "scan_complete"]
    assert len(scan_events) == 1
    assert scan_events[0].payload.threats_detected > 0

    assert controller.start_watch(sandbox_dir, poll_interval=0.25) is True
    assert controller.is_watching is True
    time.sleep(0.05)
    controller.stop_watch()
    watch_events = _wait_until(controller, "watch_stopped")
    assert any(e.kind == "watch_stopped" for e in watch_events)
    assert controller.is_watching is False

    assert controller.start_recovery(sandbox_dir, quarantine_threats=True) is True
    events = _wait_until(controller, "idle")
    rec_events = [e for e in events if e.kind == "recovery_complete"]
    assert len(rec_events) == 1
    assert rec_events[0].payload.errors == []
    assert len(controller.quarantine.list_records()) > 0
    controller.shutdown()


def test_gui_controller_error_reset_and_quarantine_update(tmp_path: Path) -> None:
    controller = GuiController(quarantine_dir=tmp_path / "q1")
    new_q = tmp_path / "q2"
    controller.set_quarantine_dir(new_q)
    assert controller.quarantine.quarantine_dir == new_q.resolve()

    bad_cfg = SimulationConfig(
        target_dir=tmp_path / "unmarked_dir",
        cipher_name="rot13",
        mode=SimulationMode.NON_DESTRUCTIVE,
        lock_duration_seconds=0.0,
    )
    assert controller.start_simulation(bad_cfg, init_sandbox=False) is True
    events = _wait_until(controller, "idle")
    assert any(e.kind == "error" for e in events)
    assert any(e.kind == "progress" and e.payload[0] == 0 for e in events)
    controller.shutdown()


def test_tk_sandbox_status_classifier_cancel_and_verify_hygiene(tmp_path: Path) -> None:
    import importlib.util

    from odyssey.gui.chrome import classify_sandbox_status
    from odyssey.safety.sandbox import SandboxGuard

    # 1. Sandbox Guard status classifier transitions
    missing = tmp_path / "nope"
    assert classify_sandbox_status(str(missing)) == ("Missing", "high")
    missing.mkdir()
    assert classify_sandbox_status(str(missing)) == ("Unmarked", "medium")
    SandboxGuard.initialize(missing)
    assert classify_sandbox_status(str(missing)) == ("Protected", "ok")

    # 2. GuiController.cancel_active returns False when idle
    ctrl = GuiController(quarantine_dir=tmp_path / "q_cancel")
    assert ctrl.cancel_active() is False
    ctrl.shutdown()

    # 3. scripts/verify.py line-ending and HTML img link validators detect violations cleanly
    verify_path = Path(__file__).resolve().parent.parent / "scripts" / "verify.py"
    spec = importlib.util.spec_from_file_location("odyssey_verify_mod", verify_path)
    assert spec is not None and spec.loader is not None
    verify_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify_mod)

    fake_repo = tmp_path / "fake_repo"
    (fake_repo / "src").mkdir(parents=True)
    (fake_repo / "tests").mkdir()
    (fake_repo / "scripts").mkdir()
    (fake_repo / "docs").mkdir()
    (fake_repo / "packaging" / "launchers").mkdir(parents=True)
    (fake_repo / "README.md").write_bytes(b'<img src="docs/missing.png" />\n')
    (fake_repo / "src" / "bad_eol.py").write_bytes(b"x = 1\r\n")
    (fake_repo / "packaging" / "launchers" / "bad.bat").write_bytes(b"@echo off\n")

    link_errs = verify_mod.check_markdown_links(fake_repo)
    assert any("docs/missing.png" in err for err in link_errs)
    eol_errs = verify_mod.check_line_endings(fake_repo)
    assert any("bad_eol.py" in err for err in eol_errs)
    assert any("bad.bat" in err for err in eol_errs)


def _wait_until(
    controller: GuiController, target_kind: str, timeout: float = 5.0
) -> list[GuiEvent]:
    collected: list[GuiEvent] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        batch = controller.drain_events()
        collected.extend(batch)
        if any(e.kind == target_kind for e in batch):
            break
        time.sleep(0.02)
    return collected
