from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


@lru_cache(maxsize=256)
def vector_icon(kind: str, size: int = 20, color_hex: str = "#63e56f") -> QIcon:
    px = max(16, int(size) * 2)
    pix = QPixmap(px, px)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    s = px / 24.0
    p.scale(s, s)
    pen = QPen(QColor(color_hex), 1.85, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    _draw_glyph(p, kind, QColor(color_hex))
    p.end()
    pix.setDevicePixelRatio(2.0)
    return QIcon(pix)


def _draw_glyph(p: QPainter, kind: str, col: QColor):
    path = QPainterPath()
    if kind in ("caress", "care"):
        path.moveTo(12, 20)
        path.cubicTo(2, 13, 3, 5, 7.5, 5)
        path.cubicTo(10, 5, 12, 8, 12, 8)
        path.cubicTo(12, 8, 14, 5, 16.5, 5)
        path.cubicTo(21, 5, 22, 13, 12, 20)
        p.drawPath(path)
    elif kind == "poke":
        p.drawEllipse(QPointF(12, 12), 4.5, 4.5)
        for dx, dy in ((0, -8), (0, 8), (-8, 0), (8, 0)):
            p.drawLine(QPointF(12 + dx * 0.72, 12 + dy * 0.72), QPointF(12 + dx, 12 + dy))
    elif kind == "ball":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawArc(QRectF(1, 4, 12, 16), -75 * 16, 150 * 16)
        p.drawArc(QRectF(11, 4, 12, 16), 105 * 16, 150 * 16)
    elif kind == "sleep":
        path.moveTo(16.5, 3.5)
        path.cubicTo(7, 1, 1, 13, 8.5, 19.5)
        path.cubicTo(14.5, 23, 21.5, 17.5, 20.5, 11.5)
        path.cubicTo(15, 15.5, 9.5, 8.5, 16.5, 3.5)
        p.drawPath(path)
    elif kind == "work":
        p.drawRoundedRect(QRectF(5, 4, 14, 11), 2, 2)
        p.drawLine(QPointF(2.5, 19), QPointF(21.5, 19))
        p.drawLine(QPointF(5, 15), QPointF(2.5, 19))
        p.drawLine(QPointF(19, 15), QPointF(21.5, 19))
    elif kind in ("mischief", "sparkles", "fireworks"):
        path.moveTo(12, 3)
        path.lineTo(14.2, 9.8)
        path.lineTo(21, 12)
        path.lineTo(14.2, 14.2)
        path.lineTo(12, 21)
        path.lineTo(9.8, 14.2)
        path.lineTo(3, 12)
        path.lineTo(9.8, 9.8)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "corner":
        p.drawLine(QPointF(4, 20), QPointF(4, 4))
        p.drawLine(QPointF(4, 20), QPointF(20, 20))
        p.drawRoundedRect(QRectF(8, 8, 10, 8), 2, 2)
    elif kind == "protest":
        p.drawRoundedRect(QRectF(4, 4, 16, 10), 2, 2)
        p.drawLine(QPointF(12, 14), QPointF(12, 21))
        p.drawLine(QPointF(8, 9), QPointF(16, 9))
    elif kind in ("neural", "memory"):
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 2.5, 2.5)
        for v in (8.5, 12, 15.5):
            p.drawLine(QPointF(v, 3), QPointF(v, 6))
            p.drawLine(QPointF(v, 18), QPointF(v, 21))
            p.drawLine(QPointF(3, v), QPointF(6, v))
            p.drawLine(QPointF(18, v), QPointF(21, v))
        p.drawEllipse(QPointF(12, 12), 2.2, 2.2)
    elif kind in ("hub", "panel"):
        p.drawRoundedRect(QRectF(3.5, 3.5, 7, 7), 1.8, 1.8)
        p.drawRoundedRect(QRectF(13.5, 3.5, 7, 7), 1.8, 1.8)
        p.drawRoundedRect(QRectF(3.5, 13.5, 7, 7), 1.8, 1.8)
        p.drawRoundedRect(QRectF(13.5, 13.5, 7, 7), 1.8, 1.8)
    elif kind == "appearance":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawEllipse(QPointF(9, 9.5), 1.3, 1.3)
        p.drawEllipse(QPointF(14.5, 8.5), 1.3, 1.3)
        p.drawEllipse(QPointF(15.5, 13.5), 1.3, 1.3)
        p.drawEllipse(QPointF(10, 15), 1.6, 1.6)
    elif kind == "studio":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawLine(QPointF(12, 7.5), QPointF(12, 16.5))
        p.drawLine(QPointF(7.5, 12), QPointF(16.5, 12))
    elif kind == "trophy":
        p.drawRoundedRect(QRectF(7, 4, 10, 8), 2.5, 2.5)
        p.drawLine(QPointF(12, 12), QPointF(12, 18))
        p.drawLine(QPointF(8, 19.5), QPointF(16, 19.5))
        p.drawArc(QRectF(3.5, 5, 4, 5), 90 * 16, 180 * 16)
        p.drawArc(QRectF(16.5, 5, 4, 5), -90 * 16, 180 * 16)
    elif kind == "chat":
        p.drawRoundedRect(QRectF(3.5, 4, 17, 12), 3.5, 3.5)
        p.drawLine(QPointF(7.5, 16), QPointF(6, 20.5))
        p.drawLine(QPointF(6, 20.5), QPointF(12, 16))
        for cx in (9, 12, 15):
            p.drawEllipse(QPointF(cx, 10), 0.9, 0.9)
    elif kind == "portal":
        p.drawEllipse(QPointF(12, 12), 8.2, 8.2)
        p.drawEllipse(QPointF(12, 12), 4.6, 4.6)
        p.drawEllipse(QPointF(12, 12), 1.5, 1.5)
    elif kind == "fun":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawEllipse(QPointF(9.2, 9.8), 1.0, 1.0)
        p.drawEllipse(QPointF(14.8, 9.8), 1.0, 1.0)
        p.drawArc(QRectF(8, 11, 8, 5.5), 180 * 16, 180 * 16)
    elif kind == "brain":
        p.drawEllipse(QPointF(9, 9.5), 3.8, 3.8)
        p.drawEllipse(QPointF(15, 9.5), 3.8, 3.8)
        p.drawEllipse(QPointF(9.8, 14.8), 3.4, 3.4)
        p.drawEllipse(QPointF(14.2, 14.8), 3.4, 3.4)
    elif kind == "lock":
        p.drawRoundedRect(QRectF(5.5, 10.5, 13, 9.5), 2.2, 2.2)
        p.drawArc(QRectF(8, 4.5, 8, 9), 0, 180 * 16)
    elif kind == "jetpack":
        p.drawRoundedRect(QRectF(5, 4, 5, 12), 2.2, 2.2)
        p.drawRoundedRect(QRectF(14, 4, 5, 12), 2.2, 2.2)
        p.drawLine(QPointF(10, 9.5), QPointF(14, 9.5))
        p.drawLine(QPointF(7.5, 16), QPointF(6, 21))
        p.drawLine(QPointF(7.5, 16), QPointF(9, 21))
        p.drawLine(QPointF(16.5, 16), QPointF(15, 21))
        p.drawLine(QPointF(16.5, 16), QPointF(18, 21))
    elif kind == "speed":
        p.drawArc(QRectF(3.5, 5, 17, 17), 0, 180 * 16)
        p.drawLine(QPointF(12, 14), QPointF(17.5, 8.5))
        p.drawEllipse(QPointF(12, 14), 1.6, 1.6)
    elif kind in ("audio", "music"):
        p.drawLine(QPointF(9, 17), QPointF(9, 6))
        p.drawLine(QPointF(9, 6), QPointF(18, 4.5))
        p.drawLine(QPointF(18, 4.5), QPointF(18, 15))
        p.drawEllipse(QPointF(7, 17), 2.1, 2.1)
        p.drawEllipse(QPointF(16, 15), 2.1, 2.1)
    elif kind == "vision":
        path.moveTo(2.5, 12)
        path.cubicTo(6.5, 5.5, 17.5, 5.5, 21.5, 12)
        path.cubicTo(17.5, 18.5, 6.5, 18.5, 2.5, 12)
        p.drawPath(path)
        p.drawEllipse(QPointF(12, 12), 2.8, 2.8)
    elif kind == "hide":
        p.drawRoundedRect(QRectF(4, 10, 16, 10), 2, 2)
        p.drawEllipse(QPointF(9.5, 7.5), 1.6, 1.6)
        p.drawEllipse(QPointF(14.5, 7.5), 1.6, 1.6)
    elif kind == "monitor":
        p.drawRoundedRect(QRectF(3, 4.5, 18, 12), 2, 2)
        p.drawLine(QPointF(12, 16.5), QPointF(12, 20))
        p.drawLine(QPointF(8, 20), QPointF(16, 20))
    elif kind == "dance":
        p.drawEllipse(QPointF(12, 5.5), 2.2, 2.2)
        p.drawLine(QPointF(12, 8), QPointF(12, 14.5))
        p.drawLine(QPointF(6.5, 10), QPointF(17.5, 8.5))
        p.drawLine(QPointF(12, 14.5), QPointF(8, 20))
        p.drawLine(QPointF(12, 14.5), QPointF(16.5, 19.5))
    elif kind == "ninja":
        p.drawEllipse(QPointF(12, 12), 7.5, 7.5)
        p.drawLine(QPointF(5, 10.5), QPointF(19, 10.5))
        p.drawLine(QPointF(5, 13.5), QPointF(19, 13.5))
        p.drawEllipse(QPointF(9.5, 12), 0.9, 0.9)
        p.drawEllipse(QPointF(14.5, 12), 0.9, 0.9)
    elif kind == "drama":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawLine(QPointF(8, 8.5), QPointF(10.5, 11))
        p.drawLine(QPointF(10.5, 8.5), QPointF(8, 11))
        p.drawLine(QPointF(13.5, 8.5), QPointF(16, 11))
        p.drawLine(QPointF(16, 8.5), QPointF(13.5, 11))
        p.drawArc(QRectF(8.5, 14.5, 7, 4), 0, 180 * 16)
    elif kind == "cursor":
        path.moveTo(5, 3.5)
        path.lineTo(18.5, 12.5)
        path.lineTo(12.2, 13.8)
        path.lineTo(9.2, 20)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "roulette":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawLine(QPointF(12, 4), QPointF(12, 20))
        p.drawLine(QPointF(4, 12), QPointF(20, 12))
        p.drawEllipse(QPointF(12, 12), 2.2, 2.2)
    elif kind == "bughunt":
        p.drawEllipse(QPointF(12, 13), 4.8, 5.2)
        p.drawLine(QPointF(7.5, 9), QPointF(4, 6))
        p.drawLine(QPointF(16.5, 9), QPointF(20, 6))
        p.drawLine(QPointF(7.5, 15), QPointF(4, 18))
        p.drawLine(QPointF(16.5, 15), QPointF(20, 18))
    elif kind == "slingshot":
        p.drawLine(QPointF(12, 20.5), QPointF(12, 13))
        p.drawLine(QPointF(12, 13), QPointF(6, 5))
        p.drawLine(QPointF(12, 13), QPointF(18, 5))
        p.drawEllipse(QPointF(12, 8), 2.1, 2.1)
    elif kind == "arcade":
        for row in range(2):
            for col_i in range(3):
                p.drawRoundedRect(QRectF(3.5 + col_i * 6, 3.5 + row * 4.5, 4.5, 3), 0.8, 0.8)
        p.drawEllipse(QPointF(13.5, 14.5), 1.4, 1.4)
        p.drawRoundedRect(QRectF(7, 19.5, 10, 2), 1, 1)
    elif kind == "duo":
        p.drawEllipse(QPointF(8.5, 9.5), 3.3, 3.3)
        p.drawEllipse(QPointF(15.5, 9.5), 3.3, 3.3)
        p.drawArc(QRectF(3.5, 14, 10, 7), 0, 180 * 16)
        p.drawArc(QRectF(10.5, 14, 10, 7), 0, 180 * 16)
    elif kind == "settings":
        p.drawEllipse(QPointF(12, 12), 3.2, 3.2)
        p.drawEllipse(QPointF(12, 12), 7.2, 7.2)
        for dx, dy in ((0, -9.5), (0, 9.5), (-9.5, 0), (9.5, 0)):
            p.drawLine(QPointF(12 + dx * 0.78, 12 + dy * 0.78), QPointF(12 + dx, 12 + dy))
    elif kind == "qr":
        p.drawRoundedRect(QRectF(3.5, 3.5, 6.5, 6.5), 1, 1)
        p.drawRoundedRect(QRectF(14, 3.5, 6.5, 6.5), 1, 1)
        p.drawRoundedRect(QRectF(3.5, 14, 6.5, 6.5), 1, 1)
        p.drawRect(QRectF(14.5, 14.5, 2.5, 2.5))
        p.drawRect(QRectF(18, 18, 2.5, 2.5))
    elif kind == "sync":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 30 * 16, 130 * 16)
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 210 * 16, 130 * 16)
        p.drawLine(QPointF(18.5, 7.5), QPointF(19.5, 11.5))
        p.drawLine(QPointF(5.5, 16.5), QPointF(4.5, 12.5))
    elif kind == "pull":
        p.drawLine(QPointF(12, 4), QPointF(12, 16))
        p.drawLine(QPointF(7.5, 11.5), QPointF(12, 16))
        p.drawLine(QPointF(16.5, 11.5), QPointF(12, 16))
        p.drawLine(QPointF(5, 20), QPointF(19, 20))
    elif kind == "push":
        p.drawLine(QPointF(12, 16), QPointF(12, 4))
        p.drawLine(QPointF(7.5, 8.5), QPointF(12, 4))
        p.drawLine(QPointF(16.5, 8.5), QPointF(12, 4))
        p.drawLine(QPointF(5, 20), QPointF(19, 20))
    elif kind in ("backup", "save"):
        p.drawRoundedRect(QRectF(4.5, 4, 15, 16), 2, 2)
        p.drawRect(QRectF(8, 4, 8, 5))
        p.drawRect(QRectF(7.5, 13, 9, 7))
    elif kind == "restore":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 35 * 16, 290 * 16)
        p.drawLine(QPointF(5, 5), QPointF(5, 10))
        p.drawLine(QPointF(5, 10), QPointF(10, 10))
    elif kind == "theme":
        p.drawEllipse(QPointF(12, 12), 7.5, 7.5)
        p.drawLine(QPointF(12, 4.5), QPointF(12, 19.5))
    elif kind == "power":
        p.drawArc(QRectF(5, 6, 14, 14), 135 * 16, 270 * 16)
        p.drawLine(QPointF(12, 3.5), QPointF(12, 11.5))
    elif kind == "close":
        p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
        p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))
    elif kind == "pause":
        p.drawLine(QPointF(9, 6), QPointF(9, 18))
        p.drawLine(QPointF(15, 6), QPointF(15, 18))
    elif kind == "shield":
        path.moveTo(12, 3.5)
        path.lineTo(19, 6.5)
        path.lineTo(19, 12.5)
        path.cubicTo(19, 16.5, 15.5, 19.2, 12, 20.8)
        path.cubicTo(8.5, 19.2, 5, 16.5, 5, 12.5)
        path.lineTo(5, 6.5)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "backpack":
        p.drawRoundedRect(QRectF(5, 7, 14, 13.5), 3, 3)
        p.drawArc(QRectF(8.5, 3, 7, 6), 0, 180 * 16)
        p.drawRoundedRect(QRectF(8, 12.5, 8, 5), 1.5, 1.5)
        p.drawLine(QPointF(5, 10.5), QPointF(19, 10.5))
    elif kind == "news":
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2, 2)
        p.drawRect(QRectF(6, 7.5, 5.5, 4.5))
        p.drawLine(QPointF(13.5, 8), QPointF(18, 8))
        p.drawLine(QPointF(13.5, 11.5), QPointF(18, 11.5))
        p.drawLine(QPointF(6, 15), QPointF(18, 15))
        p.drawLine(QPointF(6, 17.5), QPointF(14.5, 17.5))
    elif kind == "weather":
        p.drawEllipse(QPointF(9, 9), 3.3, 3.3)
        p.drawRoundedRect(QRectF(8, 12, 12, 6), 3, 3)
        p.drawLine(QPointF(9, 3.5), QPointF(9, 5))
        p.drawLine(QPointF(3.5, 9), QPointF(5, 9))
        p.drawLine(QPointF(11, 20), QPointF(10, 21.5))
        p.drawLine(QPointF(15, 20), QPointF(14, 21.5))
    elif kind == "markets":
        p.drawLine(QPointF(4, 19.5), QPointF(20, 19.5))
        p.drawLine(QPointF(4, 5), QPointF(4, 19.5))
        p.drawLine(QPointF(6, 15.5), QPointF(10.5, 11))
        p.drawLine(QPointF(10.5, 11), QPointF(14, 13.5))
        p.drawLine(QPointF(14, 13.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(16.5, 6.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(19.5, 6.5), QPointF(19.5, 9.5))
    elif kind == "health":
        p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2.5, 2.5)
        p.drawLine(QPointF(5.5, 12), QPointF(9, 12))
        p.drawLine(QPointF(9, 12), QPointF(11, 8))
        p.drawLine(QPointF(11, 8), QPointF(13.5, 16))
        p.drawLine(QPointF(13.5, 16), QPointF(15.5, 12))
        p.drawLine(QPointF(15.5, 12), QPointF(18.5, 12))
    elif kind == "terminal":
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2.2, 2.2)
        p.drawLine(QPointF(7, 9.5), QPointF(10.5, 12))
        p.drawLine(QPointF(10.5, 12), QPointF(7, 14.5))
        p.drawLine(QPointF(12.5, 14.5), QPointF(17, 14.5))
    elif kind == "shop":
        p.drawRoundedRect(QRectF(5, 8.5, 14, 11.5), 2, 2)
        p.drawArc(QRectF(8.5, 4, 7, 6.5), 0, 180 * 16)
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif kind == "coin":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        p.drawEllipse(QPointF(12, 12), 5.2, 5.2)
        p.drawLine(QPointF(12, 8.8), QPointF(12, 15.2))
    elif kind == "laser":
        p.drawEllipse(QPointF(12, 12), 3.2, 3.2)
        for dx, dy in ((0, -8.5), (0, 8.5), (-8.5, 0), (8.5, 0), (6, -6), (-6, 6), (-6, -6), (6, 6)):
            p.drawLine(QPointF(12 + dx * 0.62, 12 + dy * 0.62), QPointF(12 + dx, 12 + dy))
    elif kind == "musicbox":
        p.drawRoundedRect(QRectF(4, 7, 16, 12), 2.2, 2.2)
        p.drawLine(QPointF(10, 15), QPointF(10, 10))
        p.drawLine(QPointF(10, 10), QPointF(15, 9))
        p.drawLine(QPointF(15, 9), QPointF(15, 14))
        p.drawEllipse(QPointF(8.8, 15.2), 1.3, 1.3)
        p.drawEllipse(QPointF(13.8, 14.2), 1.3, 1.3)
    elif kind == "treat":
        p.drawRoundedRect(QRectF(6, 9, 12, 6), 3, 3)
        p.drawEllipse(QPointF(6.5, 9), 2.2, 2.2)
        p.drawEllipse(QPointF(6.5, 15), 2.2, 2.2)
        p.drawEllipse(QPointF(17.5, 9), 2.2, 2.2)
        p.drawEllipse(QPointF(17.5, 15), 2.2, 2.2)
    elif kind == "report":
        p.drawRoundedRect(QRectF(5, 3.5, 14, 17), 2, 2)
        p.drawLine(QPointF(8, 8), QPointF(16, 8))
        p.drawLine(QPointF(8, 12), QPointF(16, 12))
        p.drawLine(QPointF(8, 16), QPointF(13, 16))
    elif kind == "lock_item":
        p.drawRoundedRect(QRectF(6, 11, 12, 8.5), 2, 2)
        p.drawArc(QRectF(8.5, 5, 7, 8), 0, 180 * 16)
        p.drawEllipse(QPointF(12, 15.2), 1.1, 1.1)
    elif kind == "debug":
        p.drawEllipse(QPointF(10.5, 10.5), 6.2, 6.2)
        p.drawLine(QPointF(15.2, 15.2), QPointF(20.5, 20.5))
        p.drawLine(QPointF(7.2, 10.5), QPointF(9.2, 10.5))
        p.drawLine(QPointF(9.2, 10.5), QPointF(10.5, 8.0))
        p.drawLine(QPointF(10.5, 8.0), QPointF(11.8, 13.0))
        p.drawLine(QPointF(11.8, 13.0), QPointF(13.5, 10.5))
    else:
        p.drawEllipse(QPointF(12, 12), 7, 7)
        p.drawLine(QPointF(12, 8), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(15, 14))
