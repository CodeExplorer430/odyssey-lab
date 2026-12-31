"""Ctrl+K Command Palette for fast keyboard navigation, actions, and theme switching."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from odyssey.gui.palettes import THEME_ORDER, THEMES, ThemePalette
from odyssey.qt_gui.chrome import VIEW_ICONS, VIEW_ORDER, VIEW_TITLES
from odyssey.qt_gui.icons import make_icon


def bind_workbench_shortcuts(
    parent: QWidget,
    *,
    select_view: Callable[[str], None],
    on_scan: Callable[[], None],
    on_recover: Callable[[], None],
    on_cycle_theme: Callable[[], None],
    on_toggle_sidebar: Callable[[], None],
    on_open_palette: Callable[[], object],
    on_scale_delta: Callable[[float], None],
    on_scale_reset: Callable[[], None],
) -> None:
    """Bind cross-platform workbench keyboard shortcuts onto the main window."""
    for idx, key in enumerate(VIEW_ORDER, 1):
        QShortcut(QKeySequence(f"Ctrl+{idx}"), parent).activated.connect(partial(select_view, key))
    pairs: tuple[tuple[str, Callable[[], object]], ...] = (
        ("Ctrl+S", on_scan),
        ("Ctrl+R", on_recover),
        ("Ctrl+T", on_cycle_theme),
        ("Ctrl+B", on_toggle_sidebar),
        ("Ctrl+K", on_open_palette),
        ("Ctrl+=", partial(on_scale_delta, 0.1)),
        ("Ctrl++", partial(on_scale_delta, 0.1)),
        ("Ctrl+-", partial(on_scale_delta, -0.1)),
        ("Ctrl+0", on_scale_reset),
        ("F1", partial(select_view, "about")),
    )
    for seq, handler in pairs:
        QShortcut(QKeySequence(seq), parent).activated.connect(handler)


def build_workbench_commands(
    *,
    select_view: Callable[[str], None],
    apply_theme: Callable[[str], None],
    on_scan: Callable[[], None],
    on_recover: Callable[[], None],
    on_toggle_watch: Callable[[], None],
    on_toggle_sidebar: Callable[[], None],
    on_reset_scale: Callable[[], None],
) -> list[CommandEntry]:
    """Assemble navigation, action, and theme commands for the Ctrl+K palette."""
    entries: list[CommandEntry] = []
    for idx, key in enumerate(VIEW_ORDER, 1):
        entries.append(
            CommandEntry(
                category="Navigate",
                title=VIEW_TITLES[key],
                shortcut=f"Ctrl+{idx}",
                icon_name=VIEW_ICONS[key],
                callback=partial(select_view, key),
            )
        )
    entries.extend(
        [
            CommandEntry("Action", "Scan Active Sandbox", "Ctrl+S", "shield", on_scan),
            CommandEntry("Action", "Recover & Clean Sandbox", "Ctrl+R", "restore", on_recover),
            CommandEntry("Action", "Toggle Live Sandbox Watch", "", "eye", on_toggle_watch),
            CommandEntry(
                "Action", "Toggle Sidebar Collapse", "Ctrl+B", "sidebar-collapse", on_toggle_sidebar
            ),
            CommandEntry(
                "Action", "Reset UI Text Scale (100%)", "Ctrl+0", "sliders", on_reset_scale
            ),
        ]
    )
    for t_key in THEME_ORDER:
        pal = THEMES[t_key]
        entries.append(
            CommandEntry(
                category="Theme",
                title=f"{pal.display_name} ({pal.category})",
                shortcut="",
                icon_name="palette",
                callback=partial(apply_theme, t_key),
            )
        )
    return entries


@dataclass(frozen=True)
class CommandEntry:
    """Single actionable item displayed inside the Command Palette."""

    category: str
    title: str
    shortcut: str
    icon_name: str
    callback: Callable[[], None]


class CommandPaletteDialog(QDialog):
    """Sleek frameless modal command launcher (Ctrl+K)."""

    def __init__(
        self,
        commands: list[CommandEntry],
        *,
        palette: ThemePalette,
        font_scale: float = 1.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._all_commands = commands
        self._filtered: list[CommandEntry] = list(commands)
        self._palette = palette
        self._executed = False

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setObjectName("CommandPalette")
        scale = max(1.0, font_scale)
        self.setFixedSize(int(540 * scale), int(410 * scale))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setObjectName("PaletteFrame")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_icon("search", palette.accent, 17).pixmap(17, 17))
        search_row.addWidget(icon_lbl)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Jump to view, run action, or switch theme...")
        self._input.textChanged.connect(self._filter_items)
        self._input.returnPressed.connect(self._run_selected)
        search_row.addWidget(self._input, 1)

        esc_pill = QLabel("ESC")
        esc_pill.setObjectName("MonoPill")
        search_row.addWidget(esc_pill)
        box.addLayout(search_row)

        self._list = QListWidget()
        self._list.setObjectName("PaletteList")
        self._list.itemClicked.connect(lambda _item: self._run_selected())
        box.addWidget(self._list, 1)

        hint = QLabel("Use Up/Down arrows and Enter to run  •  Esc to close")
        hint.setObjectName("Muted")
        box.addWidget(hint)

        outer.addWidget(frame)
        self._filter_items("")

    @property
    def search_input(self) -> QLineEdit:
        return self._input

    def visible_count(self) -> int:
        return len(self._filtered)

    def open_centered(self) -> None:
        self._executed = False
        parent = self.parentWidget()
        if parent is not None:
            geo = parent.frameGeometry()
            cx = geo.x() + (geo.width() - self.width()) // 2
            cy = geo.y() + max(72, int(geo.height() * 0.14))
            self.move(cx, cy)
        self._input.clear()
        self._filter_items("")
        self.show()
        self.raise_()
        self.activateWindow()
        self._input.setFocus()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Down and self._list.count() > 0:
            nxt = min(self._list.count() - 1, self._list.currentRow() + 1)
            self._list.setCurrentRow(nxt)
            return
        if key == Qt.Key.Key_Up and self._list.count() > 0:
            prv = max(0, self._list.currentRow() - 1)
            self._list.setCurrentRow(prv)
            return
        if key in {Qt.Key.Key_Return, Qt.Key.Key_Enter}:
            self._run_selected()
            return
        if key == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def _filter_items(self, query: str) -> None:
        needle = query.strip().lower()
        self._filtered = [
            c
            for c in self._all_commands
            if not needle or needle in c.title.lower() or needle in c.category.lower()
        ]
        self._list.clear()
        for entry in self._filtered:
            shortcut_txt = f"   [{entry.shortcut}]" if entry.shortcut else ""
            item = QListWidgetItem(
                make_icon(entry.icon_name, self._palette.accent, 15),
                f"{entry.category}  •  {entry.title}{shortcut_txt}",
            )
            self._list.addItem(item)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _run_selected(self) -> None:
        if self._executed:
            return
        row = self._list.currentRow()
        if 0 <= row < len(self._filtered):
            self._executed = True
            cmd = self._filtered[row]
            self.close()
            cmd.callback()
