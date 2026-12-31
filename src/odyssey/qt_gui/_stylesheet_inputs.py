"""Input, combo, slider, tree, progressbar, and scrollbar QSS fragments."""

from __future__ import annotations

from odyssey.gui.palettes import ThemePalette


def build_input_and_scroll_qss(p: ThemePalette, *, mono: str, small: int) -> str:
    """Return QSS rules for inputs, dropdowns, sliders, trees, progress bars, and scrollbars."""
    return f"""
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
