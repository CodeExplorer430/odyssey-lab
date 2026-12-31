"""Modern 2026 QSS design system generator for all 6 WCAG AA+ Odyssey palettes."""

from __future__ import annotations

from odyssey.gui.palettes import (
    ThemePalette,
    default_mono_font_family,
    default_ui_font_family,
    scaled_size,
)


def build_qss(palette: ThemePalette, font_scale: float = 1.0) -> str:
    """Compile a cohesive QSS stylesheet from `ThemePalette` and `font_scale`."""
    sans = default_ui_font_family()
    mono = default_mono_font_family()
    base = scaled_size(10, font_scale)
    small = scaled_size(9, font_scale)
    xs = scaled_size(8, font_scale)
    h1 = scaled_size(16, font_scale)
    h2 = scaled_size(12, font_scale)
    kpi = scaled_size(20, font_scale)

    p = palette
    return f"""
    QMainWindow, QWidget {{
        background-color: {p.bg};
        color: {p.text};
        font-family: "{sans}", sans-serif;
        font-size: {base}pt;
    }}

    QWidget#Sidebar {{
        background-color: {p.surface};
        border-right: 1px solid {p.border};
    }}
    QWidget#TopBar {{
        background-color: {p.bg};
        border-bottom: 1px solid {p.border};
    }}
    QWidget#StatusBar {{
        background-color: {p.surface};
        border-top: 1px solid {p.border};
    }}
    QWidget#Sidebar QWidget, QWidget#TopBar QWidget, QWidget#StatusBar QWidget {{
        background: transparent;
    }}
    QFrame#Divider {{
        background-color: {p.border};
        border: none;
        max-height: 1px;
        min-height: 1px;
        margin: 6px 8px;
    }}

    QFrame#Card, QFrame#SummaryCard, QFrame#EmptyCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}
    QFrame#MetricCard {{
        background-color: {p.card};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}
    QFrame#FindingCard, QFrame#QuarantineCard {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 11px;
    }}
    QFrame#FindingCard:hover, QFrame#QuarantineCard:hover, QFrame#FindingCard:focus {{
        background-color: {p.card};
        border: 1px solid {p.accent};
        outline: none;
    }}
    QFrame#FindingCard[selected="true"] {{
        background-color: {p.selection_bg};
        border: 1px solid {p.accent};
    }}

    QLabel {{
        background: transparent;
        color: {p.text};
    }}
    QLabel#BrandTitle {{
        color: {p.accent};
        font-size: {scaled_size(13, font_scale)}pt;
        font-weight: 700;
    }}
    QLabel#ViewTitle {{
        color: {p.text};
        font-size: {h1}pt;
        font-weight: 700;
    }}
    QLabel#ViewSubtitle {{
        color: {p.muted};
        font-size: {small}pt;
    }}
    QLabel#SectionHeading {{
        color: {p.accent};
        font-size: {h2}pt;
        font-weight: 700;
    }}
    QLabel#SidebarGroup {{
        color: {p.muted};
        font-size: {xs}pt;
        font-weight: 700;
        letter-spacing: 1px;
    }}
    QLabel#Muted {{
        color: {p.muted};
        font-size: {small}pt;
    }}
    QLabel#KpiValue {{
        font-size: {kpi}pt;
        font-weight: 700;
    }}
    QLabel#MonoPill {{
        background-color: {p.card};
        color: {p.muted};
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 2px 7px;
        font-family: "{mono}", monospace;
        font-size: {xs}pt;
    }}
    QLabel#Chip {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: {xs}pt;
        font-weight: 600;
    }}
    QLabel#SevHigh {{
        background-color: {p.card};
        color: {p.high};
        border: 1px solid {p.high};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: {xs}pt;
        font-weight: 700;
    }}
    QLabel#SevMed {{
        background-color: {p.card};
        color: {p.medium};
        border: 1px solid {p.medium};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: {xs}pt;
        font-weight: 700;
    }}
    QLabel#SevLow {{
        background-color: {p.card};
        color: {p.ok};
        border: 1px solid {p.ok};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: {xs}pt;
        font-weight: 700;
    }}

    QPushButton {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {p.selection_bg};
        border-color: {p.accent};
    }}
    QPushButton:focus {{
        border: 2px solid {p.accent};
    }}
    QPushButton:disabled {{
        background-color: {p.surface};
        color: {p.muted};
        border-color: {p.border};
    }}
    QPushButton#Primary {{
        background-color: {p.accent};
        color: {p.accent_fg};
        border: 1px solid {p.accent};
        font-weight: 700;
    }}
    QPushButton#Primary:hover {{
        background-color: {p.secondary};
        border-color: {p.secondary};
        color: {p.accent_fg};
    }}
    QPushButton#Ghost {{
        background-color: transparent;
        border: 1px solid transparent;
        color: {p.muted};
        padding: 5px 9px;
    }}
    QPushButton#Ghost:hover {{
        background-color: {p.card};
        color: {p.text};
        border-color: {p.border};
    }}
    QPushButton#Danger {{
        background-color: transparent;
        color: {p.high};
        border: 1px solid {p.high};
        padding: 5px 11px;
    }}
    QPushButton#Danger:hover {{
        background-color: {p.high};
        color: {p.accent_fg};
    }}

    QPushButton#SidebarToggle {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 7px;
        padding: 0px;
    }}
    QPushButton#SidebarToggle:hover {{
        background-color: {p.selection_bg};
        border-color: {p.accent};
    }}
    QPushButton#CompactBtn {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 7px;
        padding: 4px 10px;
        font-size: {small}pt;
        font-weight: 600;
    }}
    QPushButton#CompactBtn:hover {{
        background-color: {p.selection_bg};
        border-color: {p.accent};
    }}
    QPushButton#NavBtn {{
        background-color: transparent;
        color: {p.muted};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 9px 12px;
        text-align: left;
        font-weight: 500;
    }}
    QPushButton#NavBtn[collapsed="true"] {{
        padding: 9px 0px;
        text-align: center;
    }}
    QPushButton#NavBtn:hover {{
        background-color: {p.card};
        color: {p.text};
        border: 1px solid {p.border};
    }}
    QPushButton#NavBtn[active="true"] {{
        background-color: {p.selection_bg};
        color: {p.accent};
        border: 1px solid {p.border};
        font-weight: 700;
    }}
    QPushButton[collapsed="true"] {{
        padding: 8px 0px;
        text-align: center;
    }}
    QFrame#SegmentedBar {{
        background-color: {p.input_bg};
        border: 1px solid {p.border};
        border-radius: 10px;
    }}
    QPushButton[segment="true"] {{
        background-color: transparent;
        color: {p.muted};
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 4px 12px;
        font-size: {small}pt;
        font-weight: 600;
    }}
    QPushButton[segment="true"]:hover {{
        color: {p.text};
        background-color: {p.surface};
    }}
    QPushButton[segment="true"][active="true"] {{
        background-color: {p.accent};
        color: {p.accent_fg};
        border-color: {p.accent};
        font-weight: 700;
    }}
    QPushButton#WatchActive {{
        background-color: {p.selection_bg};
        color: {p.secondary};
        border: 1px solid {p.secondary};
        font-weight: 700;
    }}
    QFrame#PaletteFrame {{
        background-color: {p.surface};
        border: 1px solid {p.accent};
        border-radius: 12px;
    }}
    QListWidget#PaletteList {{
        background-color: {p.input_bg};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 4px;
        outline: 0;
    }}
    QListWidget#PaletteList::item {{
        padding: 7px 10px;
        border-radius: 6px;
    }}
    QListWidget#PaletteList::item:selected {{
        background-color: {p.selection_bg};
        color: {p.accent};
        font-weight: 600;
    }}

    QPushButton[chip="true"] {{
        background-color: {p.surface};
        color: {p.muted};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 4px 12px;
        font-size: {small}pt;
        font-weight: 600;
    }}
    QPushButton[chip="true"]:hover {{
        color: {p.text};
        border-color: {p.accent};
    }}
    QPushButton[chip="true"][active="true"] {{
        background-color: {p.accent};
        color: {p.accent_fg};
        border-color: {p.accent};
        font-weight: 700;
    }}
    QPushButton#NavBtn:focus, QPushButton#SidebarToggle:focus, QPushButton#CompactBtn:focus,
    QPushButton#Ghost:focus, QPushButton#Danger:focus, QPushButton#WatchActive:focus,
    QPushButton[chip="true"]:focus, QPushButton[segment="true"]:focus {{
        border: 2px solid {p.accent};
    }}
    QPushButton#Primary:focus, QPushButton[chip="true"][active="true"]:focus,
    QPushButton[segment="true"][active="true"]:focus {{
        border: 2px solid {p.text};
    }}

    QLineEdit, QPlainTextEdit, QTextEdit {{
        background-color: {p.input_bg};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 10px;
        selection-background-color: {p.selection_bg};
        selection-color: {p.selection_fg};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border: 2px solid {p.accent};
    }}
    QPlainTextEdit#MonoEditor {{
        font-family: "{mono}", monospace;
        font-size: {small}pt;
    }}

    QComboBox {{
        background-color: {p.input_bg};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 8px;
        padding: 6px 12px;
        min-height: 20px;
    }}
    QComboBox:hover, QComboBox:focus {{
        border-color: {p.accent};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 24px;
        border: none;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 0px;
        selection-background-color: {p.selection_bg};
        selection-color: {p.accent};
        padding: 4px;
        outline: 0;
    }}
    QComboBox QAbstractItemView::item {{
        min-height: 28px;
        padding: 4px 10px;
        border: none;
        border-radius: 4px;
    }}
    QComboBox QAbstractItemView::item:selected,
    QComboBox QAbstractItemView::item:hover {{
        background-color: {p.selection_bg};
        color: {p.accent};
    }}

    QCheckBox {{
        color: {p.text};
        spacing: 8px;
        background: transparent;
    }}

    QSlider::groove:horizontal {{
        height: 6px;
        background: {p.card};
        border-radius: 3px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p.accent};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: {p.accent};
        border: 2px solid {p.surface};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}

    QTreeWidget {{
        background-color: {p.input_bg};
        color: {p.text};
        border: 1px solid {p.border};
        border-radius: 10px;
        alternate-background-color: {p.surface};
        outline: 0;
    }}
    QTreeWidget::item {{
        padding: 5px 6px;
    }}
    QTreeWidget::item:selected {{
        background-color: {p.selection_bg};
        color: {p.selection_fg};
    }}
    QHeaderView::section {{
        background-color: {p.card};
        color: {p.accent};
        border: none;
        border-bottom: 1px solid {p.border};
        padding: 6px 8px;
        font-weight: 700;
    }}

    QProgressBar {{
        background-color: {p.card};
        border: 1px solid {p.border};
        border-radius: 5px;
        height: 10px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {p.accent};
        border-radius: 4px;
    }}

    QScrollArea {{ border: none; background: transparent; }}
    QSplitter::handle {{ background-color: {p.border}; width: 2px; height: 2px; margin: 2px; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 0; }}
    QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 28px; }}
    QScrollBar::handle:vertical:hover {{ background: {p.accent}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none; height: 0px;
    }}
    QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0 2px; }}
    QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 28px; }}
    QScrollBar::handle:horizontal:hover {{ background: {p.accent}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none; width: 0px;
    }}
    """
