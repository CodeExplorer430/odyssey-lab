"""View 6: Settings & Configuration with 6 interactive rounded theme swatch cards."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFocusEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from odyssey.config import UserPreferences, default_config_path
from odyssey.crypto.registry import SUPPORTED_CIPHERS
from odyssey.gui.friendly_labels import cipher_label
from odyssey.gui.palettes import THEME_ORDER, THEMES, ThemePalette
from odyssey.qt_gui.controls import (
    SegmentedBar,
    StyledComboBox,
    ToggleSwitch,
    wrap_constrained_scroll,
)
from odyssey.qt_gui.icons import make_icon


class _ThemeSwatchCard(QFrame):
    """Clickable visual theme swatch card."""

    def __init__(
        self,
        pal: ThemePalette,
        *,
        on_pick: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pal = pal
        self._on_pick = on_pick
        self._selected = False
        self._active_accent = pal.accent
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(f"Theme {pal.display_name}")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        box = QVBoxLayout(self)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(6)

        dots = QHBoxLayout()
        dots.setSpacing(6)
        for col in (pal.bg, pal.accent, pal.secondary):
            dot = QFrame()
            dot.setFixedSize(18, 12)
            dot.setStyleSheet(
                f"background-color: {col}; border: 1px solid {pal.border}; border-radius: 4px;"
            )
            dots.addWidget(dot)
        dots.addStretch(1)
        box.addLayout(dots)

        title = QLabel(pal.display_name)
        title.setStyleSheet(f"color: {pal.text}; font-weight: 700; border: none;")
        sub = QLabel(pal.category)
        sub.setObjectName("Muted")
        sub.setStyleSheet(f"color: {pal.muted}; border: none;")
        box.addWidget(title)
        box.addWidget(sub)

    def set_selected(self, selected: bool, active_accent: str) -> None:
        self._selected = selected
        self._active_accent = active_accent
        self._refresh_style()

    def _refresh_style(self) -> None:
        focused = self.hasFocus()
        border = self._active_accent if (self._selected or focused) else self._pal.border
        width = 2 if (self._selected or focused) else 1
        self.setStyleSheet(
            f"QFrame {{ background-color: {self._pal.surface}; "
            f"border: {width}px solid {border}; border-radius: 10px; }}"
        )

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self._refresh_style()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._refresh_style()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_pick(self._pal.key)
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self._on_pick(self._pal.key)
            return
        super().keyPressEvent(event)


class SettingsView(QWidget):
    """Persistent user preferences view with live theme swatches & font slider."""

    def __init__(
        self,
        *,
        palette: ThemePalette,
        prefs: UserPreferences,
        on_preview_theme: Callable[[str], None],
        on_preview_scale: Callable[[float], None],
        on_save: Callable[[UserPreferences], None],
        on_reset: Callable[[], None],
        config_path: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._selected_theme = prefs.theme if prefs.theme in THEMES else "dark"
        self._view_mode = prefs.report_view_mode
        self._sim_mode = prefs.default_mode
        self._on_preview_theme = on_preview_theme
        self._on_preview_scale = on_preview_scale
        self._on_save = on_save
        self._on_reset = on_reset
        self._pending_scale = prefs.font_scale
        self._scale_timer = QTimer(self)
        self._scale_timer.setSingleShot(True)
        self._scale_timer.setInterval(100)
        self._scale_timer.timeout.connect(self._flush_scale_preview)

        host = QWidget()
        body = QVBoxLayout(host)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(wrap_constrained_scroll(host, max_width=960))

        # Card 1: Paths
        p_card = QFrame()
        p_card.setObjectName("Card")
        pb = QVBoxLayout(p_card)
        pb.setContentsMargins(16, 14, 16, 14)
        pb.setSpacing(8)
        ph = QLabel("Sandbox & Storage Paths")
        ph.setObjectName("SectionHeading")
        pb.addWidget(ph)

        r_sb = QHBoxLayout()
        r_sb.addWidget(QLabel("Preferred Sandbox:"))
        self._sandbox_edit = QLineEdit(prefs.preferred_sandbox_dir)
        r_sb.addWidget(self._sandbox_edit, 1)
        b_sb = QPushButton("Browse...")
        b_sb.clicked.connect(lambda: self._browse(self._sandbox_edit))
        r_sb.addWidget(b_sb)
        pb.addLayout(r_sb)

        r_q = QHBoxLayout()
        r_q.addWidget(QLabel("Quarantine Vault:"))
        self._quarantine_edit = QLineEdit(prefs.quarantine_dir)
        r_q.addWidget(self._quarantine_edit, 1)
        b_q = QPushButton("Browse...")
        b_q.clicked.connect(lambda: self._browse(self._quarantine_edit))
        r_q.addWidget(b_q)
        pb.addLayout(r_q)
        body.addWidget(p_card)

        # Card 2: Appearance & 6 Theme Swatches
        t_card = QFrame()
        t_card.setObjectName("Card")
        tb = QVBoxLayout(t_card)
        tb.setContentsMargins(16, 14, 16, 14)
        tb.setSpacing(10)
        th = QLabel("Appearance & Accessibility")
        th.setObjectName("SectionHeading")
        tb.addWidget(th)

        grid = QGridLayout()
        grid.setSpacing(8)
        self._swatches: dict[str, _ThemeSwatchCard] = {}
        for idx, key in enumerate(THEME_ORDER):
            sw = _ThemeSwatchCard(THEMES[key], on_pick=self._pick_theme)
            r, c = divmod(idx, 3)
            grid.addWidget(sw, r, c)
            self._swatches[key] = sw
        tb.addLayout(grid)

        a11y = QHBoxLayout()
        a11y.setSpacing(12)
        a11y.addWidget(QLabel("Text Scale:"))
        self._scale_slider = QSlider(Qt.Orientation.Horizontal)
        self._scale_slider.setRange(90, 140)
        self._scale_slider.setSingleStep(5)
        self._scale_slider.setValue(int(prefs.font_scale * 100))
        self._scale_slider.setFixedWidth(160)
        self._scale_slider.valueChanged.connect(self._on_slider_scale)
        a11y.addWidget(self._scale_slider)
        self._scale_lbl = QLabel(f"{int(prefs.font_scale * 100)}%")
        self._scale_lbl.setObjectName("Chip")
        a11y.addWidget(self._scale_lbl)

        self._reduce_cb = ToggleSwitch(
            "Reduce Motion", palette=palette, reduce_motion=prefs.reduce_motion
        )
        self._reduce_cb.setChecked(prefs.reduce_motion)
        a11y.addWidget(self._reduce_cb)

        self._toasts_cb = ToggleSwitch(
            "Toast Notifications", palette=palette, reduce_motion=prefs.reduce_motion
        )
        self._toasts_cb.setChecked(prefs.notifications_enabled)
        a11y.addWidget(self._toasts_cb)
        a11y.addStretch(1)
        tb.addLayout(a11y)

        vm_row = QHBoxLayout()
        vm_row.setSpacing(8)
        vm_row.addWidget(QLabel("Default Report View:"))
        self._vm_seg = SegmentedBar(
            (
                ("summary", "Visual Summary"),
                ("tree", "Structured Tree"),
                ("json", "Raw JSON"),
            ),
            initial=self._view_mode,
        )
        self._vm_seg.selection_changed.connect(self._set_view_mode)
        vm_row.addWidget(self._vm_seg)
        vm_row.addStretch(1)
        tb.addLayout(vm_row)
        body.addWidget(t_card)

        # Card 3: Lab Defaults
        l_card = QFrame()
        l_card.setObjectName("Card")
        lb = QVBoxLayout(l_card)
        lb.setContentsMargins(16, 14, 16, 14)
        lb.setSpacing(10)
        lh = QLabel("Simulator & Watch Defaults")
        lh.setObjectName("SectionHeading")
        lb.addWidget(lh)

        lr1 = QHBoxLayout()
        lr1.setSpacing(10)
        lr1.addWidget(QLabel("Default Cipher:"))
        self._cipher_cb = StyledComboBox(palette)
        for cipher_name in SUPPORTED_CIPHERS:
            self._cipher_cb.addItem(cipher_label(cipher_name), userData=cipher_name)
        c_idx = self._cipher_cb.findData(prefs.default_cipher)
        if c_idx >= 0:
            self._cipher_cb.setCurrentIndex(c_idx)
        lr1.addWidget(self._cipher_cb, 1)

        lr1.addWidget(QLabel("Watch Interval (s):"))
        self._watch_edit = QLineEdit(str(prefs.watch_interval))
        self._watch_edit.setFixedWidth(72)
        lr1.addWidget(self._watch_edit)

        self._rec_cb = ToggleSwitch(
            "Recursive Sandbox", palette=palette, reduce_motion=prefs.reduce_motion
        )
        self._rec_cb.setChecked(prefs.recursive_default)
        lr1.addWidget(self._rec_cb)
        lb.addLayout(lr1)

        lr2 = QHBoxLayout()
        lr2.setSpacing(8)
        lr2.addWidget(QLabel("Default Mode:"))
        self._sm_seg = SegmentedBar(
            (
                ("non-destructive", "Non-Destructive Copy"),
                ("reversible-replace", "Reversible Replace (Snapshot)"),
            ),
            initial=self._sim_mode,
        )
        self._sm_seg.selection_changed.connect(self._set_sim_mode)
        lr2.addWidget(self._sm_seg)
        lr2.addStretch(1)
        lb.addLayout(lr2)
        body.addWidget(l_card)

        # Footer Save / Reset
        footer = QHBoxLayout()
        self._save_btn = QPushButton("Save Preferences")
        self._save_btn.setObjectName("Primary")
        self._save_btn.clicked.connect(self._handle_save)
        footer.addWidget(self._save_btn)

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.clicked.connect(self._on_reset)
        footer.addWidget(reset_btn)
        footer.addStretch(1)
        cfg_lbl = QLabel(f"Stored at: {config_path or default_config_path()}")
        cfg_lbl.setObjectName("Muted")
        footer.addWidget(cfg_lbl)
        body.addLayout(footer)
        body.addStretch(1)

        self.apply_palette(palette)

    def _set_view_mode(self, key: str) -> None:
        self._view_mode = key
        self._vm_seg.set_active(key, emit=False)

    def _set_sim_mode(self, key: str) -> None:
        self._sim_mode = key
        self._sm_seg.set_active(key, emit=False)

    def _pick_theme(self, key: str) -> None:
        self._selected_theme = key
        self._on_preview_theme(key)

    def _on_slider_scale(self, val: int) -> None:
        self._scale_lbl.setText(f"{val}%")
        self._pending_scale = round(val / 100.0, 2)
        self._scale_timer.start()

    def _flush_scale_preview(self) -> None:
        self._on_preview_scale(self._pending_scale)

    def sync_sandbox_dir(self, path: str) -> None:
        """Keep Preferred Sandbox field aligned with TopBar picker changes."""
        self._sandbox_edit.setText(path)

    def _browse(self, edit: QLineEdit) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Directory", edit.text() or ".")
        if chosen:
            edit.setText(chosen)

    def sync_font_scale(self, scale: float) -> None:
        """Synchronize the slider and chip when text scale changes via shortcut."""
        pct = int(round(max(0.9, min(1.4, scale)) * 100))
        self._scale_slider.blockSignals(True)
        self._scale_slider.setValue(pct)
        self._scale_slider.blockSignals(False)
        self._scale_lbl.setText(f"{pct}%")

    def set_reduce_motion(self, enabled: bool) -> None:
        """Update internal toggle switches to respect Reduce Motion."""
        for sw in (self._reduce_cb, self._toasts_cb, self._rec_cb):
            sw.reduce_motion = enabled

    def load_from_prefs(self, prefs: UserPreferences) -> None:
        self._selected_theme = prefs.theme if prefs.theme in THEMES else "dark"
        self._sandbox_edit.setText(prefs.preferred_sandbox_dir)
        self._quarantine_edit.setText(prefs.quarantine_dir)
        self._scale_slider.blockSignals(True)
        self._scale_slider.setValue(int(prefs.font_scale * 100))
        self._scale_slider.blockSignals(False)
        self._scale_lbl.setText(f"{int(prefs.font_scale * 100)}%")
        self._reduce_cb.setChecked(prefs.reduce_motion)
        self._toasts_cb.setChecked(prefs.notifications_enabled)
        self._rec_cb.setChecked(prefs.recursive_default)
        self._watch_edit.setText(str(prefs.watch_interval))
        idx = self._cipher_cb.findData(prefs.default_cipher)
        if idx >= 0:
            self._cipher_cb.setCurrentIndex(idx)
        self._set_view_mode(prefs.report_view_mode)
        self._set_sim_mode(prefs.default_mode)
        for sw in (self._reduce_cb, self._toasts_cb, self._rec_cb):
            sw.reduce_motion = prefs.reduce_motion
        self.apply_palette(self._palette)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._selected_theme = palette.key
        self._cipher_cb.apply_palette(palette)
        for toggle in (self._reduce_cb, self._toasts_cb, self._rec_cb):
            toggle.apply_palette(palette)
        self._save_btn.setIcon(make_icon("check", palette.accent_fg, 15))
        for key, sw in self._swatches.items():
            sw.set_selected(key == self._selected_theme, palette.accent)

    def _handle_save(self) -> None:
        try:
            interval = max(0.25, min(10.0, float(self._watch_edit.text().strip() or "0.75")))
        except ValueError:
            interval = 0.75
        self._watch_edit.setText(str(interval))
        updated = UserPreferences(
            preferred_sandbox_dir=self._sandbox_edit.text().strip() or "odyssey_test_environment",
            quarantine_dir=self._quarantine_edit.text().strip() or "odyssey_antivirus_quarantine",
            theme=self._selected_theme,
            font_scale=round(self._scale_slider.value() / 100.0, 2),
            reduce_motion=self._reduce_cb.isChecked(),
            default_cipher=str(self._cipher_cb.currentData() or "rot13"),
            default_mode=self._sim_mode,
            recursive_default=self._rec_cb.isChecked(),
            watch_interval=interval,
            report_view_mode=self._view_mode,
            notifications_enabled=self._toasts_cb.isChecked(),
        )
        self._on_save(updated)
