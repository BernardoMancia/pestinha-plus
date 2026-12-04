from __future__ import annotations

import math
import random
import time
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from ..body.desenho_rosto import PADRAO, draw_face
from ..core.emotion import EYE_SHAPES


class StandbyScreenWindow(QWidget):
    closed = Signal()
    action_triggered = Signal(str)

    def __init__(self, pet_name: str, aparencia=PADRAO, initial_quote: str = "", status_line: str = ""):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.pet_name = pet_name
        self.aparencia = aparencia
        self.quote = initial_quote or f"{pet_name} está de plantão no Modo Descanso!"
        self.status_line = status_line
        self.emotion = "observando"
        self._pet_x = 0.5
        self._pet_vx = 0.085
        self._dance_until = 0.0
        self._drama_until = 0.0
        self._caress_until = 0.0
        self._particles: list[list] = []
        self._t0 = time.monotonic()

        bar = QWidget(self)
        bar.setStyleSheet("background: rgba(15, 22, 18, 195); border-radius: 16px;")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(10)
        for label, key in [
            ("Carinho", "caress"),
            ("Piada", "joke"),
            ("Dançar", "dance"),
            ("Roleta", "roulette"),
            ("Sair (ESC)", "exit"),
        ]:
            btn = QPushButton(label, bar)
            btn.setStyleSheet(
                "QPushButton { background: #1e2d24; color: #e8f5ec; border: 1px solid #3c5c49; "
                "border-radius: 10px; padding: 8px 16px; font-weight: 600; }"
                "QPushButton:hover { background: #2d4436; }"
            )
            btn.clicked.connect(lambda _=False, k=key: self._handle_btn(k))
            lay.addWidget(btn)
        self._bar = bar

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_quote(self, text: str):
        self.quote = str(text or "")
        self.update()

    def set_status(self, text: str):
        self.status_line = str(text or "")
        self.update()

    def _emit_particles(self, kind: str = "hearts", count: int = 10):
        col = QColor("#ff6b9d" if kind == "hearts" else "#ffd54f" if kind == "stars" else "#00e5ff")
        w, h = max(400, self.width()), max(300, self.height())
        cx, cy = w * self._pet_x, h * 0.56
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(40, 140)
            self._particles.append([cx, cy, math.cos(ang) * spd, -abs(math.sin(ang) * spd) - 30, 0.0, 1.3, col])
        self._particles = self._particles[-40:]

    def _handle_btn(self, key: str):
        now = time.monotonic()
        if key == "exit":
            self.close()
            return
        if key == "caress":
            self._caress_until = now + 2.5
            self.emotion = "feliz"
            self._emit_particles("hearts", 12)
        elif key == "dance":
            self._dance_until = now + 5.0
            self.emotion = "feliz"
            self._emit_particles("stars", 14)
        elif key == "roulette":
            self._dance_until = now + 3.0
            self._emit_particles("stars", 12)
        self.action_triggered.emit(key)

    def _tick(self):
        dt = 0.033
        self._pet_x += self._pet_vx * dt
        if self._pet_x < 0.16:
            self._pet_x = 0.16
            self._pet_vx = abs(self._pet_vx)
        elif self._pet_x > 0.84:
            self._pet_x = 0.84
            self._pet_vx = -abs(self._pet_vx)
        alive = []
        for pt in self._particles:
            pt[0] += pt[2] * dt
            pt[1] += pt[3] * dt
            pt[4] += dt
            if pt[4] < pt[5]:
                alive.append(pt)
        self._particles = alive
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._bar.adjustSize()
        bw, bh = self._bar.width(), self._bar.height()
        self._bar.move((self.width() - bw) // 2, self.height() - bh - 36)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Escape, Qt.Key_Q):
            self.close()

    def closeEvent(self, event):
        self._timer.stop()
        self.closed.emit()
        super().closeEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        now = time.monotonic()

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor("#060a08"))
        grad.setColorAt(1.0, QColor("#0f1a14"))
        p.fillRect(0, 0, w, h, grad)

        accent = self.aparencia.moldura if hasattr(self.aparencia, "moldura") else QColor("#63e56f")
        dt_now = datetime.now()
        p.setPen(QColor("#eef8f1"))
        p.setFont(QFont("Segoe UI", 68, QFont.Bold))
        p.drawText(QRectF(0, h * 0.07, w, 100), Qt.AlignCenter, dt_now.strftime("%H:%M"))

        p.setPen(QColor("#92ad9c"))
        p.setFont(QFont("Segoe UI", 16))
        p.drawText(QRectF(0, h * 0.19, w, 34), Qt.AlignCenter, dt_now.strftime("%d/%m/%Y") + (f" · {self.status_line}" if self.status_line else ""))

        dancing = now < self._dance_until
        dramatic = now < self._drama_until
        caressing = now < self._caress_until
        cx = w * self._pet_x
        bounce = -abs(math.sin(now * 9.0)) * 28.0 if dancing else math.sin(now * 2.4) * 7.0
        cy = h * 0.56 + bounce
        angle = math.sin(now * 10.0) * 14.0 if dancing else (180.0 if dramatic else math.sin(now * 1.8) * 3.0)

        p.save()
        p.translate(cx, cy)
        p.rotate(angle)
        p.scale(2.1, 2.1)
        shape = dict(EYE_SHAPES.get(self.emotion, EYE_SHAPES["observando"]))
        draw_face(p, shape, gaze=(0.0, 0.0), blink=1.0, emotion=self.emotion, carinho=caressing, aparencia=self.aparencia)
        p.restore()

        for x, y, _vx, _vy, age, life, col in self._particles:
            c = QColor(col)
            c.setAlpha(int(255 * max(0.0, 1.0 - age / life)))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), 4.5, 4.5)

        box_w = min(w * 0.72, 860)
        box_x = (w - box_w) / 2.0
        box_y = h * 0.74
        p.setBrush(QColor(18, 28, 22, 210))
        p.setPen(QPen(accent, 1.8))
        p.drawRoundedRect(QRectF(box_x, box_y, box_w, 84), 18, 18)
        p.setPen(QColor("#e8f6ec"))
        p.setFont(QFont("Segoe UI", 14))
        p.drawText(QRectF(box_x + 20, box_y + 10, box_w - 40, 64), Qt.AlignCenter | Qt.TextWordWrap, self.quote)
        p.end()
