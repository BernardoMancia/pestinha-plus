import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen

from .objetos import Thing

STICK = 34


def _fit_font(text: str, rect: QRectF, start_size: int, min_size: int = 7) -> QFont:
    flags = Qt.AlignCenter | Qt.TextWordWrap
    r = rect.toRect()
    size = max(min_size, int(start_size))
    while size > min_size:
        f = QFont("Arial Black", size)
        if QFontMetrics(f).boundingRect(r, flags, text).height() <= r.height():
            return f
        size -= 1
    return QFont("Arial Black", min_size)


class SignThing(Thing):

    def __init__(self, text, style, scale=1.0):
        self.text, self.style, self.scale = text, style, scale
        st_w = {"small": 116, "march": 150, "strike": 132, "end": 150, "sad": 116, "castigo": 190, "free": 176, "meme": 182}
        st_h = {"small": 48, "march": 58, "strike": 54, "end": 54, "sad": 48, "castigo": 86, "free": 68, "meme": 72}
        w = int(st_w.get(style, 150) * scale)
        h = int(st_h.get(style, 58) * scale)
        self.board_w, self.board_h = w, h
        super().__init__(w + 16, h + STICK + 8)
        self.tilt = 0.0
        self.setToolTip("")
        fill, ink = {
            "strike": ("#c9302c", "#ffffff"),
            "end": ("#e8f7ea", "#1f7a36"),
            "sad": ("#d9e8ff", "#1d3a66"),
            "castigo": ("#fff4d6", "#222222"),
            "free": ("#15251e", "#b9f6ca"),
            "meme": ("#24163b", "#ffd54f"),
        }.get(self.style, ("#f7f1df", "#222222"))
        self._stick_pen = QPen(QColor("#6b4a2b"), 5, Qt.SolidLine, Qt.RoundCap)
        self._border_pen = QPen(QColor("#3a2f1f"), 2)
        self._fill_color = QColor(fill)
        self._ink_color = QColor(ink)
        self._board = QRectF(-self.board_w / 2, 0, self.board_w, self.board_h)
        self._area = self._board.adjusted(6, 4, -6, -4)
        start_sz = 13 if self.style == "castigo" else int((10 if self.style == "small" else 12) * self.scale)
        self._font = _fit_font(self.text, self._area, start_sz, min_size=7)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width() / 2
        p.translate(cx, 4)
        p.rotate(self.tilt)
        p.setPen(self._stick_pen)
        p.drawLine(QPointF(0, self.board_h - 4), QPointF(0, self.board_h + STICK))
        p.setPen(self._border_pen)
        p.setBrush(self._fill_color)
        p.drawRoundedRect(self._board, 4, 4)
        p.setPen(self._ink_color)
        p.setFont(self._font)
        p.drawText(self._area, Qt.AlignCenter | Qt.TextWordWrap, self.text)
        p.end()


class FlagThing(Thing):

    def __init__(self, text, scale=1.0):
        self.text, self.scale = text, scale
        self.flag_w, self.flag_h = int(190 * scale), int(110 * scale)
        self.pole = int(self.flag_h + 70 * scale)
        super().__init__(self.flag_w + 30, self.pole + 10)
        self.tilt = 0.0
        self.setToolTip("")
        self._pole_pen = QPen(QColor("#6b4a2b"), max(4, int(5 * self.scale)), Qt.SolidLine, Qt.RoundCap)
        self._border_pen = QPen(QColor("#7a1418"), 2)
        self._fill_color = QColor("#d32f34")
        self._ink_color = QColor("#ffffff")
        self._box = QRectF(18, 12, self.flag_w - 16, self.flag_h - 12)
        self._font = _fit_font(self.text, self._box, max(8, int(13 * self.scale)), min_size=6)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.monotonic()
        x0, y0 = 10, 6
        p.setPen(self._pole_pen)
        p.drawLine(QPointF(x0, y0), QPointF(x0, y0 + self.pole))
        path = QPainterPath()
        steps = 24
        wave = 7 * self.scale
        top = [(x0 + self.flag_w * i / steps,
                y0 + wave * math.sin(now * 5 - i / steps * 6) * (i / steps)) for i in range(steps + 1)]
        path.moveTo(*top[0])
        for x, y in top[1:]:
            path.lineTo(x, y)
        for x, y in reversed(top):
            path.lineTo(x, y + self.flag_h)
        path.closeSubpath()
        p.setPen(self._border_pen)
        p.setBrush(self._fill_color)
        p.drawPath(path)
        p.setPen(self._ink_color)
        p.setFont(self._font)
        p.drawText(self._box, Qt.AlignCenter | Qt.TextWordWrap, self.text)
        p.end()


def criar_cartaz(info):
    if info["bandeira"]:
        return FlagThing(info["texto"], info["escala"])
    return SignThing(info["texto"], info["estilo"], info["escala"])
