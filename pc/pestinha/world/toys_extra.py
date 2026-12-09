from __future__ import annotations

from collections import deque
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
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


class YarnBallWidget(QWidget):
    nudged = Signal()

    def __init__(self, x: float = 260.0, y: float = 360.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(62, 62)
        self.body = Body(x, y, 22, 22)
        self.spin = 0.0
        self.color = QColor("#ff6ec7")
        self.trail: deque[tuple[float, float]] = deque(maxlen=16)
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

    def spawn_at(self, x: float, y: float):
        self.color = QColor(random.choice(["#ff6ec7", "#00e5ff", "#ffd54f", "#b388ff", "#69f0ae"]))
        self.body.x = float(x)
        self.body.y = float(y)
        self.body.vx = random.uniform(-140.0, 140.0)
        self.body.vy = -200.0
        self.body.grounded = False
        self.trail.clear()
        self.last_interaction = time.monotonic()
        self.place()
        self.show()
        self.update()

    def step(self, dt: float, bounds: tuple[float, float, float, float], screens=None):
        if not self.isVisible():
            return
        if not self.dragging:
            self.body.step(dt, bounds, [], screens=screens, allow_step_jump=False)
            self.spin += self.body.vx * dt * 0.045
        self.trail.append((self.body.x, self.body.y))
        self.place()
        if abs(self.body.vx) > 6.0 or abs(self.body.vy) > 6.0 or self.dragging:
            self.update()

    def kick(self, vx: float, vy: float = -240.0):
        self.body.vx = max(-900.0, min(900.0, float(vx)))
        self.body.vy = max(-850.0, min(200.0, float(vy)))
        self.body.grounded = False
        self.last_interaction = time.monotonic()
        self.nudged.emit()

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
                self.body.vx = max(-1400.0, min(1400.0, (x1 - x0) / dt))
                self.body.vy = max(-1400.0, min(1400.0, (y1 - y0) / dt))
            self.last_interaction = now
            self._samples = []
            self.nudged.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        p.setPen(QPen(self.color.lighter(120), 2.4, Qt.SolidLine, Qt.RoundCap))
        tail = QPainterPath()
        tail.moveTo(cx + 14.0, cy + 12.0)
        wob = math.sin(time.monotonic() * 6.0) * 5.0
        tail.cubicTo(cx + 22.0, cy + 16.0 + wob, cx + 26.0, cy + 25.0 - wob, cx + 29.0, cy + 22.0)
        p.drawPath(tail)
        p.translate(cx, cy)
        p.rotate(math.degrees(self.spin))
        grad = QRadialGradient(QPointF(-5.0, -5.0), 24.0)
        grad.setColorAt(0.0, self.color.lighter(135))
        grad.setColorAt(0.7, self.color)
        grad.setColorAt(1.0, self.color.darker(150))
        p.setPen(QPen(self.color.darker(160), 1.6))
        p.setBrush(grad)
        p.drawEllipse(QPointF(0.0, 0.0), 20.0, 20.0)
        p.setPen(QPen(self.color.lighter(150), 1.5))
        for ang in (-35, 10, 58, 105):
            p.save()
            p.rotate(ang)
            p.drawArc(QRectF(-16.0, -9.0, 32.0, 18.0), 15 * 16, 150 * 16)
            p.restore()
        p.end()


class BubbleWandWidget(QWidget):
    bubble_popped = Signal(int)

    def __init__(self, x: float = 340.0, y: float = 300.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(260, 240)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.bubbles: list[dict] = []
        self.popped_count = 0
        self.last_interaction = time.monotonic()
        self._next_spawn = 0.0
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
        self.bubbles = []
        self.last_interaction = time.monotonic()
        self._next_spawn = 0.0
        for _ in range(5):
            self._add_bubble()
        self.place()
        self.show()
        self.update()

    def _add_bubble(self):
        if len(self.bubbles) >= 14:
            return
        self.bubbles.append({
            "x": random.uniform(70.0, 190.0),
            "y": random.uniform(165.0, 210.0),
            "r": random.uniform(11.0, 22.0),
            "vy": random.uniform(-34.0, -18.0),
            "phase": random.uniform(0.0, 6.28),
            "hue": random.choice(["#80d8ff", "#ff80ab", "#b9f6ca", "#ea80fc", "#ffe57f"]),
        })

    def blow_burst(self, count: int = 5):
        for _ in range(max(1, int(count))):
            self._add_bubble()
        self.last_interaction = time.monotonic()
        self.update()

    def step(self, dt: float, now: float, pet_xy: tuple[float, float] | None = None) -> int:
        if not self.isVisible():
            return 0
        if now >= self._next_spawn:
            self._add_bubble()
            self._next_spawn = now + 0.9
        popped_now = 0
        alive: list[dict] = []
        wx = self.x()
        wy = self.y()
        for b in self.bubbles:
            b["y"] += b["vy"] * dt
            b["x"] += math.sin(now * 2.6 + b["phase"]) * 18.0 * dt
            if pet_xy is not None:
                gx = wx + b["x"]
                gy = wy + b["y"]
                if math.hypot(gx - pet_xy[0], gy - pet_xy[1]) < (b["r"] + 36.0):
                    popped_now += 1
                    continue
            if b["y"] + b["r"] > 8.0:
                alive.append(b)
        self.bubbles = alive
        if popped_now > 0:
            self.popped_count += popped_now
            self.last_interaction = now
            self.bubble_popped.emit(popped_now)
        self.update()
        return popped_now

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pt = event.position()
        hit = False
        kept = []
        for b in self.bubbles:
            if not hit and math.hypot(pt.x() - b["x"], pt.y() - b["y"]) <= b["r"] + 6.0:
                hit = True
                continue
            kept.append(b)
        if hit:
            self.bubbles = kept
            self.popped_count += 1
            self.last_interaction = time.monotonic()
            self.bubble_popped.emit(1)
        else:
            self.blow_burst(3)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#ba68c8"), 4.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(130.0, 232.0), QPointF(130.0, 204.0))
        p.setBrush(QColor(186, 104, 200, 60))
        p.setPen(QPen(QColor("#e1bee7"), 2.4))
        p.drawEllipse(QPointF(130.0, 194.0), 12.0, 10.0)
        for b in self.bubbles:
            c = QColor(b["hue"])
            c.setAlpha(72)
            p.setBrush(c)
            edge = QColor(b["hue"])
            edge.setAlpha(210)
            p.setPen(QPen(edge, 1.6))
            p.drawEllipse(QPointF(b["x"], b["y"]), b["r"], b["r"])
            p.setBrush(QColor(255, 255, 255, 190))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(b["x"] - b["r"] * 0.32, b["y"] - b["r"] * 0.32), max(2.0, b["r"] * 0.22), max(2.0, b["r"] * 0.16))
        p.end()


class PaperPlaneWidget(QWidget):
    swooped = Signal()

    def __init__(self, x: float = 300.0, y: float = 200.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(64, 48)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.vx = 240.0
        self.vy = -40.0
        self.last_interaction = time.monotonic()
        self._dragging = False
        self._samples = []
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
        self.vx = random.choice([-280.0, 280.0])
        self.vy = -90.0
        self.last_interaction = time.monotonic()
        self.place()
        self.show()
        self.update()

    def launch(self, vx: float, vy: float = -120.0):
        self.vx = max(-520.0, min(520.0, float(vx)))
        self.vy = max(-360.0, min(260.0, float(vy)))
        self.last_interaction = time.monotonic()
        self.swooped.emit()

    def step(self, dt: float, now: float, bounds: tuple[float, float, float, float]):
        if not self.isVisible():
            return
        l, t, r, b = bounds
        if not self._dragging:
            lift = -math.sin(now * 2.8) * 110.0
            self.vy += (55.0 + lift) * dt
            self.vy = max(-220.0, min(220.0, self.vy))
            self.x_pos += self.vx * dt
            self.y_pos += self.vy * dt
            if self.x_pos < l + 34.0:
                self.x_pos = l + 34.0
                self.vx = abs(self.vx) * 0.96 + 40.0
            elif self.x_pos > r - 34.0:
                self.x_pos = r - 34.0
                self.vx = -(abs(self.vx) * 0.96 + 40.0)
            if self.y_pos < t + 32.0:
                self.y_pos = t + 32.0
                self.vy = abs(self.vy) * 0.7
            elif self.y_pos > b - 42.0:
                self.y_pos = b - 42.0
                self.vy = -170.0
        self.place()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            pos = event.globalPosition()
            self._samples = [(time.monotonic(), pos.x(), pos.y())]
            self.last_interaction = time.monotonic()

    def mouseMoveEvent(self, event):
        if self._dragging:
            pos = event.globalPosition()
            self.x_pos = float(pos.x())
            self.y_pos = float(pos.y())
            now = time.monotonic()
            self._samples = [s for s in self._samples + [(now, pos.x(), pos.y())] if now - s[0] < 0.14]
            self.place()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            now = time.monotonic()
            fresh = [s for s in self._samples if now - s[0] < 0.14]
            if len(fresh) >= 2:
                t0, x0, y0 = fresh[0]
                t1, x1, y1 = fresh[-1]
                dt = max(t1 - t0, 1e-3)
                self.launch((x1 - x0) / dt * 0.65, (y1 - y0) / dt * 0.65)
            self._samples = []

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2.0, self.height() / 2.0)
        ang = math.degrees(math.atan2(self.vy, self.vx if abs(self.vx) > 1.0 else 1.0))
        p.rotate(ang)
        poly = QPolygonF([QPointF(24, 0), QPointF(-20, -14), QPointF(-10, 0), QPointF(-20, 14)])
        p.setBrush(QColor("#f5f9ff"))
        p.setPen(QPen(QColor("#64b5f6"), 1.8))
        p.drawPolygon(poly)
        p.setPen(QPen(QColor("#90caf9"), 1.4))
        p.drawLine(QPointF(24, 0), QPointF(-10, 0))
        p.end()


class RubberDuckWidget(QWidget):
    quacked = Signal()

    def __init__(self, x: float = 280.0, y: float = 380.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(56, 52)
        self.body = Body(x, y, 20, 20)
        self.squish_until = 0.0
        self.last_interaction = time.monotonic()
        self.dragging = False
        self._grab = (0.0, 0.0)
        self._press_pos = None
        self.place()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.body.x - self.width() / 2), int(self.body.y - self.height() / 2))

    def spawn_at(self, x: float, y: float):
        self.body.x = float(x)
        self.body.y = float(y)
        self.body.vx = random.uniform(-60.0, 60.0)
        self.body.vy = -170.0
        self.body.grounded = False
        self.last_interaction = time.monotonic()
        self.place()
        self.show()
        self.update()

    def squeeze(self):
        now = time.monotonic()
        self.squish_until = now + 0.35
        self.body.vy = min(self.body.vy, -190.0)
        self.body.grounded = False
        self.last_interaction = now
        self.quacked.emit()
        self.update()

    def step(self, dt: float, now: float, bounds: tuple[float, float, float, float], screens=None):
        if not self.isVisible():
            return
        if not self.dragging:
            self.body.step(dt, bounds, [], screens=screens, allow_step_jump=False)
        self.place()
        if now < self.squish_until:
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.globalPosition()
            self._press_pos = pos.toPoint()
            self.dragging = True
            self._grab = (pos.x() - self.body.x, pos.y() - self.body.y)
            self.body.vx = self.body.vy = 0.0

    def mouseMoveEvent(self, event):
        if self.dragging:
            pos = event.globalPosition()
            self.body.x = pos.x() - self._grab[0]
            self.body.y = pos.y() - self._grab[1]
            self.place()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            moved = (event.globalPosition().toPoint() - self._press_pos).manhattanLength() if self._press_pos else 99
            self._press_pos = None
            if moved <= 7:
                self.squeeze()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        squish = time.monotonic() < self.squish_until
        p.translate(self.width() / 2.0, self.height() / 2.0 + (3.0 if squish else 0.0))
        if squish:
            p.scale(1.16, 0.84)
        p.setPen(QPen(QColor("#c79100"), 1.6))
        p.setBrush(QColor("#ffd54f"))
        p.drawEllipse(QRectF(-18, -2, 34, 22))
        p.drawEllipse(QPointF(8, -10), 11.0, 10.0)
        p.setBrush(QColor("#ff7043"))
        p.drawPolygon(QPolygonF([QPointF(17, -12), QPointF(26, -8), QPointF(17, -4)]))
        p.setBrush(QColor("#1e272e"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(11, -12), 2.3, 2.3)
        p.setBrush(QColor("#ffe082"))
        p.drawEllipse(QRectF(-11, 3, 16, 9))
        p.end()


class DiscoBallWidget(QWidget):
    clicked = Signal()

    def __init__(self, x: float = 400.0, y: float = 110.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(160, 160)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.last_interaction = time.monotonic()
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

    def step(self, now: float):
        if self.isVisible():
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.last_interaction = time.monotonic()
            self.clicked.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.monotonic()
        cx, cy = self.width() / 2.0, self.height() / 2.0
        p.setPen(QPen(QColor("#cfd8dc"), 2.0))
        p.drawLine(QPointF(cx, 0.0), QPointF(cx, cy - 24.0))
        ray_colors = ("#00e5ff", "#ff4081", "#ffd740", "#69f0ae", "#b388ff", "#ff6e40")
        for idx, col in enumerate(ray_colors):
            ang = now * 1.9 + idx * (math.pi / 3.0)
            c = QColor(col)
            c.setAlpha(90)
            p.setPen(QPen(c, 5.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx, cy), QPointF(cx + math.cos(ang) * 74.0, cy + math.sin(ang) * 74.0))
        grad = QRadialGradient(QPointF(cx - 6.0, cy - 6.0), 28.0)
        grad.setColorAt(0.0, QColor("#ffffff"))
        grad.setColorAt(0.55, QColor("#b0bec5"))
        grad.setColorAt(1.0, QColor("#455a64"))
        p.setPen(QPen(QColor("#eceff1"), 1.6))
        p.setBrush(grad)
        p.drawEllipse(QPointF(cx, cy), 24.0, 24.0)
        p.setPen(QPen(QColor("#263238"), 1.0))
        for dy in (-12, 0, 12):
            p.drawLine(QPointF(cx - 21.0, cy + dy), QPointF(cx + 21.0, cy + dy))
        phase = (now * 24.0) % 12.0
        for dx in (-18, -6, 6, 18):
            x = cx + dx + (phase - 6.0) * 0.5
            p.drawLine(QPointF(x, cy - 21.0), QPointF(x, cy + 21.0))
        p.end()


class SketchpadWidget(QWidget):
    doodle_changed = Signal()

    def __init__(self, x: float = 360.0, y: float = 320.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(196, 166)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.title = "Lousa do Pet"
        self.strokes: list[tuple[str, list[tuple[float, float]]]] = []
        self.pixel_grid: list[list[str]] = []
        self.primitives: list[dict] = []
        self._drawing = False
        self._cur_stroke: list[tuple[float, float]] = []
        self.last_interaction = time.monotonic()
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

    def set_art(self, *, title: str = "Arte do Pet", pixel_grid: list[list[str]] | None = None, primitives: list[dict] | None = None):
        self.title = str(title or "Arte do Pet")[:28]
        self.pixel_grid = list(pixel_grid or [])
        self.primitives = list(primitives or [])
        self.strokes = []
        self.last_interaction = time.monotonic()
        self.show()
        self.update()
        self.doodle_changed.emit()

    def clear_art(self):
        self.strokes = []
        self.pixel_grid = []
        self.primitives = []
        self.last_interaction = time.monotonic()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.clear_art()
            return
        if event.button() == Qt.LeftButton:
            pt = event.position()
            self._drawing = True
            self._cur_stroke = [(pt.x(), pt.y())]
            col = random.choice(["#69f0ae", "#00e5ff", "#ffd54f", "#ff80ab", "#ffffff"])
            self.strokes.append((col, self._cur_stroke))
            self.last_interaction = time.monotonic()
            self.update()

    def mouseMoveEvent(self, event):
        if self._drawing:
            pt = event.position()
            self._cur_stroke.append((pt.x(), pt.y()))
            self.last_interaction = time.monotonic()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._drawing:
            self._drawing = False
            self.doodle_changed.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        board = QRectF(4.0, 4.0, self.width() - 8.0, self.height() - 8.0)
        p.setBrush(QColor(18, 26, 22, 240))
        p.setPen(QPen(QColor("#69f0ae"), 2.0))
        p.drawRoundedRect(board, 12.0, 12.0)
        p.setPen(QColor("#b9f6ca"))
        p.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p.drawText(QRectF(10.0, 8.0, self.width() - 20.0, 18.0), Qt.AlignCenter, self.title)
        canvas = QRectF(14.0, 28.0, self.width() - 28.0, self.height() - 40.0)
        p.setBrush(QColor("#101714"))
        p.setPen(QPen(QColor("#2c4a38"), 1.0))
        p.drawRoundedRect(canvas, 6.0, 6.0)
        if self.pixel_grid:
            rows = len(self.pixel_grid)
            cols = max((len(r) for r in self.pixel_grid), default=1)
            cell = min(canvas.width() / max(1, cols), canvas.height() / max(1, rows))
            ox = canvas.x() + (canvas.width() - cell * cols) / 2.0
            oy = canvas.y() + (canvas.height() - cell * rows) / 2.0
            p.setPen(Qt.NoPen)
            for ry, row in enumerate(self.pixel_grid):
                for cx, hex_c in enumerate(row):
                    if not hex_c or hex_c in (".", " ", "none"):
                        continue
                    p.setBrush(QColor(hex_c))
                    p.drawRect(QRectF(ox + cx * cell, oy + ry * cell, cell + 0.5, cell + 0.5))
        for prim in self.primitives:
            if not isinstance(prim, dict):
                continue
            kind = str(prim.get("kind", ""))
            col = QColor(str(prim.get("color", "#69f0ae")))
            p.setPen(QPen(col, float(prim.get("width", 2.0))))
            p.setBrush(col if prim.get("fill", False) else Qt.NoBrush)
            if kind == "circle":
                rx = canvas.x() + float(prim.get("x", 0.5)) * canvas.width()
                ry = canvas.y() + float(prim.get("y", 0.5)) * canvas.height()
                rad = float(prim.get("r", 0.15)) * min(canvas.width(), canvas.height())
                p.drawEllipse(QPointF(rx, ry), rad, rad)
            elif kind == "rect":
                rx = canvas.x() + float(prim.get("x", 0.2)) * canvas.width()
                ry = canvas.y() + float(prim.get("y", 0.2)) * canvas.height()
                rw = float(prim.get("w", 0.3)) * canvas.width()
                rh = float(prim.get("h", 0.3)) * canvas.height()
                p.drawRect(QRectF(rx, ry, rw, rh))
            elif kind == "line":
                x1 = canvas.x() + float(prim.get("x1", 0.1)) * canvas.width()
                y1 = canvas.y() + float(prim.get("y1", 0.1)) * canvas.height()
                x2 = canvas.x() + float(prim.get("x2", 0.9)) * canvas.width()
                y2 = canvas.y() + float(prim.get("y2", 0.9)) * canvas.height()
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        for col_hex, pts in self.strokes:
            if len(pts) < 2:
                continue
            p.setPen(QPen(QColor(col_hex), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path = QPainterPath()
            path.moveTo(pts[0][0], pts[0][1])
            for x, y in pts[1:]:
                path.lineTo(x, y)
            p.drawPath(path)
        p.end()


class TrampolineWidget(QWidget):
    bounced = Signal()

    def __init__(self, x: float = 340.0, y: float = 420.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(124, 42)
        self.x_pos = float(x)
        self.y_pos = float(y)
        self.flex_until = 0.0
        self.last_interaction = time.monotonic()
        self._grab = None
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

    def trigger_bounce(self):
        now = time.monotonic()
        self.flex_until = now + 0.32
        self.last_interaction = now
        self.bounced.emit()
        self.update()

    def step(self, now: float):
        if self.isVisible() and now < self.flex_until:
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._grab = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.last_interaction = time.monotonic()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            pt = event.globalPosition().toPoint() - self._grab
            self.move(pt)
            self.x_pos = pt.x() + self.width() / 2.0
            self.y_pos = pt.y() + self.height() / 2.0

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._grab = None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.monotonic()
        dip = 8.0 * math.sin(max(0.0, self.flex_until - now) * 18.0) if now < self.flex_until else 0.0
        p.setPen(QPen(QColor("#90a4ae"), 3.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(18, 18), QPointF(12, 38))
        p.drawLine(QPointF(106, 18), QPointF(112, 38))
        p.drawLine(QPointF(62, 22), QPointF(62, 38))
        path = QPainterPath()
        path.moveTo(10, 16)
        path.quadTo(62, 16 + dip, 114, 16)
        p.setPen(QPen(QColor("#00e5ff"), 6.0, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor("#ff4081"), 2.2))
        p.drawEllipse(QRectF(10, 10 + dip * 0.25, 104, 12))
        p.end()


MAGIC_DICE_PROMPTS = (
    "1: Mande um meme inédito agora!",
    "2: Hora de beber um copo de água!",
    "3: Componha uma música animada!",
    "4: Dê um mortal no ar!",
    "5: Conte uma curiosidade ou segredo sussurrando!",
    "6: Vitória crítica! Chuva de fogos e estrelas!",
)


class MagicDiceWidget(QWidget):
    rolled = Signal(int, str)

    def __init__(self, x: float = 300.0, y: float = 360.0):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(50, 50)
        self.body = Body(x, y, 20, 20)
        self.face = 6
        self.rolling_until = 0.0
        self.last_interaction = time.monotonic()
        self.dragging = False
        self._grab = (0.0, 0.0)
        self._press_pos = None
        self.place()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.body.x - self.width() / 2), int(self.body.y - self.height() / 2))

    def spawn_at(self, x: float, y: float):
        self.body.x = float(x)
        self.body.y = float(y)
        self.roll()
        self.place()
        self.show()

    def roll(self) -> tuple[int, str]:
        now = time.monotonic()
        self.face = random.randint(1, 6)
        self.rolling_until = now + 0.55
        self.body.vx = random.uniform(-220.0, 220.0)
        self.body.vy = -260.0
        self.body.grounded = False
        self.last_interaction = now
        prompt = MAGIC_DICE_PROMPTS[self.face - 1]
        self.rolled.emit(self.face, prompt)
        self.update()
        return self.face, prompt

    def step(self, dt: float, now: float, bounds: tuple[float, float, float, float], screens=None):
        if not self.isVisible():
            return
        if not self.dragging:
            self.body.step(dt, bounds, [], screens=screens, allow_step_jump=False)
        self.place()
        if now < self.rolling_until:
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.globalPosition()
            self._press_pos = pos.toPoint()
            self.dragging = True
            self._grab = (pos.x() - self.body.x, pos.y() - self.body.y)

    def mouseMoveEvent(self, event):
        if self.dragging:
            pos = event.globalPosition()
            self.body.x = pos.x() - self._grab[0]
            self.body.y = pos.y() - self._grab[1]
            self.place()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            self.roll()
            self._press_pos = None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.monotonic()
        p.translate(self.width() / 2.0, self.height() / 2.0)
        if now < self.rolling_until:
            p.rotate((self.rolling_until - now) * 720.0)
        grad = QLinearGradient(QPointF(-18, -18), QPointF(18, 18))
        grad.setColorAt(0.0, QColor("#7c4dff"))
        grad.setColorAt(1.0, QColor("#311b92"))
        p.setBrush(grad)
        p.setPen(QPen(QColor("#00e5ff"), 2.0))
        p.drawRoundedRect(QRectF(-18, -18, 36, 36), 8.0, 8.0)
        p.setBrush(QColor("#ffffff"))
        p.setPen(Qt.NoPen)
        pips = {
            1: [(0, 0)],
            2: [(-8, -8), (8, 8)],
            3: [(-8, -8), (0, 0), (8, 8)],
            4: [(-8, -8), (8, -8), (-8, 8), (8, 8)],
            5: [(-8, -8), (8, -8), (0, 0), (-8, 8), (8, 8)],
            6: [(-8, -9), (8, -9), (-8, 0), (8, 0), (-8, 9), (8, 9)],
        }
        for px, py in pips.get(self.face, [(0, 0)]):
            p.drawEllipse(QPointF(px, py), 3.0, 3.0)
        p.end()
