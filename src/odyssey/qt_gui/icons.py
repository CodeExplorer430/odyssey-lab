"""Crisp anti-aliased QPainter vector stroke icons (consistent 1.75px stroke)."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}
_HOOKED_APPS: set[int] = set()


def clear_icon_cache() -> None:
    """Release cached QPixmap-backed QIcons cleanly on application teardown."""
    _ICON_CACHE.clear()


def make_icon(name: str, color: str, size: int = 18) -> QIcon:
    """Return a cached crisp vector stroke QIcon for `name` in `color`."""
    app = QCoreApplication.instance()
    if app is not None and id(app) not in _HOOKED_APPS:
        _HOOKED_APPS.add(id(app))
        app.aboutToQuit.connect(clear_icon_cache)

    key = (name, color, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    # Render at 2x scale for razor-sharp HiDPI edges
    scale = 2
    px = size * scale
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(scale, scale)

    pen = QPen(QColor(color), 1.65)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    s = float(size)
    _draw_glyph(painter, name, s)
    painter.end()

    pixmap.setDevicePixelRatio(scale)
    icon = QIcon(pixmap)
    _ICON_CACHE[key] = icon
    return icon


def _draw_glyph(p: QPainter, name: str, s: float) -> None:
    u = s / 24.0  # Normalized 24x24 icon grid

    if name == "shield":
        path = QPainterPath()
        path.moveTo(12 * u, 2.5 * u)
        path.lineTo(19.5 * u, 5.5 * u)
        path.lineTo(19.5 * u, 11.5 * u)
        path.cubicTo(19.5 * u, 16.8 * u, 16.2 * u, 20.1 * u, 12 * u, 21.5 * u)
        path.cubicTo(7.8 * u, 20.1 * u, 4.5 * u, 16.8 * u, 4.5 * u, 11.5 * u)
        path.lineTo(4.5 * u, 5.5 * u)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(9 * u, 12 * u), QPointF(11.2 * u, 14.2 * u))
        p.drawLine(QPointF(11.2 * u, 14.2 * u), QPointF(15.5 * u, 9.8 * u))
    elif name == "vault":
        p.drawRoundedRect(QRectF(3.5 * u, 4.5 * u, 17 * u, 15 * u), 2.5 * u, 2.5 * u)
        p.drawEllipse(QPointF(12 * u, 12 * u), 3.2 * u, 3.2 * u)
        p.drawLine(QPointF(12 * u, 8.8 * u), QPointF(12 * u, 7.2 * u))
        p.drawLine(QPointF(15.2 * u, 12 * u), QPointF(16.8 * u, 12 * u))
    elif name == "flask":
        path = QPainterPath()
        path.moveTo(9 * u, 3 * u)
        path.lineTo(15 * u, 3 * u)
        path.moveTo(10 * u, 3 * u)
        path.lineTo(10 * u, 9 * u)
        path.lineTo(4.8 * u, 18.5 * u)
        path.cubicTo(4.2 * u, 19.6 * u, 5 * u, 21 * u, 6.4 * u, 21 * u)
        path.lineTo(17.6 * u, 21 * u)
        path.cubicTo(19 * u, 21 * u, 19.8 * u, 19.6 * u, 19.2 * u, 18.5 * u)
        path.lineTo(14 * u, 9 * u)
        path.lineTo(14 * u, 3 * u)
        p.drawPath(path)
        p.drawLine(QPointF(7.5 * u, 15.5 * u), QPointF(16.5 * u, 15.5 * u))
    elif name == "key":
        p.drawEllipse(QPointF(8 * u, 12 * u), 4 * u, 4 * u)
        p.drawLine(QPointF(12 * u, 12 * u), QPointF(21 * u, 12 * u))
        p.drawLine(QPointF(17.5 * u, 12 * u), QPointF(17.5 * u, 15.5 * u))
        p.drawLine(QPointF(20.5 * u, 12 * u), QPointF(20.5 * u, 15 * u))
    elif name == "cpu":
        p.drawRoundedRect(QRectF(6 * u, 6 * u, 12 * u, 12 * u), 2 * u, 2 * u)
        p.drawRoundedRect(QRectF(9.5 * u, 9.5 * u, 5 * u, 5 * u), 1 * u, 1 * u)
        for pos in (9 * u, 15 * u):
            p.drawLine(QPointF(pos, 3 * u), QPointF(pos, 6 * u))
            p.drawLine(QPointF(pos, 18 * u), QPointF(pos, 21 * u))
            p.drawLine(QPointF(3 * u, pos), QPointF(6 * u, pos))
            p.drawLine(QPointF(18 * u, pos), QPointF(21 * u, pos))
    elif name == "sliders":
        for y, knob_x in ((6.5 * u, 9 * u), (12 * u, 15.5 * u), (17.5 * u, 10.5 * u)):
            p.drawLine(QPointF(4 * u, y), QPointF(20 * u, y))
            p.drawEllipse(QPointF(knob_x, y), 2 * u, 2 * u)
    elif name == "info":
        p.drawEllipse(QPointF(12 * u, 12 * u), 9 * u, 9 * u)
        p.drawLine(QPointF(12 * u, 11 * u), QPointF(12 * u, 16.5 * u))
        p.drawPoint(QPointF(12 * u, 7.8 * u))
    elif name == "search":
        p.drawEllipse(QPointF(10.5 * u, 10.5 * u), 6.2 * u, 6.2 * u)
        p.drawLine(QPointF(15.2 * u, 15.2 * u), QPointF(20.2 * u, 20.2 * u))
    elif name == "copy":
        p.drawRoundedRect(QRectF(8.5 * u, 8.5 * u, 11 * u, 11 * u), 2 * u, 2 * u)
        path = QPainterPath()
        path.moveTo(6 * u, 15.5 * u)
        path.lineTo(5 * u, 15.5 * u)
        path.lineTo(5 * u, 5 * u)
        path.lineTo(15.5 * u, 5 * u)
        path.lineTo(15.5 * u, 6 * u)
        p.drawPath(path)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3 * u, 7 * u)
        path.lineTo(9.5 * u, 7 * u)
        path.lineTo(11.5 * u, 9.5 * u)
        path.lineTo(21 * u, 9.5 * u)
        path.lineTo(21 * u, 19 * u)
        path.lineTo(3 * u, 19 * u)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "eye":
        path = QPainterPath()
        path.moveTo(2.5 * u, 12 * u)
        path.quadTo(12 * u, 4.5 * u, 21.5 * u, 12 * u)
        path.quadTo(12 * u, 19.5 * u, 2.5 * u, 12 * u)
        p.drawPath(path)
        p.drawEllipse(QPointF(12 * u, 12 * u), 2.8 * u, 2.8 * u)
    elif name == "download":
        p.drawLine(QPointF(12 * u, 4 * u), QPointF(12 * u, 15 * u))
        p.drawLine(QPointF(8 * u, 11.5 * u), QPointF(12 * u, 15.5 * u))
        p.drawLine(QPointF(16 * u, 11.5 * u), QPointF(12 * u, 15.5 * u))
        p.drawLine(QPointF(5 * u, 19.5 * u), QPointF(19 * u, 19.5 * u))
    elif name == "trash":
        p.drawLine(QPointF(4.5 * u, 6.5 * u), QPointF(19.5 * u, 6.5 * u))
        p.drawLine(QPointF(9 * u, 4 * u), QPointF(15 * u, 4 * u))
        p.drawRoundedRect(QRectF(6.5 * u, 6.5 * u, 11 * u, 13.5 * u), 1.5 * u, 1.5 * u)
    elif name == "restore":
        p.drawArc(QRectF(5 * u, 5 * u, 14 * u, 14 * u), 40 * 16, 285 * 16)
        p.drawLine(QPointF(5 * u, 4.5 * u), QPointF(5 * u, 9.5 * u))
        p.drawLine(QPointF(5 * u, 9.5 * u), QPointF(10 * u, 9.5 * u))
    elif name == "play":
        path = QPainterPath()
        path.moveTo(7 * u, 5 * u)
        path.lineTo(19 * u, 12 * u)
        path.lineTo(7 * u, 19 * u)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "palette":
        p.drawEllipse(QPointF(12 * u, 12 * u), 8.5 * u, 8.5 * u)
        for cx, cy in ((9 * u, 9.5 * u), (14.5 * u, 9 * u), (9.5 * u, 14.5 * u)):
            p.drawEllipse(QPointF(cx, cy), 1.2 * u, 1.2 * u)
    elif name == "alert":
        path = QPainterPath()
        path.moveTo(12 * u, 3.5 * u)
        path.lineTo(21 * u, 19.5 * u)
        path.lineTo(3 * u, 19.5 * u)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12 * u, 9.5 * u), QPointF(12 * u, 14 * u))
        p.drawPoint(QPointF(12 * u, 16.8 * u))
    elif name == "check":
        p.drawEllipse(QPointF(12 * u, 12 * u), 8.5 * u, 8.5 * u)
        p.drawLine(QPointF(8.5 * u, 12.2 * u), QPointF(11 * u, 14.8 * u))
        p.drawLine(QPointF(11 * u, 14.8 * u), QPointF(16 * u, 9.5 * u))
    elif name == "sidebar-collapse":
        p.drawRoundedRect(QRectF(3.5 * u, 4 * u, 17 * u, 16 * u), 2.5 * u, 2.5 * u)
        p.drawLine(QPointF(9.5 * u, 4 * u), QPointF(9.5 * u, 20 * u))
        p.drawLine(QPointF(16 * u, 9.5 * u), QPointF(13 * u, 12 * u))
        p.drawLine(QPointF(13 * u, 12 * u), QPointF(16 * u, 14.5 * u))
    elif name == "sidebar-expand":
        p.drawRoundedRect(QRectF(3.5 * u, 4 * u, 17 * u, 16 * u), 2.5 * u, 2.5 * u)
        p.drawLine(QPointF(9.5 * u, 4 * u), QPointF(9.5 * u, 20 * u))
        p.drawLine(QPointF(13.5 * u, 9.5 * u), QPointF(16.5 * u, 12 * u))
        p.drawLine(QPointF(16.5 * u, 12 * u), QPointF(13.5 * u, 14.5 * u))
    else:
        p.drawLine(QPointF(6 * u, 6 * u), QPointF(18 * u, 18 * u))
        p.drawLine(QPointF(18 * u, 6 * u), QPointF(6 * u, 18 * u))
