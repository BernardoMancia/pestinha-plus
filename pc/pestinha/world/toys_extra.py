from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..body.pet import overlay_flags, set_no_activate
from ..core.physics import Body


class LaserDotWidget(QWidget):
    toggled_off = Signal()

    def __init__(self, x: float = 300.0, y: float = 300.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(36, 36)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.tx = float(x)
        self.ty = float(y)
        self.next_retarget = 0.0
        now = time.monotonic()
        self.spawned_at = now
        self.last_interaction = now
        self._dragging = False
        self.place()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.x_pos - self.width() / 2), int(self.y_pos - self.height() / 2))

    def spawn_at(self, x: float, y: float):
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.tx = float(x)
        self.ty = float(y)
        now = time.monotonic()
        self.spawned_at = now
        self.last_interaction = now
        self.next_retarget = 0.0
        self.place()
        self.show()
        self.update()

    def step(self, dt: float, now: float, bounds: tuple[float, float, float, float], pet_xy: tuple[float, float]) -> bool:
        if not self.isVisible():
            return False
        l, t, r, b = bounds
        caught = False
        if not self._dragging:
            dist_pet = math.hypot(pet_xy[0] - self.x_pos, pet_xy[1] - self.y_pos)
            if dist_pet < 56.0:
                caught = True
            if now >= self.next_retarget or caught:
                margin = 55.0
                self.tx = random.uniform(l + margin, max(l + margin + 10.0, r - margin))
                self.ty = random.uniform(max(t + 80.0, b - 240.0), max(t + 90.0, b - 44.0))
                self.next_retarget = now + random.uniform(1.2, 2.6)
            dx = self.tx - self.x_pos
            dy = self.ty - self.y_pos
            d = math.hypot(dx, dy)
            if d > 3.0:
                spd = min(380.0, max(120.0, d * 2.4))
                self.x_pos += (dx / d) * spd * dt
                self.y_pos += (dy / d) * spd * dt
        self.x_pos = max(l + 24.0, min(r - 24.0, self.x_pos))
        self.y_pos = max(t + 24.0, min(b - 24.0, self.y_pos))
        self.place()
        self.update()
        return caught

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.last_interaction = time.monotonic()
        elif event.button() == Qt.RightButton:
            self.hide()
            self.toggled_off.emit()

    def mouseMoveEvent(self, event):
        if self._dragging:
            pos = event.globalPosition()
            self.x_pos = float(pos.x())
            self.y_pos = float(pos.y())
            self.tx, self.ty = self.x_pos, self.y_pos
            self.last_interaction = time.monotonic()
            self.place()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = False

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2.0, self.height() / 2.0)
        pulse = 0.85 + 0.15 * math.sin(time.monotonic() * 14.0)
        grad = QRadialGradient(c, 16.0 * pulse)
        grad.setColorAt(0.0, QColor(255, 255, 255, 250))
        grad.setColorAt(0.32, QColor(255, 45, 75, 235))
        grad.setColorAt(0.7, QColor(255, 20, 60, 110))
        grad.setColorAt(1.0, QColor(255, 0, 50, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawEllipse(c, 16.0 * pulse, 16.0 * pulse)
        p.end()


class MusicBoxWidget(QWidget):
    clicked = Signal()

    def __init__(self, x: float = 240.0, y: float = 400.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(64, 52)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.playing_until = 0.0
        self.last_interaction = time.monotonic()
        self._grab = None
        self._press_pos = None
        self.place()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.x_pos - self.width() / 2), int(self.y_pos - self.height() / 2))

    def spawn_at(self, x: float, y: float):
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.last_interaction = time.monotonic()
        self.place()
        self.show()
        self.update()

    def mark_playing(self, duration: float = 2.6):
        now = time.monotonic()
        self.playing_until = now + max(1.0, float(duration))
        self.last_interaction = now
        self.update()

    def step(self, now: float):
        if self.isVisible() and now < self.playing_until:
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._grab = self._press_pos - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            pt = event.globalPosition().toPoint() - self._grab
            self.move(pt)
            self.x_pos = pt.x() + self.width() / 2.0
            self.y_pos = pt.y() + self.height() / 2.0
            self.last_interaction = time.monotonic()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press_pos is not None:
            moved = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()
            self._grab = None
            self._press_pos = None
            if moved <= 6:
                self.last_interaction = time.monotonic()
                self.clicked.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.monotonic()
        active = now < self.playing_until
        bob = math.sin(now * 14.0) * 2.0 if active else 0.0
        box = QRectF(8.0, 12.0 + bob, 48.0, 34.0)
        grad = QLinearGradient(box.topLeft(), box.bottomLeft())
        grad.setColorAt(0.0, QColor("#7e57c2" if active else "#5c4d7d"))
        grad.setColorAt(1.0, QColor("#4527a0" if active else "#31264a"))
        p.setBrush(grad)
        p.setPen(QPen(QColor("#ffd54f" if active else "#b39ddb"), 2.0))
        p.drawRoundedRect(box, 8.0, 8.0)
        p.setBrush(QColor("#1e1633"))
        p.setPen(QPen(QColor("#ce93d8"), 1.2))
        p.drawEllipse(QPointF(22.0, 29.0 + bob), 8.0, 8.0)
        p.drawEllipse(QPointF(42.0, 29.0 + bob), 8.0, 8.0)
        p.setPen(QPen(QColor("#69f0ae" if active else "#cfd8dc"), 1.8))
        p.drawArc(QRectF(24.0, 5.0 + bob, 16.0, 12.0), 0, 180 * 16)
        p.end()


class TreatWidget(QWidget):
    eaten = Signal()

    def __init__(self, x: float = 200.0, y: float = 200.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(44, 32)
        self.body = Body(x, y, 18, 12)
        self.last_interaction = time.monotonic()
        self.dragging = False
        self._grab = (0.0, 0.0)
        self._samples = []
        self.place()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.body.x - self.width() / 2), int(self.body.y - self.height() / 2))

    def throw_near(self, x: float, y: float, vx: float = 160.0, vy: float = -260.0):
        self.body.x = float(x)
        self.body.y = float(y)
        self.body.vx = float(vx)
        self.body.vy = float(vy)
        self.body.grounded = False
        self.body.platform = None
        self.last_interaction = time.monotonic()
        self.place()
        self.show()
        self.update()

    def step(self, dt: float, bounds: tuple[float, float, float, float], screens=None):
        if not self.isVisible():
            return
        if not self.dragging:
            self.body.step(dt, bounds, [], screens=screens, allow_step_jump=False)
        self.place()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.globalPosition()
            self.dragging = True
            self._grab = (pos.x() - self.body.x, pos.y() - self.body.y)
            self._samples = [(time.monotonic(), pos.x(), pos.y())]
            self.body.vx = self.body.vy = 0.0
            self.body.grounded = False

    def mouseMoveEvent(self, event):
        if self.dragging:
            pos = event.globalPosition()
            self.body.x = pos.x() - self._grab[0]
            self.body.y = pos.y() - self._grab[1]
            now = time.monotonic()
            self._samples = [s for s in self._samples + [(now, pos.x(), pos.y())] if now - s[0] < 0.12]
            self.place()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            now = time.monotonic()
            fresh = [s for s in self._samples if now - s[0] < 0.12]
            if len(fresh) >= 2:
                t0, x0, y0 = fresh[0]
                t1, x1, y1 = fresh[-1]
                dt = max(t1 - t0, 1e-3)
                self.body.vx = max(-1600.0, min(1600.0, (x1 - x0) / dt))
                self.body.vy = max(-1600.0, min(1600.0, (y1 - y0) / dt))
            self.last_interaction = now
            self._samples = []

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#8d5524"), 1.6))
        p.setBrush(QColor("#f4b860"))
        p.drawRoundedRect(QRectF(10, 9, 24, 14), 5, 5)
        for cx, cy in ((10, 10), (10, 22), (34, 10), (34, 22)):
            p.drawEllipse(QPointF(cx, cy), 5.0, 5.0)
        p.setBrush(QColor("#ffe082"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(18, 15), 2.0, 2.0)
        p.drawEllipse(QPointF(26, 17), 2.0, 2.0)
        p.end()
