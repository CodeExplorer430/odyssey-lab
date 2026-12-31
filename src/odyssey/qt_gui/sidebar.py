"""Collapsible, scale-responsive Qt 6 left navigation rail with live badges."""

from __future__ import annotations

import contextlib
from collections.abc import Callable

from PySide6.QtCore import (
    QAbstractAnimation,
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
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from odyssey.assets import get_icon_png_path
from odyssey.constants import APP_VERSION
from odyssey.gui.palettes import ThemePalette
from odyssey.qt_gui.icons import make_icon
from odyssey.qt_gui.nav_meta import (
    COLLAPSED_SIDEBAR_WIDTH,
    NAV_GROUPS,
    VIEW_ICONS,
    VIEW_TITLES,
)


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
        self._toggle_btn.setAccessibleName("Toggle sidebar")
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

            if g_idx > 0:
                div = QFrame()
                div.setObjectName("Divider")
                div.setFrameShape(QFrame.Shape.HLine)
                self._root.addWidget(div)
                self._group_dividers.append(div)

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
            with contextlib.suppress(RuntimeError):
                self._anim_group.stop()
            self._anim_group = None
        cur_w = self.width() or target_w
        group = QParallelAnimationGroup(self)
        for prop in (b"minimumWidth", b"maximumWidth"):
            anim = QPropertyAnimation(self, prop, group)
            anim.setDuration(160)
            anim.setStartValue(cur_w)
            anim.setEndValue(target_w)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            group.addAnimation(anim)
        group.finished.connect(lambda g=group: self._clear_anim_group(g))
        self._anim_group = group
        group.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _clear_anim_group(self, group: QParallelAnimationGroup) -> None:
        if self._anim_group is group:
            self._anim_group = None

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
