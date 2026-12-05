from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ..body.pet import overlay_flags, set_no_activate
from ..core.screens import screen_for_point


class PetSpeechBubble(QWidget):
    def __init__(self):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._text = ""
        self._icon = ""
        self._border = QColor("#63e56f")
        self._until = 0.0
        self._started = 0.0
        self._duration = 5.0
        self.setFixedSize(290, 74)
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def say(self, text: str, border_color: QColor, icon: str = "", duration: float = 5.5):
        clean = str(text or "").strip()[:200]
        if not clean:
            return
        self._text = clean
        self._icon = str(icon or "")
        self._border = QColor(border_color)
        now = time.monotonic()
        self._started = now
        self._duration = max(2.0, float(duration))
        self._until = now + self._duration

        font = QFont("Segoe UI", 9, QFont.Medium)
        fm = QFontMetrics(font)
        display = f"{self._icon} {self._text}".strip()
        rect = fm.boundingRect(0, 0, 268, 180, Qt.TextWordWrap, display)
        w = max(175, min(310, rect.width() + 34))
        h = max(56, min(130, rect.height() + 32))
        self.setFixedSize(w, h)
        self.show()
        self.update()

    def follow(self, pet_x: float, pet_y: float, screens: list[tuple[float, float, float, float]], now: float, pet_visible: bool = True, hidden_behind: bool = False):
        if not self.isVisible():
            return
        if not pet_visible or hidden_behind or now >= self._until:
            self.hide()
            return
        sc = screen_for_point(pet_x, pet_y, screens) if screens else (0.0, 0.0, 1920.0, 1080.0)
        l, t, r, _b = sc
        bx = int(min(r - self.width() - 8, max(l + 8, pet_x - self.width() / 2.0)))
        by = int(max(t + 8, pet_y - self.height() - 62))
        self.move(bx, by)
        self.update()

    def mousePressEvent(self, _event):
        self._until = 0.0
        self.hide()

    def paintEvent(self, _event):
        now = time.monotonic()
        rem = self._until - now
        if rem <= 0.0:
            return
        alpha = min(1.0, rem / 0.55) if rem < 0.55 else min(1.0, (now - self._started) / 0.18)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(max(0.05, min(1.0, alpha)))

        w, h = self.width(), self.height()
        body_h = h - 10
        rect = QRectF(2.0, 2.0, w - 4.0, body_h - 2.0)

        path = QPainterPath()
        path.addRoundedRect(rect, 13.0, 13.0)
        tail = QPolygonF([
            QPointF(w / 2.0 - 7.0, body_h - 1.0),
            QPointF(w / 2.0 + 7.0, body_h - 1.0),
            QPointF(w / 2.0, h - 1.5),
        ])
        path.addPolygon(tail)

        p.setBrush(QColor(14, 20, 16, 236))
        p.setPen(QPen(self._border, 1.8))
        p.drawPath(path)

        display = f"{self._icon} {self._text}".strip()
        p.setPen(QColor("#eff8f1"))
        p.setFont(QFont("Segoe UI", 9, QFont.Medium))
        p.drawText(QRectF(12.0, 6.0, w - 24.0, body_h - 10.0), Qt.AlignCenter | Qt.TextWordWrap, display)
        p.end()
