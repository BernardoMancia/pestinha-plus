import math
import random

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from ..ajustes import GANHO_PAPEL
from ..core.physics import Body

MAXIMO_PAPEIS = 40
VIDA_PAPEL = 10.0


class _PaperProxy:
    def __init__(self, x: float, y: float):
        self.body = Body(x, y, 16.0, 16.0)
        self.kind = "papel"
        self.dragging = False
        self._visible = True

    def setVisible(self, on: bool):
        self._visible = bool(on)

    def isVisible(self) -> bool:
        return self._visible

    def kick(self, vx: float, vy: float):
        self.body.vx = float(vx)
        self.body.vy = float(vy)
        self.body.grounded = False
        self.body.platform = None
        self.body.omega = random.uniform(-360.0, 360.0)

    def place(self):
        pass

    def step(self, dt, bounds, screens=None):
        self.body.step(dt, bounds, [], screens=screens)

    def close(self):
        self._visible = False

    def deleteLater(self):
        pass


class PaperOverlayWindow(QWidget):
    def __init__(self, sprite: QPixmap | None = None):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._sprite = sprite
        self._items: list[dict] = []
        self._origin = (0.0, 0.0)
        self._last_region = QRegion()
        self._pen = QPen(QColor("#8c7f5a"), 1.5)
        self._fill = QColor("#fff7d6")

    def sync(self, items: list[dict], screens, visible: bool):
        self._items = items
        if not visible or not items:
            if self.isVisible():
                self.hide()
            self._last_region = QRegion()
            return
        if screens:
            min_x = min(r[0] for r in screens)
            min_y = min(r[1] for r in screens)
            max_x = max(r[2] for r in screens)
            max_y = max(r[3] for r in screens)
        else:
            min_x, min_y, max_x, max_y = 0.0, 0.0, 1920.0, 1080.0
        ox, oy = int(min_x), int(min_y)
        w = max(100, int(max_x - min_x))
        h = max(100, int(max_y - min_y))
        self._origin = (float(ox), float(oy))
        resized = self.x() != ox or self.y() != oy or self.width() != w or self.height() != h
        if resized:
            self.setGeometry(ox, oy, w, h)
        if not self.isVisible():
            self.show()
            resized = True
        cur_region = QRegion()
        for item in items:
            b = item["bola"].body
            if math.isfinite(b.x) and math.isfinite(b.y):
                cur_region = cur_region.united(QRect(int(b.x - ox) - 24, int(b.y - oy) - 24, 48, 48))
        dirty = cur_region.united(self._last_region)
        self._last_region = cur_region
        if resized or dirty.isEmpty():
            self.update()
        else:
            self.update(dirty)

    def paintEvent(self, _event):
        if not self._items:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ox, oy = self._origin
        spr = self._sprite
        for item in self._items:
            b = item["bola"].body
            if not math.isfinite(b.x) or not math.isfinite(b.y):
                continue
            p.save()
            p.translate(b.x - ox, b.y - oy)
            p.rotate(b.angle)
            if spr is not None and not spr.isNull():
                p.drawPixmap(-16, -16, 32, 32, spr)
            else:
                p.setPen(self._pen)
                p.setBrush(self._fill)
                p.drawEllipse(QRectF(-12, -12, 24, 24))
                p.drawLine(-6, -4, 5, 3)
                p.drawLine(-4, 5, 6, -5)
            p.restore()
        p.end()


class RevolucaoController:
    def __init__(self, play, debug, sprite=None):
        self.play = play
        self.sprite = sprite
        self.papeis = []
        self.debug = debug
        self._overlay: PaperOverlayWindow | None = None

    def _ensure_overlay(self) -> PaperOverlayWindow:
        if self._overlay is None:
            self._overlay = PaperOverlayWindow(self.sprite)
        return self._overlay

    def tick(self, now, dt, limites, cursor, vel_cursor, corpo, visivel, revoltado, obstaculos, papel_hz, screens=None):
        if revoltado and len(self.papeis) < MAXIMO_PAPEIS and random.random() < papel_hz * GANHO_PAPEL * dt:
            self._atirar(now, cursor, corpo, visivel)
        self._mover(now, dt, limites, cursor, vel_cursor, obstaculos, screens=screens, visivel=visivel)

    def _atirar(self, now, cursor, corpo, visivel):
        papel = _PaperProxy(corpo.x, corpo.y - 40)
        self.play.throw_at(papel, cursor, 0.8, corpo.x, corpo.y - 40)
        papel.setVisible(visivel)
        self.papeis.append({"bola": papel, "nascimento": now, "ultimo_empurrao": -1e9})

    def _mover(self, now, dt, limites, cursor, vel_cursor, obstaculos, screens=None, visivel=True):
        from ..body.toy import bounce_off, push_from_cursor

        vivos = []
        for papel in self.papeis:
            bola = papel["bola"]
            if now - papel["nascimento"] > VIDA_PAPEL:
                continue
            bola.step(dt, limites, screens=screens)
            bounce_off(bola, obstaculos)
            papel["ultimo_empurrao"] = push_from_cursor(bola, cursor, vel_cursor, now, papel["ultimo_empurrao"])
            vivos.append(papel)
        self.papeis = vivos
        if vivos or self._overlay is not None:
            sc_list = screens if screens else [limites]
            self._ensure_overlay().sync(vivos, sc_list, visivel)

    def janelas(self):
        return [self._overlay] if (self._overlay is not None and self._overlay.isVisible()) else []

    def esconder(self):
        if self._overlay is not None:
            self._overlay.hide()

    def fechar(self):
        self.papeis = []
        if self._overlay is not None:
            self._overlay.close()
            self._overlay.deleteLater()
            self._overlay = None
