"""Application chrome widgets (Collapsible Sidebar, TopBar, StatusBar)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPropertyAnimation,
    Qt,
    Signal,
)
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from odyssey.assets import get_icon_png_path
from odyssey.constants import APP_VERSION, SANDBOX_MARKER_FILE
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.controls import StyledComboBox
from odyssey.qt_gui.feedback import QtArcSpinner
from odyssey.qt_gui.icons import make_icon

NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "DEFENSE",
        (
            ("scanner", "Scanner & Monitor", "shield"),
            ("quarantine", "Quarantine Vault", "vault"),
        ),
    ),
    (
        "LAB TOOLS",
        (
            ("simulator", "Simulator Studio", "flask"),
            ("cipher_lab", "Cipher Lab", "key"),
            ("inspector", "Inspector & Snapshots", "cpu"),
        ),
    ),
    (
        "SYSTEM",
        (
            ("settings", "Settings", "sliders"),
            ("about", "About Odyssey", "info"),
        ),
    ),
)
VIEW_ORDER: tuple[str, ...] = (
    "scanner",
    "quarantine",
    "simulator",
    "cipher_lab",
    "inspector",
    "settings",
    "about",
)
VIEW_TITLES: dict[str, str] = {k: lbl for _g, items in NAV_GROUPS for k, lbl, _i in items}
VIEW_ICONS: dict[str, str] = {k: ic for _g, items in NAV_GROUPS for k, _lbl, ic in items}
VIEW_SUBTITLES: dict[str, str] = {
    "scanner": "Scan sandboxes, inspect threat findings, and monitor changes live.",
    "quarantine": "Inspect isolated threats with SHA-256 verified restore or permanent purge.",
    "simulator": "Run confined classical-cipher simulations with non-destructive or snapshot mode.",
    "cipher_lab": "Encrypt, decrypt, and cryptanalyze classical ciphers with live IoC frequencies.",
    "inspector": "Verify VM isolation, supported document formats, and pre-run SHA-256 snapshots.",
    "settings": "Customize visual themes, accessibility scaling, sandbox paths, and lab defaults.",
    "about": "Project origin, NTC academic attribution, safety guarantees, and shortcuts.",
}
SANDBOX_AWARE_VIEWS: frozenset[str] = frozenset({"scanner", "simulator", "inspector"})
COLLAPSED_SIDEBAR_WIDTH = 68


class SidebarWidget(QWidget):
    """Collapsible, scale-responsive left navigation rail with live badges."""

    view_selected = Signal(str)
    cycle_theme_requested = Signal()
    collapse_toggled = Signal(bool)

    def __init__(
        self,
        palette: ThemePalette,
        *,
        collapsed: bool = False,
        font_scale: float = 1.0,
        reduce_motion: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._palette = palette
        self._active_key = "scanner"
        self._collapsed = collapsed
        self._font_scale = font_scale
        self.reduce_motion = reduce_motion
        self._anim_group: QParallelAnimationGroup | None = None
        self._nav_buttons: dict[str, QPushButton] = {}
        self._badges: dict[str, tuple[int, bool]] = {}
        self._group_labels: list[QLabel] = []
        self._group_dividers: list[QFrame] = []

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(12, 14, 12, 14)
        self._root.setSpacing(4)

        self._hdr_grid = QGridLayout()
        self._hdr_grid.setContentsMargins(0, 0, 0, 0)
        self._hdr_grid.setHorizontalSpacing(8)
        self._hdr_grid.setVerticalSpacing(8)

        self._logo_lbl = QLabel()
        self._logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_64 = get_icon_png_path(size=64)
        if icon_64.is_file():
            self._logo_lbl.setPixmap(
                QPixmap(str(icon_64)).scaled(
                    34,
                    34,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self._brand_text = QWidget()
        b_col = QVBoxLayout(self._brand_text)
        b_col.setContentsMargins(0, 0, 0, 0)
        b_col.setSpacing(1)
        b_title = QLabel("Odyssey Lab")
        b_title.setObjectName("BrandTitle")
        b_sub = QLabel(f"v{APP_VERSION}  •  NTC PC7")
        b_sub.setObjectName("Muted")
        b_col.addWidget(b_title)
        b_col.addWidget(b_sub)

        self._toggle_btn = QPushButton()
        self._toggle_btn.setObjectName("SidebarToggle")
        self._toggle_btn.setFixedSize(30, 30)
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.clicked.connect(self.toggle_collapsed)

        self._root.addLayout(self._hdr_grid)
        self._root.addSpacing(8)

        for g_idx, (group_name, items) in enumerate(NAV_GROUPS):
            gl = QLabel(group_name)
            gl.setObjectName("SidebarGroup")
            gl.setContentsMargins(8, 10, 0, 4)
            self._root.addWidget(gl)
            self._group_labels.append(gl)

            div = QFrame()
            div.setObjectName("Divider")
            div.setFrameShape(QFrame.Shape.HLine)
            if g_idx > 0:
                self._root.addWidget(div)
                self._group_dividers.append(div)
            else:
                div.hide()

            for key, label, _icon_name in items:
                btn = QPushButton()
                btn.setObjectName("NavBtn")
                btn.setProperty("active", False)
                btn.setProperty("collapsed", False)
                btn.setToolTip(label)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(self._make_cmd(key))
                self._root.addWidget(btn)
                self._nav_buttons[key] = btn

        self._root.addStretch(1)
        self._theme_lbl = QLabel(palette.display_name)
        self._theme_lbl.setObjectName("Muted")
        self._theme_lbl.setContentsMargins(6, 0, 0, 4)
        self._root.addWidget(self._theme_lbl)

        self._cycle_btn = QPushButton("  Cycle Theme")
        self._cycle_btn.setProperty("collapsed", False)
        self._cycle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cycle_btn.clicked.connect(self.cycle_theme_requested.emit)
        self._root.addWidget(self._cycle_btn)

        self._apply_collapsed_state(animate=False)

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    def expanded_width(self) -> int:
        return int(round(268 * max(1.0, self._font_scale)))

    def set_font_scale(self, font_scale: float) -> None:
        self._font_scale = font_scale
        if not self._collapsed:
            w = self.expanded_width()
            self.setMinimumWidth(w)
            self.setMaximumWidth(w)

    def set_badge(self, key: str, count: int = 0, *, live: bool = False) -> None:
        """Display a live count or LIVE monitoring tag on a sidebar item."""
        if key not in self._nav_buttons:
            return
        self._badges[key] = (max(0, count), live)
        self._refresh_nav_label(key)

    def _refresh_nav_label(self, key: str) -> None:
        btn = self._nav_buttons[key]
        base = VIEW_TITLES[key]
        count, live = self._badges.get(key, (0, False))
        suffix = "  • LIVE" if live else (f"  ({count})" if count > 0 else "")
        btn.setToolTip(f"{base}{suffix}")
        if self._collapsed:
            btn.setText("")
        else:
            btn.setText(f"  {base.replace('&', '&&')}{suffix}")

    def toggle_collapsed(self) -> None:
        self.set_collapsed(not self._collapsed, animate=True)
        self.collapse_toggled.emit(self._collapsed)

    def set_collapsed(self, collapsed: bool, *, animate: bool = True) -> None:
        if self._collapsed == collapsed:
            return
        self._collapsed = collapsed
        self._apply_collapsed_state(animate=animate)

    def _apply_collapsed_state(self, *, animate: bool) -> None:
        c = self._collapsed
        self._root.setContentsMargins(8 if c else 12, 14, 8 if c else 12, 14)

        self._hdr_grid.removeWidget(self._logo_lbl)
        self._hdr_grid.removeWidget(self._brand_text)
        self._hdr_grid.removeWidget(self._toggle_btn)
        if c:
            self._brand_text.hide()
            self._hdr_grid.addWidget(self._logo_lbl, 0, 0, alignment=Qt.AlignmentFlag.AlignCenter)
            self._hdr_grid.addWidget(self._toggle_btn, 1, 0, alignment=Qt.AlignmentFlag.AlignCenter)
            self._hdr_grid.setColumnStretch(1, 0)
        else:
            self._brand_text.show()
            self._hdr_grid.addWidget(self._logo_lbl, 0, 0, alignment=Qt.AlignmentFlag.AlignVCenter)
            self._hdr_grid.addWidget(self._brand_text, 0, 1)
            self._hdr_grid.addWidget(
                self._toggle_btn, 0, 2, alignment=Qt.AlignmentFlag.AlignVCenter
            )
            self._hdr_grid.setColumnStretch(1, 1)

        for gl in self._group_labels:
            gl.setVisible(not c)
        for div in self._group_dividers:
            div.setVisible(c)

        for key, btn in self._nav_buttons.items():
            self._refresh_nav_label(key)
            btn.setProperty("collapsed", c)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self._theme_lbl.setVisible(not c)
        self._cycle_btn.setText("" if c else "  Cycle Theme")
        self._cycle_btn.setProperty("collapsed", c)
        self._cycle_btn.setToolTip(f"Cycle Theme ({self._palette.display_name}) — Ctrl+T")
        self._cycle_btn.style().unpolish(self._cycle_btn)
        self._cycle_btn.style().polish(self._cycle_btn)

        icon_name = "sidebar-expand" if c else "sidebar-collapse"
        self._toggle_btn.setIcon(make_icon(icon_name, self._palette.text, 16))
        self._toggle_btn.setToolTip("Expand Sidebar (Ctrl+B)" if c else "Collapse Sidebar (Ctrl+B)")

        target_w = COLLAPSED_SIDEBAR_WIDTH if c else self.expanded_width()
        if not animate or self.reduce_motion:
            self.setMinimumWidth(target_w)
            self.setMaximumWidth(target_w)
            return

        if self._anim_group is not None:
            self._anim_group.stop()
        cur_w = self.width() or target_w
        group = QParallelAnimationGroup(self)
        for prop in (b"minimumWidth", b"maximumWidth"):
            anim = QPropertyAnimation(self, prop, group)
            anim.setDuration(160)
            anim.setStartValue(cur_w)
            anim.setEndValue(target_w)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            group.addAnimation(anim)
        group.start()
        self._anim_group = group

    def _make_cmd(self, key: str) -> Callable[[], None]:
        def _emit() -> None:
            self.view_selected.emit(key)

        return _emit

    def set_active(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._nav_buttons.items():
            active = k == key
            btn.setProperty("active", active)
            color = self._palette.accent if active else self._palette.muted
            btn.setIcon(make_icon(VIEW_ICONS[k], color, 17))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._theme_lbl.setText(palette.display_name)
        self._cycle_btn.setIcon(make_icon("palette", palette.accent, 16))
        self._cycle_btn.setToolTip(f"Cycle Theme ({palette.display_name}) — Ctrl+T")
        icon_name = "sidebar-expand" if self._collapsed else "sidebar-collapse"
        self._toggle_btn.setIcon(make_icon(icon_name, palette.text, 16))
        self.set_active(self._active_key)


class TopBarWidget(QWidget):
    """Context-aware view header with subtitle, sandbox status pill, and picker."""

    browse_requested = Signal()
    recent_selected = Signal(str)

    def __init__(
        self, initial_sandbox: str, palette: ThemePalette, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        tb = QHBoxLayout(self)
        tb.setContentsMargins(18, 11, 18, 11)
        tb.setSpacing(12)

        t_col = QVBoxLayout()
        t_col.setContentsMargins(0, 0, 0, 0)
        t_col.setSpacing(2)
        self._title_lbl = QLabel("Scanner & Monitor")
        self._title_lbl.setObjectName("ViewTitle")
        self._sub_lbl = QLabel(VIEW_SUBTITLES["scanner"])
        self._sub_lbl.setObjectName("ViewSubtitle")
        t_col.addWidget(self._title_lbl)
        t_col.addWidget(self._sub_lbl)
        tb.addLayout(t_col)
        tb.addStretch(1)

        self._sandbox_box = QWidget()
        sb_row = QHBoxLayout(self._sandbox_box)
        sb_row.setContentsMargins(0, 0, 0, 0)
        sb_row.setSpacing(8)

        self._guard_pill = QLabel("Unmarked")
        self._guard_pill.setObjectName("SevMed")
        sb_row.addWidget(self._guard_pill)

        self._target_edit = QLineEdit(initial_sandbox)
        self._target_edit.setMinimumWidth(210)
        self._target_edit.setToolTip(initial_sandbox)
        self._target_edit.setCursorPosition(0)
        self._target_edit.textChanged.connect(self.refresh_sandbox_status)
        sb_row.addWidget(self._target_edit)

        self._recent_cb = StyledComboBox(palette)
        self._recent_cb.setMinimumWidth(145)
        self._recent_cb.activated.connect(self._on_recent)
        sb_row.addWidget(self._recent_cb)

        self._browse_btn = QPushButton("Browse")
        self._browse_btn.clicked.connect(self.browse_requested.emit)
        sb_row.addWidget(self._browse_btn)
        tb.addWidget(self._sandbox_box)
        self.refresh_sandbox_status()

    @property
    def sandbox_status_text(self) -> str:
        return self._guard_pill.text()

    def set_view(self, key: str) -> None:
        self._title_lbl.setText(VIEW_TITLES[key])
        self._sub_lbl.setText(VIEW_SUBTITLES.get(key, ""))
        self._sandbox_box.setVisible(key in SANDBOX_AWARE_VIEWS)
        if key in SANDBOX_AWARE_VIEWS:
            self.refresh_sandbox_status()

    def refresh_sandbox_status(self) -> None:
        raw = self._target_edit.text().strip()
        self._target_edit.setToolTip(raw or "Select a sandbox folder")
        path = Path(raw) if raw else None
        if path is None or not path.is_dir():
            text, obj, tip = "Missing", "SevHigh", "Folder does not exist yet."
        elif (path / SANDBOX_MARKER_FILE).is_file():
            text, obj, tip = "Protected", "SevLow", "Verified .odyssey_sandbox guard present."
        else:
            text, obj, tip = "Unmarked", "SevMed", "Folder exists; initialize sandbox before sim."
        self._guard_pill.setText(text)
        self._guard_pill.setObjectName(obj)
        self._guard_pill.setToolTip(tip)
        self._guard_pill.style().unpolish(self._guard_pill)
        self._guard_pill.style().polish(self._guard_pill)

    def target_text(self) -> str:
        return self._target_edit.text().strip()

    def set_target_text(self, path: str) -> None:
        self._target_edit.setText(path)
        self._target_edit.setCursorPosition(0)
        self.refresh_sandbox_status()

    def set_recent_paths(self, paths: list[str]) -> None:
        self._recent_cb.blockSignals(True)
        self._recent_cb.clear()
        for path in paths:
            if path.strip():
                self._recent_cb.addItem(f"Recent: {Path(path).name or path}", userData=path)
        self._recent_cb.blockSignals(False)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._browse_btn.setIcon(make_icon("folder", palette.text, 15))
        self._recent_cb.apply_palette(palette)

    def _on_recent(self, idx: int) -> None:
        chosen = self._recent_cb.itemData(idx)
        if isinstance(chosen, str) and chosen.strip():
            self.recent_selected.emit(chosen)


class StatusBarWidget(QWidget):
    """Pinned bottom status bar with auto-hiding progress and Ctrl+K command trigger."""

    command_palette_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        st = QHBoxLayout(self)
        st.setContentsMargins(14, 7, 14, 7)
        st.setSpacing(10)

        self._spinner = QtArcSpinner(palette, size=18)
        st.addWidget(self._spinner)
        self._status_lbl = QLabel("Ready — Press Ctrl+K for Command Palette")
        self._status_lbl.setObjectName("Muted")
        st.addWidget(self._status_lbl, 1)

        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedWidth(180)
        self._progress.hide()
        st.addWidget(self._progress)

        self._pct_lbl = QLabel("")
        self._pct_lbl.setObjectName("Muted")
        self._pct_lbl.setFixedWidth(36)
        self._pct_lbl.hide()
        st.addWidget(self._pct_lbl)

        self._cmd_btn = QPushButton("Ctrl+K  Commands")
        self._cmd_btn.setObjectName("CompactBtn")
        self._cmd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cmd_btn.clicked.connect(self.command_palette_requested.emit)
        st.addWidget(self._cmd_btn)

    def set_status(self, message: str) -> None:
        self._status_lbl.setText(message)

    def set_progress(self, pct: int, message: str) -> None:
        active = 0 < pct < 100
        self._progress.setValue(pct)
        self._progress.setVisible(active)
        self._pct_lbl.setText(f"{pct}%" if active else "")
        self._pct_lbl.setVisible(active)
        self._cmd_btn.setVisible(not active)
        self._status_lbl.setText(message)

    def set_spinning(self, active: bool, *, reduce_motion: bool = False) -> None:
        self._spinner.set_active(active, reduce_motion=reduce_motion)

    def apply_palette(self, palette: ThemePalette) -> None:
        self._spinner.set_palette(palette)
        self._cmd_btn.setIcon(make_icon("search", palette.muted, 13))
