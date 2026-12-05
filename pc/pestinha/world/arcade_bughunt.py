from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..body.desenho_rosto import PADRAO, draw_face
from ..core.emotion import EYE_SHAPES
from ..core.minigames import BugHuntModel


class BugHuntWindow(QWidget):
    bug_caught = Signal(int)
    game_finished = Signal(int, int)

    def __init__(self, aparencia=PADRAO, pet_name: str = "Pestinha+", on_sfx=None, screen_rect=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        if screen_rect is not None and len(screen_rect) == 4:
            l, t, r, b = [int(round(v)) for v in screen_rect]
            self.setGeometry(l, t, max(320, r - l), max(240, b - t))
            gw, gh = max(320, r - l), max(240, b - t)
        else:
            g = QGuiApplication.primaryScreen().availableGeometry()
            self.setGeometry(g)
            gw, gh = g.width(), g.height()
        self.aparencia = aparencia
        self.pet_name = pet_name
        self.on_sfx = on_sfx
        self.model = BugHuntModel(gw, gh, duration_s=30.0)
        self._splats: list[list] = []
        self._last_t = time.monotonic()
        self._done_emitted = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _tick(self):
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_t))
        self._last_t = now
        self.model.step(dt)
        alive = []
        for s in self._splats:
            s[2] += dt
            if s[2] < 0.6:
                alive.append(s)
        self._splats = alive
        if self.model.finished and not self._done_emitted:
            self._done_emitted = True
            if self.on_sfx:
                self.on_sfx("win")
            self.game_finished.emit(self.model.score, self.model.caught)
            QTimer.singleShot(2000, self.close)
        self.update()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pt = event.position()
        hit = self.model.tap(pt.x(), pt.y())
        if hit:
            self._splats.append([hit["x"], hit["y"], 0.0, f"+{hit['points']}"])
            if self.on_sfx:
                self.on_sfx("bug_hit")
            self.bug_caught.emit(hit["points"])
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    def closeEvent(self, event):
        self._timer.stop()
        if not self._done_emitted:
            self._done_emitted = True
            self.game_finished.emit(self.model.score, self.model.caught)
        super().closeEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()

        p.setBrush(QColor(12, 20, 16, 215))
        p.setPen(QPen(self.aparencia.moldura, 2))
        hud = QRectF((w - 500) / 2, 16, 500, 50)
        p.drawRoundedRect(hud, 14, 14)
        p.setPen(QColor("#eef8f1"))
        p.setFont(QFont("Segoe UI", 12, QFont.Bold))
        txt = (
            f"CAÇA-BUGS · {self.model.score} pts · Bugs: {self.model.caught} · "
            f"Combo x{max(1, self.model.combo)} · {self.model.time_left():.0f}s  (ESC sai)"
        )
        p.drawText(hud, Qt.AlignCenter, txt)

        p.save()
        p.translate(self.model.pet_x, self.model.pet_y)
        p.scale(0.85, 0.85)
        draw_face(p, dict(EYE_SHAPES["curioso"]), gaze=(0.0, 0.0), blink=1.0, emotion="curioso", carinho=False, aparencia=self.aparencia)
        p.restore()

        now = time.monotonic()
        for b in self.model.bugs:
            bx, by, r = b["x"], b["y"], b["r"]
            col = QColor("#ffd54f" if b["kind"] == "dourado" else "#ff5252" if b["kind"] == "glitch" else "#69f0ae")
            wing = math.sin(now * 26.0 + b["id"]) * 6.0
            p.setPen(QPen(QColor("#ffffff"), 1.5))
            p.setBrush(QColor(255, 255, 255, 160))
            p.drawEllipse(QPointF(bx - r * 0.65, by - 6 + wing), r * 0.45, r * 0.3)
            p.drawEllipse(QPointF(bx + r * 0.65, by - 6 - wing), r * 0.45, r * 0.3)
            p.setBrush(col)
            p.setPen(QPen(QColor("#101512"), 2))
            p.drawEllipse(QPointF(bx, by), r * 0.62, r * 0.55)
            p.setBrush(QColor("#101512"))
            p.drawEllipse(QPointF(bx - 4, by - 3), 2.3, 2.3)
            p.drawEllipse(QPointF(bx + 4, by - 3), 2.3, 2.3)

        for sx, sy, age, label in self._splats:
            c = QColor("#ffd54f")
            c.setAlpha(int(255 * max(0.0, 1.0 - age / 0.6)))
            p.setPen(c)
            p.setFont(QFont("Consolas", 14, QFont.Bold))
            p.drawText(QRectF(sx - 30, sy - 20 - age * 45, 60, 26), Qt.AlignCenter, label)

        if self.model.finished:
            box = QRectF((w - 420) / 2, self.height() * 0.42, 420, 100)
            p.setBrush(QColor(14, 22, 18, 235))
            p.setPen(QPen(QColor("#ffd54f"), 2.5))
            p.drawRoundedRect(box, 18, 18)
            p.setPen(QColor("#ffd54f"))
            p.setFont(QFont("Segoe UI", 16, QFont.Bold))
            p.drawText(box, Qt.AlignCenter, f"FIM DE CAÇA!\n{self.model.caught} bugs · {self.model.score} pts")
        p.end()
