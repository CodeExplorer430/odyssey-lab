"""JSON syntax highlighter and soft-wrap helper for VisualSummaryPanel."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from odyssey.gui.palettes import ThemePalette


def soft_wrap_label(value: str) -> str:
    """Allow Qt QLabel word-wrap on long unbroken file paths or 64-char SHA-256 digests."""
    if len(value) <= 36:
        return value
    if "/" in value or "\\" in value:
        return value.replace("/", "/\u200b").replace("\\", "\\\u200b")
    if " " not in value:
        return "\u200b".join(value[i : i + 32] for i in range(0, len(value), 32))
    return value


class JsonSyntaxHighlighter(QSyntaxHighlighter):
    """Single-pass JSON syntax highlighter themed to the active ThemePalette."""

    _TOKEN_RE = re.compile(
        r'(?P<key>"[^"\\]*(?:\\.[^"\\]*)*"\s*(?=:))'
        r'|(?P<string>"[^"\\]*(?:\\.[^"\\]*)*")'
        r"|(?P<number>(?<![\w])-?\d+(?:\.\d+)?\b)"
        r"|(?P<bool>\b(?:true|false|null)\b)"
    )

    def __init__(self, doc: QTextDocument, palette: ThemePalette) -> None:
        super().__init__(doc)
        self._formats: dict[str, QTextCharFormat] = {}
        self.apply_palette(palette)

    def apply_palette(self, palette: ThemePalette) -> None:
        colors = {
            "key": palette.accent,
            "string": palette.secondary,
            "number": palette.ok,
            "bool": palette.medium,
        }
        self._formats.clear()
        for role, color in colors.items():
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if role == "key":
                fmt.setFontWeight(700)
            self._formats[role] = fmt
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        for match in self._TOKEN_RE.finditer(text):
            role = match.lastgroup
            if role is not None and role in self._formats:
                self.setFormat(match.start(), match.end() - match.start(), self._formats[role])
