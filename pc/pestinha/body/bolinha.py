import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..ajustes import MEMORIA_SOLTURA as RELEASE_MEMORY, RAIO_BOLINHA as RADIUS
from ..core.physics import Body
from .pet import overlay_flags, set_no_activate


def load_sprite(path):
    if not path.exists():
        return None
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    return pixmap.scaled(RADIUS * 2, RADIUS * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class Ball(QWidget):
    def __init__(self, x, y, kind="bola", sprite=None):
        self.kind = kind
        self.sprite = sprite
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(RADIUS * 2 + 8, RADIUS * 2 + 8)
        self.body = Body(x, y, RADIUS, RADIUS)
        self.angle = 0.0
        self.dragging = False
        self._button = None
        self.last_release = -1e9
        self._grab = (0.0, 0.0)
        self._samples = []
        self._last_draw_pos = None
        self._last_draw_angle = None

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def place(self):
        self.move(int(self.body.x - self.width() / 2), int(self.body.y - self.height() / 2))

    def handled_by_user(self, now):
        return self.dragging or now - self.last_release < RELEASE_MEMORY


    def kick(self, vx, vy):
        self.body.vx = vx
        self.body.vy = vy
        self.body.grounded = False
        self.body.platform = None

    def step(self, dt, bounds, screens=None):
        if not self.dragging:
            self.angle += self.body.vx * dt * 0.8
            self.body.step(dt, bounds, [], screens=screens, allow_step_jump=False)
        pos_key = (int(self.body.x - self.width() / 2), int(self.body.y - self.height() / 2))
        ang_key = round(self.angle, 2)
        if pos_key != self._last_draw_pos:
            self._last_draw_pos = pos_key
            self.move(pos_key[0], pos_key[1])
            self._last_draw_angle = ang_key
            self.update()
        elif ang_key != self._last_draw_angle:
            self._last_draw_angle = ang_key
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        if self.sprite is not None:
            p.translate(c)
            p.rotate(math.degrees(self.angle))
            p.drawPixmap(QRectF(-RADIUS, -RADIUS, RADIUS * 2, RADIUS * 2), self.sprite, QRectF(self.sprite.rect()))
            p.end()
            return
        if self.kind == "papel":
            p.setPen(QPen(QColor("#6b6657"), 1.2))
            p.setBrush(QColor("#f1ecd9"))
            p.drawEllipse(c, RADIUS, RADIUS)
            p.setPen(QPen(QColor("#9c967f"), 1))
            for k in range(4):
                a = self.angle + k * 1.2
                p.drawLine(c + QPointF(math.cos(a) * 3, math.sin(a) * 3),
                           c + QPointF(math.cos(a + 0.9) * RADIUS * 0.8, math.sin(a + 0.9) * RADIUS * 0.8))
            p.end()
            return
        grad = QRadialGradient(c.x() - 5, c.y() - 6, RADIUS * 1.4)
        grad.setColorAt(0.0, QColor("#f4fff6"))
        grad.setColorAt(0.5, QColor("#63e56f"))
        grad.setColorAt(1.0, QColor("#1f7a36"))
        p.setPen(QPen(QColor("#14401f"), 1.5))
        p.setBrush(grad)
        p.drawEllipse(c, RADIUS, RADIUS)
        p.save()
        p.translate(c)
        p.rotate(math.degrees(self.angle))
        p.setPen(QPen(QColor("#14401f"), 2))
        p.drawLine(QPointF(-RADIUS * 0.8, 0), QPointF(RADIUS * 0.8, 0))
        p.restore()
        p.end()


    def cancel_drag(self):
        self.dragging = False
        self._button = None

    def _inside(self, pos):
        return math.hypot(pos.x() - self.body.x, pos.y() - self.body.y) <= RADIUS + 4

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.globalPosition()
        if self._inside(pos):
            self._button = event.button()
            self.dragging = True
            self._grab = (pos.x() - self.body.x, pos.y() - self.body.y)
            self._samples = [(time.monotonic(), pos.x(), pos.y())]
            self.body.vx = self.body.vy = 0.0
            self.body.grounded = False
            self.body.platform = None

    def mouseMoveEvent(self, event):
        if not self.dragging:
            return
        pos = event.globalPosition()
        self.body.x = pos.x() - self._grab[0]
        self.body.y = pos.y() - self._grab[1]
        now = time.monotonic()
        self._samples = [s for s in self._samples + [(now, pos.x(), pos.y())] if now - s[0] < 0.12]
        self.place()

    def mouseReleaseEvent(self, event):
        if not self.dragging or event.button() != self._button:
            return
        self.dragging = False
        now = time.monotonic()
        self.last_release = now
        fresh = [s for s in self._samples if now - s[0] < 0.12]
        if len(fresh) >= 2:
            t0, x0, y0 = fresh[0]
            t1, x1, y1 = fresh[-1]
            dt = max(t1 - t0, 1e-3)
            self.body.vx = max(-2000.0, min(2000.0, (x1 - x0) / dt))
            self.body.vy = max(-2000.0, min(2000.0, (y1 - y0) / dt))
        else:
            self.body.vx = 0.0
            self.body.vy = 0.0
        self._samples = []
