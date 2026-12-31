"""Automated headless Qt 6 (PySide6) UI tests for Odyssey Security Lab."""

from __future__ import annotations

import os
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

PySide6 = pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QPushButton  # noqa: E402

from odyssey.antivirus.quarantine import QuarantineManager  # noqa: E402
from odyssey.antivirus.scanner import AntivirusScanner  # noqa: E402
from odyssey.cli.lab_cli import build_parser  # noqa: E402
from odyssey.config import load_preferences  # noqa: E402
from odyssey.crypto.detector import compute_letter_frequencies  # noqa: E402
from odyssey.gui.palettes import THEME_ORDER, THEMES  # noqa: E402
from odyssey.models import SimulationConfig, SimulationMode  # noqa: E402
from odyssey.qt_gui.charts import FrequencyChartWidget  # noqa: E402
from odyssey.qt_gui.chrome import COLLAPSED_SIDEBAR_WIDTH, VIEW_ORDER  # noqa: E402
from odyssey.qt_gui.controls import (  # noqa: E402
    ModernCheckBox,
    SegmentedBar,
    StyledComboBox,
    ToggleSwitch,
)
from odyssey.qt_gui.feedback import AnimatedMetricCard  # noqa: E402
from odyssey.qt_gui.icons import make_icon  # noqa: E402
from odyssey.qt_gui.stylesheet import build_qss  # noqa: E402
from odyssey.qt_gui.summary_panel import VisualSummaryPanel  # noqa: E402
from odyssey.qt_gui.view_quarantine import (  # noqa: E402
    QuarantineCardList,
    format_quarantine_timestamp,
)
from odyssey.qt_gui.window import OdysseyQtWindow  # noqa: E402
from odyssey.safety.sandbox import SandboxGuard  # noqa: E402
from odyssey.simulator.engine import OdysseySimulator  # noqa: E402


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if isinstance(app, QApplication):
        return app
    return QApplication([])


def test_qss_and_icons_for_all_themes(qapp: QApplication) -> None:
    for key in THEME_ORDER:
        pal = THEMES[key]
        qss = build_qss(pal, font_scale=1.1)
        assert pal.bg in qss
        assert pal.accent in qss

    for name in (
        "shield",
        "vault",
        "flask",
        "key",
        "cpu",
        "sliders",
        "info",
        "search",
        "copy",
        "folder",
        "play",
        "restore",
        "trash",
        "eye",
        "download",
        "palette",
        "check",
        "alert",
        "close",
        "sidebar-collapse",
        "sidebar-expand",
    ):
        icon = make_icon(name, "#D4AF37", 18)
        assert not icon.pixmap(18, 18).isNull()


def test_window_views_themes_and_toasts(qapp: QApplication, tmp_path: Path) -> None:
    sandbox = tmp_path / "sandbox"
    SandboxGuard.initialize(sandbox)
    cfg = tmp_path / "prefs.json"

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "vault",
        initial_theme="dark",
        reduce_motion=True,
        config_path=cfg,
    )
    try:
        win.show()
        qapp.processEvents()
        for view_key in VIEW_ORDER:
            win.select_view(view_key)
            qapp.processEvents()
            assert win.active_view == view_key

        for theme_key in THEME_ORDER:
            win.apply_theme(theme_key)
            qapp.processEvents()
            assert win.theme_key == theme_key

        win.toasts.show_toast("Test", "Toast message", level="success", duration_ms=0)
        win.toasts.show_toast(
            "Threat Detected",
            "hello_demo_ODYSSEY_INFECTED.py: File contains 2 Odyssey infection markers.",
            level="warning",
            duration_ms=0,
        )
        qapp.processEvents()
        assert win.toasts.isVisible()
        assert len(win.toasts._cards) == 2
        assert win.toasts.height() >= sum(c.minimumHeight() for c in win.toasts._cards)
    finally:
        win.close()


def test_collapsible_sidebar_and_inspector_no_duplicate_refresh(
    qapp: QApplication, tmp_path: Path
) -> None:
    sandbox = tmp_path / "sb"
    SandboxGuard.initialize(sandbox)
    cfg = tmp_path / "settings.json"

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "vault",
        reduce_motion=True,
        font_scale=1.2,
        config_path=cfg,
    )
    try:
        win.show()
        qapp.processEvents()
        assert not win.sidebar.is_collapsed
        assert win.sidebar.width() >= 300  # Scales with 1.2x font_scale so labels never clip

        win.sidebar.toggle_collapsed()
        qapp.processEvents()
        assert win.sidebar.is_collapsed
        assert win.sidebar.width() == COLLAPSED_SIDEBAR_WIDTH
        assert load_preferences(cfg).sidebar_collapsed is True

        # Repeated Inspector refreshes must leave zero duplicate Refresh buttons or orphaned layouts
        win.select_view("inspector")
        for _ in range(3):
            win.inspector_view.refresh()
        qapp.processEvents()
        refresh_buttons = [
            btn
            for btn in win.inspector_view.findChildren(QPushButton)
            if btn.text() == "Refresh" and not btn.isHidden()
        ]
        assert len(refresh_buttons) == 1
    finally:
        win.close()


def test_finding_cards_filter_and_visual_summary(qapp: QApplication, tmp_path: Path) -> None:
    sandbox = tmp_path / "sim_box"
    guard = SandboxGuard.initialize(sandbox)
    sim_cfg = SimulationConfig(
        target_dir=sandbox,
        cipher_name="vigenere",
        cipher_key="ODYSSEY",
        mode=SimulationMode.NON_DESTRUCTIVE,
        seed_samples=True,
    )
    sim_report = OdysseySimulator(sim_cfg).run(guard)
    scan_report = AntivirusScanner().scan([sandbox])

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "vault",
        reduce_motion=True,
        config_path=tmp_path / "prefs.json",
    )
    try:
        win.resize(1366, 840)
        win.show()
        qapp.processEvents()
        fl = win.scanner_view.finding_list
        empty_card = fl.findChild(QFrame, "EmptyCard")
        assert empty_card is not None
        muted_lbl = empty_card.findChild(QLabel, "Muted")
        assert muted_lbl is not None
        needed_h = muted_lbl.heightForWidth(max(muted_lbl.width(), 1))
        assert muted_lbl.height() >= needed_h

        win.scanner_view.display_report(scan_report)
        qapp.processEvents()
        total = fl.visible_count()
        assert total == scan_report.threats_detected
        assert total > 0

        fl.set_filter("ENCRYPTED")
        qapp.processEvents()
        assert fl.visible_count() == scan_report.encrypted_files_found

        fl.set_filter("ARTIFACT")
        qapp.processEvents()
        assert fl.visible_count() == scan_report.artifacts_found

        fl.set_filter("ALL")
        qapp.processEvents()
        assert fl.visible_count() == total

        # Selecting a finding populates VisualSummaryPanel across all 3 view modes
        sp = win.scanner_view.summary_panel
        fl.finding_selected.emit(scan_report.findings[0])
        for mode in ("summary", "tree", "json"):
            sp.set_mode(mode)
            qapp.processEvents()
            assert sp.mode == mode

        # Simulator view also renders structured Visual Summary
        win.simulator_view.display_report(sim_report)
        qapp.processEvents()
    finally:
        win.close()


def test_quarantine_cards_and_frequency_chart(qapp: QApplication, tmp_path: Path) -> None:
    sample = tmp_path / "suspect.txt"
    sample.write_text("ODYSSEY_TEST_CONTENT", encoding="utf-8")
    qm = QuarantineManager(tmp_path / "vault")
    qm.quarantine_file(sample, reason="Unit test quarantine")

    qlist = QuarantineCardList(palette=THEMES["dark"])
    qlist.set_records(qm.list_records())
    qapp.processEvents()
    qlist.close()

    chart = FrequencyChartWidget(palette=THEMES["dark"])
    chart.reduce_motion = True
    chart.resize(640, 200)
    freqs = compute_letter_frequencies("Sing to me of the man, Muse, the man of twists and turns.")
    chart.set_frequencies(freqs)
    qapp.processEvents()
    pix = chart.grab()
    assert not pix.isNull()
    chart.close()

    panel = VisualSummaryPanel(palette=THEMES["light"])
    panel.set_data({"status": "ok", "count": 3}, title="Smoke")
    assert panel.mode == "summary"
    panel.close()


def test_settings_persistence_and_cli_backend_flag(qapp: QApplication, tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    sandbox = tmp_path / "remembered_sandbox"
    sandbox.mkdir()

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "vault",
        initial_theme="spartan",
        reduce_motion=True,
        config_path=cfg,
    )
    try:
        win.settings_view._pick_theme("cypress")
        win.settings_view._handle_save()
        qapp.processEvents()
    finally:
        win.close()

    reloaded = load_preferences(cfg)
    assert reloaded.theme == "cypress"
    assert reloaded.preferred_sandbox_dir == str(sandbox.resolve())

    args = build_parser().parse_args(["--backend", "qt", "--theme", "cypress"])
    assert args.backend == "qt"
    assert args.theme == "cypress"


def test_modern_controls_command_palette_and_sandbox_status(
    qapp: QApplication, tmp_path: Path
) -> None:
    # 1. Custom painted controls render cleanly
    pal = THEMES["light"]
    cb = StyledComboBox(pal)
    cb.addItems(["Alpha", "Beta"])
    assert not cb.grab().isNull()

    chk = ModernCheckBox("Consent", palette=pal)
    chk.setChecked(True)
    assert not chk.grab().isNull()

    sw = ToggleSwitch("Reduce Motion", palette=pal, reduce_motion=True)
    sw.setChecked(True)
    assert sw.isChecked()
    assert not sw.grab().isNull()

    seg = SegmentedBar((("a", "One"), ("b", "Two")), initial="a")
    seg.set_active("b", emit=True)
    assert seg.active_key == "b"

    # 2. Human-friendly quarantine timestamp formatting
    assert "Dec 29, 2026" in format_quarantine_timestamp("2026-12-29T19:34:32+00:00")
    assert format_quarantine_timestamp("custom-ts") == "custom-ts"

    # 3. Sandbox Guard pill transitions + Command Palette fuzzy search & badges
    missing_dir = tmp_path / "does_not_exist"
    win = OdysseyQtWindow(
        initial_target=missing_dir,
        quarantine_dir=tmp_path / "vault",
        reduce_motion=True,
        config_path=tmp_path / "prefs.json",
    )
    try:
        win.show()
        qapp.processEvents()
        assert win.top_bar.sandbox_status_text == "Missing"

        missing_dir.mkdir()
        win.top_bar.refresh_sandbox_status()
        assert win.top_bar.sandbox_status_text == "Unmarked"

        SandboxGuard.initialize(missing_dir)
        win.top_bar.refresh_sandbox_status()
        assert win.top_bar.sandbox_status_text == "Protected"

        win.sidebar.set_badge("scanner", 5, live=False)
        win.sidebar.set_badge("quarantine", 2)

        dlg = win.open_command_palette()
        qapp.processEvents()
        assert dlg.visible_count() >= 15
        dlg.search_input.setText("Cipher Lab")
        qapp.processEvents()
        assert dlg.visible_count() >= 1
        dlg._run_selected()
        qapp.processEvents()
        assert win.active_view == "cipher_lab"

        # 4. Cipher Lab live auto-detect updates cleanly for Substitution & handoff
        sub_idx = win.cipher_view._cipher_cb.findData("substitution")
        assert sub_idx >= 0
        win.cipher_view._cipher_cb.setCurrentIndex(sub_idx)
        win.cipher_view._encrypt()
        qapp.processEvents()
        assert "Substitution" in win.cipher_view.detect_text

        rot13_sample = (
            "Guvf rqhpngvbany plorefrphevgl ercbeg rkcynvaf ubj pynffvpny pvcuref "
            "genafsbez cynvagrkg zrffntrf naq ubj na nagvivehf fpnaare qrgrpgf gurz."
        )
        win.cipher_view.load_ciphertext(rot13_sample, "demo_ODYSSEY_ENCRYPTED.txt")
        qapp.processEvents()
        assert "ROT13" in win.cipher_view.detect_text
    finally:
        win.close()


def test_qt_worker_threaded_scan_error_reset_and_shutdown(
    qapp: QApplication, tmp_path: Path
) -> None:
    import time

    from odyssey.qt_gui.worker import QtLabWorker

    sandbox = tmp_path / "worker_box"
    SandboxGuard.initialize(sandbox)
    worker = QtLabWorker(tmp_path / "worker_vault")

    done_reports: list[object] = []
    progress_events: list[int] = []
    errors: list[str] = []
    worker.scan_completed.connect(done_reports.append)
    worker.progress_changed.connect(lambda pct, _m: progress_events.append(pct))
    worker.error_occurred.connect(errors.append)

    assert worker.start_scan([sandbox]) is True
    deadline = time.monotonic() + 5.0
    while not done_reports and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    assert len(done_reports) == 1
    assert 100 in progress_events

    # Error path must emit progress=0 reset so progress bar never sticks
    bad_cfg = SimulationConfig(
        target_dir=tmp_path / "unmarked_fail",
        cipher_name="rot13",
        mode=SimulationMode.NON_DESTRUCTIVE,
        lock_duration_seconds=0.0,
    )
    progress_events.clear()
    assert worker.start_simulation(bad_cfg, init_sandbox=False) is True
    deadline = time.monotonic() + 5.0
    while not errors and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    assert len(errors) == 1
    assert 0 in progress_events

    # Shutdown cleanly stops watch and suppresses late emits
    assert worker.start_watch(sandbox, poll_interval=0.25) is True
    assert worker.is_watching is True
    worker.shutdown()
    assert worker.is_watching is False


def test_qt_animations_survive_repeated_triggers_without_reduce_motion(
    qapp: QApplication, tmp_path: Path
) -> None:
    """Regression: DeleteWhenStopped animations must not crash on 2nd trigger."""
    sandbox = tmp_path / "anim_box"
    SandboxGuard.initialize(sandbox)

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "anim_vault",
        reduce_motion=False,
        config_path=tmp_path / "anim_prefs.json",
    )
    try:
        win.show()
        qapp.processEvents()

        # 1. Sidebar collapse/expand animation twice
        win.sidebar.toggle_collapsed()
        deadline = time.monotonic() + 0.35
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.02)
        win.sidebar.toggle_collapsed()
        qapp.processEvents()
        assert not win.sidebar.is_collapsed

        # 2. ToggleSwitch programmatic setChecked + two user toggles
        sw = ToggleSwitch("Motion", palette=THEMES["dark"], reduce_motion=False)
        sw.setChecked(True)
        assert sw._anim is None
        sw.toggle()
        deadline = time.monotonic() + 0.3
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.02)
        sw.toggle()
        qapp.processEvents()
        sw.close()

        # 3. AnimatedMetricCard repeated set_value after completion
        card = AnimatedMetricCard("Findings", palette=THEMES["dark"], role="high")
        card.set_value(12, reduce_motion=False)
        deadline = time.monotonic() + 0.35
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.02)
        card.set_value(24, reduce_motion=False)
        qapp.processEvents()
        card.close()

        # 4. FrequencyChartWidget repeated set_frequencies after completion
        chart = FrequencyChartWidget(palette=THEMES["dark"])
        chart.reduce_motion = False
        chart.set_frequencies(compute_letter_frequencies("Odyssey Security Lab"))
        deadline = time.monotonic() + 0.35
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.02)
        chart.set_frequencies(compute_letter_frequencies("National Teachers College"))
        qapp.processEvents()
        chart.close()
    finally:
        win.close()


def test_command_palette_single_execution_and_scanner_stale_reset(
    qapp: QApplication, tmp_path: Path
) -> None:
    """Verify Command Palette fires once, Scanner clears stale selection, Cipher ignores shift."""
    from odyssey.models import ScanReport
    from odyssey.qt_gui.command_palette import CommandEntry, CommandPaletteDialog

    sandbox = tmp_path / "ux_box"
    SandboxGuard.initialize(sandbox)

    # 1. CommandPaletteDialog fires selected action strictly once on Enter / double call
    calls: list[str] = []
    dlg = CommandPaletteDialog(
        [CommandEntry("Action", "Run Once", "", "play", lambda: calls.append("fired"))],
        palette=THEMES["dark"],
    )
    dlg.open_centered()
    qapp.processEvents()
    ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
    dlg.keyPressEvent(ev)
    dlg._run_selected()
    qapp.processEvents()
    assert calls == ["fired"]

    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "ux_vault",
        reduce_motion=True,
        config_path=tmp_path / "ux_prefs.json",
    )
    try:
        win.show()
        qapp.processEvents()

        # 2. Repeated open_command_palette replaces prior dialog instead of duplicating
        p1 = win.open_command_palette()
        p2 = win.open_command_palette()
        qapp.processEvents()
        assert p1 is not p2
        p2.close()

        # 3. ScannerView.display_report resets stale _selected_finding and hides Analyze button
        dummy_finding = AntivirusScanner().scan([sandbox])
        win.scanner_view._analyze_btn.show()
        win.scanner_view.display_report(
            ScanReport(scanned_roots=[str(sandbox)], started_at=dummy_finding.started_at)
        )
        assert win.scanner_view._selected_finding is None
        assert win.scanner_view._analyze_btn.isHidden()

        # 4. CipherLabView ignores invalid text in disabled Shift field when using Vigenere
        vig_idx = win.cipher_view._cipher_cb.findData("vigenere")
        assert vig_idx >= 0
        win.cipher_view._cipher_cb.setCurrentIndex(vig_idx)
        win.cipher_view._shift_edit.setText("not-a-number")
        win.cipher_view._encrypt()
        assert win.cipher_view._cipher_out.toPlainText().strip() != ""
    finally:
        win.close()


def test_qt_v413_watch_restart_tree_parent_filter_unicode_shift_and_utc_ts(
    qapp: QApplication, tmp_path: Path
) -> None:
    """Verify v4.1.3 watch stop/restart, tree parent match, Unicode shift, UTC ts & icon cache."""
    from odyssey.qt_gui.icons import _ICON_CACHE, clear_icon_cache
    from odyssey.qt_gui.worker import QtLabWorker

    # 1. Timezone-aware non-UTC timestamp converts accurately to UTC
    assert "12:00 UTC" in format_quarantine_timestamp("2026-12-31T20:00:00+08:00")

    # 2. Icon cache clears cleanly
    make_icon("shield", "#E5C158", 16)
    assert len(_ICON_CACHE) > 0
    clear_icon_cache()
    assert len(_ICON_CACHE) == 0

    # 3. VisualSummaryPanel tree filter preserves children when a parent key matches
    panel = VisualSummaryPanel(palette=THEMES["dark"], initial_mode="tree")
    panel.set_data({"decrypted_payload": {"algorithm": "vigenere", "key": "ODYSSEY"}})
    panel._tree_filter.setText("payload")
    qapp.processEvents()
    top_item = panel._tree.topLevelItem(0)
    assert top_item is not None
    assert top_item.childCount() == 2
    panel.close()

    # 4. QtLabWorker stop_watch clears is_watching immediately so instant restart works
    sandbox = tmp_path / "watch_restart"
    SandboxGuard.initialize(sandbox)
    worker = QtLabWorker(tmp_path / "watch_vault")
    assert worker.start_watch(sandbox, poll_interval=0.25) is True
    assert worker.is_watching is True
    worker.stop_watch()
    assert worker.is_watching is False
    assert worker.start_watch(sandbox, poll_interval=0.25) is True
    worker.shutdown()
    assert worker.is_watching is False

    # 5. SimulatorView rejects Unicode superscript digits ('²') cleanly without ValueError
    win = OdysseyQtWindow(
        initial_target=sandbox,
        quarantine_dir=tmp_path / "sim_vault",
        reduce_motion=True,
        config_path=tmp_path / "sim_prefs.json",
    )
    try:
        caesar_idx = win.simulator_view._cipher_cb.findData("caesar")
        assert caesar_idx >= 0
        win.simulator_view._cipher_cb.setCurrentIndex(caesar_idx)
        win.simulator_view._shift_edit.setText("²")
        assert win.simulator_view._validate_inline() is False
    finally:
        win.close()


def test_qt_v420_pagination_cancel_and_non_vm_confirmation(
    qapp: QApplication, tmp_path: Path
) -> None:
    """Verify v4.2.0 card pagination, StatusBar Cancel button, and Simulator non-VM guard."""
    from odyssey.models import EnvironmentStatus, QuarantineRecord, ThreatFinding, ThreatSeverity
    from odyssey.qt_gui.cards import FindingCardList
    from odyssey.qt_gui.chrome import StatusBarWidget
    from odyssey.qt_gui.view_simulator import SimulatorView

    # 1. FindingCardList paginates 130 findings to 100 initially, then expands via show_more
    flist = FindingCardList(palette=THEMES["dark"])
    findings = [
        ThreatFinding(
            finding_type="encrypted_file",
            file_path=f"/tmp/item_{i}.txt",
            severity=ThreatSeverity.HIGH,
            description=f"Item {i}",
        )
        for i in range(130)
    ]
    flist.set_findings(findings)
    assert flist.visible_count() == 100
    flist.show_more(show_all=False)
    assert flist.visible_count() == 130
    flist.close()

    # 2. QuarantineCardList paginates 125 records cleanly
    qlist = QuarantineCardList(palette=THEMES["dark"])
    recs = [
        QuarantineRecord(
            quarantine_id=f"q_{i}",
            original_path=f"/tmp/q_{i}.txt",
            quarantined_path=f"/tmp/vault/q_{i}.quar",
            quarantined_at="2026-12-31T00:00:00+00:00",
            reason="Test",
            sha256="a" * 64,
            file_size=12,
        )
        for i in range(125)
    ]
    qlist.set_records(recs)
    assert qlist.visible_count() == 100
    qlist.show_more(show_all=True)
    assert qlist.visible_count() == 125
    qlist.close()

    # 3. StatusBarWidget Cancel button toggles visibility and emits cancel_requested
    sb = StatusBarWidget(THEMES["dark"])
    cancelled: list[bool] = []
    sb.cancel_requested.connect(lambda: cancelled.append(True))
    assert sb._cancel_btn.isHidden() is True
    sb.set_cancellable(True)
    assert sb._cancel_btn.isHidden() is False
    sb._cancel_btn.click()
    assert cancelled == [True]
    sb.set_cancellable(False)
    assert sb._cancel_btn.isHidden() is True
    sb.close()

    # 4. SimulatorView invokes confirm_non_vm hook when not in a virtualized environment
    sandbox = tmp_path / "non_vm_box"
    sandbox.mkdir()
    runs: list[SimulationConfig] = []
    decisions = iter([False, True])
    sim_view = SimulatorView(
        palette=THEMES["dark"],
        default_cipher="rot13",
        default_mode="non-destructive",
        default_recursive=False,
        default_view_mode="summary",
        get_target=lambda: sandbox,
        on_run=lambda cfg, _init: runs.append(cfg),
        on_notify=lambda _t, _m, _l: None,
        confirm_non_vm=lambda _env: next(decisions),
    )
    sim_view._cached_env = EnvironmentStatus(
        os_name="Linux", platform_summary="Host", is_virtualized=False
    )
    sim_view._consent_cb.setChecked(True)
    sim_view._trigger_run()
    assert len(runs) == 0  # Declined first
    sim_view._trigger_run()
    assert len(runs) == 1  # Confirmed second
    sim_view.close()
