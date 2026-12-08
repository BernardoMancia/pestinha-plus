from __future__ import annotations

import os
import time
import webbrowser

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ..body.pet import overlay_flags, set_no_activate
from ..core.news_radar import safe_https_url
from ..core.screens import screen_for_point


class PetSpeechBubble(QWidget):
    action_clicked = Signal(str)

    def __init__(self):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._text = ""
        self._icon = ""
        self._action_url = ""
        self._action_label = ""
        self._border = QColor("#63e56f")
        self._until = 0.0
        self._started = 0.0
        self._duration = 5.0
        self._last_pos: tuple[int, int] | None = None
        self.setFixedSize(290, 74)
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def say(
        self,
        text: str,
        border_color: QColor,
        icon: str = "",
        duration: float = 5.5,
        action_url: str = "",
        action_label: str = "",
    ):
        clean = str(text or "").strip()[:220]
        if not clean:
            return
        self._text = clean
        self._icon = str(icon or "")
        safe_url = ""
        if action_url:
            try:
                safe_url = safe_https_url(action_url)
            except ValueError:
                safe_url = ""
        self._action_url = safe_url
        self._action_label = str(action_label or ("Clique para abrir matéria ↗" if safe_url else ""))
        self.setCursor(Qt.PointingHandCursor if safe_url else Qt.ArrowCursor)
        self._border = QColor(border_color)
        now = time.monotonic()
        self._started = now
        self._duration = max(2.0, float(duration))
        self._until = now + self._duration

        font = QFont("Segoe UI", 9, QFont.Medium)
        fm = QFontMetrics(font)
        display = f"{self._icon} {self._text}".strip()
        rect = fm.boundingRect(0, 0, 276, 190, Qt.TextWordWrap, display)
        extra_h = 20 if self._action_url else 0
        w = max(185, min(325, rect.width() + 36))
        h = max(56 + extra_h, min(155, rect.height() + 32 + extra_h))
        self.setFixedSize(w, h)
        self.show()
        self.update()

    def follow(
        self,
        pet_x: float,
        pet_y: float,
        screens: list[tuple[float, float, float, float]],
        now: float,
        pet_visible: bool = True,
        hidden_behind: bool = False,
    ):
        if not self.isVisible():
            return
        if not pet_visible or hidden_behind or now >= self._until:
            self.hide()
            return
        sc = screen_for_point(pet_x, pet_y, screens) if screens else (0.0, 0.0, 1920.0, 1080.0)
        l, t, r, _b = sc
        bx = int(min(r - self.width() - 8, max(l + 8, pet_x - self.width() / 2.0)))
        by = int(max(t + 8, pet_y - self.height() - 62))
        moved = self._last_pos != (bx, by)
        if moved:
            self._last_pos = (bx, by)
            self.move(bx, by)
        fading = (now - self._started) < 0.22 or (self._until - now) < 0.60
        if fading:
            self.update()

    def mousePressEvent(self, _event):
        url = self._action_url
        self._until = 0.0
        self.hide()
        if url:
            self.action_clicked.emit(url)
            if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
                try:
                    webbrowser.open(url)
                except Exception:
                    pass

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

        p.setBrush(QColor(14, 20, 16, 238))
        p.setPen(QPen(self._border, 1.8))
        p.drawPath(path)

        display = f"{self._icon} {self._text}".strip()
        p.setPen(QColor("#eff8f1"))
        p.setFont(QFont("Segoe UI", 9, QFont.Medium))
        footer_h = 18.0 if self._action_url else 0.0
        p.drawText(QRectF(12.0, 6.0, w - 24.0, body_h - 10.0 - footer_h), Qt.AlignCenter | Qt.TextWordWrap, display)
        if self._action_url:
            p.setPen(QColor("#69f0ae"))
            f_link = QFont("Segoe UI", 8, QFont.Bold)
            f_link.setUnderline(True)
            p.setFont(f_link)
            p.drawText(QRectF(10.0, body_h - 20.0, w - 20.0, 16.0), Qt.AlignCenter, self._action_label)
        p.end()
