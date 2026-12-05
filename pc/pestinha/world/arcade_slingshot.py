from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from ..body.desenho_rosto import PADRAO, draw_face
from ..core.emotion import EYE_SHAPES
from ..core.slingshot_model import ANCHOR_X, ANCHOR_Y, FIELD_H, FIELD_W, SlingshotModel


class SlingshotGameWindow(QWidget):

    target_hit = Signal(int)
    level_won = Signal(int)
    game_closed = Signal(int)

    def __init__(self, aparencia=PADRAO, pet_name="Pestinha", best_score=0, on_sfx=None, pet_id="bryan", hd_art=True, art_dir=None, screen_rect=None):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(int(FIELD_W), int(FIELD_H))
        if screen_rect is not None and len(screen_rect) == 4:
            sl, st, sr, sb = screen_rect
            self.move(int((sl + sr - FIELD_W) / 2), int((st + sb - FIELD_H) / 2))
        self.aparencia = aparencia
        self.pet_name = pet_name
        self.pet_id = pet_id
        self.hd_art = bool(hd_art)
        self.art_dir = art_dir
        self.best_score = int(best_score)
        self.on_sfx = on_sfx
        self._dragging = False
        self._sparks: list[list[float]] = []

        self.model = SlingshotModel(on_event=self._on_model_event)

        self._btn_close = QPushButton("✕", self)
        self._btn_close.setGeometry(int(FIELD_W) - 40, 10, 30, 28)
        self._btn_close.setStyleSheet(
            "QPushButton { background: rgba(20,26,22,220); color: #eef6ef; border: 1px solid #486250; border-radius: 8px; font-weight: bold; }"
        )
        self._btn_close.clicked.connect(self.close)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _on_model_event(self, kind: str, _x: float, _y: float):
        self.best_score = max(self.best_score, self.model.score)
        if kind == "launch" and self.on_sfx:
            self.on_sfx("launch")
        elif kind == "hit":
            if self.on_sfx:
                self.on_sfx("brick")
            for ang_i in range(8):
                a = ang_i * (math.tau / 8.0)
                self._sparks.append([float(_x), float(_y), math.cos(a) * 145.0, math.sin(a) * 145.0 - 60.0, 0.0, 0.45])
            self.target_hit.emit(self.model.score)
        elif kind == "win":
            if self.on_sfx:
                self.on_sfx("win")
            self.level_won.emit(self.model.score)
        elif kind == "over" and self.on_sfx:
            self.on_sfx("protest")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if self.model.state == "WON":
            self.model.next_level()
            self.update()
            return
        if self.model.state == "OVER":
            self.model.restart()
            self.update()
            return
        pos = event.position()
        if abs(pos.x() - self.model.pet_x) <= 55 and abs(pos.y() - self.model.pet_y) <= 55:
            self._dragging = True
            self.model.pull(pos.x(), pos.y())
            self.update()

    def mouseMoveEvent(self, event):
        if self._dragging:
            pos = event.position()
            self.model.pull(pos.x(), pos.y())
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.model.release()
            self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    def _tick(self):
        self.model.tick(0.016)
        if self._sparks:
            alive = []
            for s in self._sparks:
                s[0] += s[2] * 0.016
                s[1] += s[3] * 0.016
                s[3] += 420.0 * 0.016
                s[4] += 0.016
                if s[4] < s[5]:
                    alive.append(s)
            self._sparks = alive
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        p.setPen(QPen(QColor(99, 229, 111, 160), 2))
        p.setBrush(QColor(16, 21, 18, 22))
        p.drawRoundedRect(QRectF(4, 4, FIELD_W - 8, FIELD_H - 8), 18, 18)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(16, 21, 18, 220))
        p.drawRoundedRect(QRectF(10, 8, FIELD_W - 60, 32), 10, 10)
        p.setPen(QColor("#eef6ef"))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        p.drawText(
            QRectF(20, 8, FIELD_W - 76, 32),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"ESTILINGUE TRANSPARENTE • {self.pet_name}   Fase {self.model.level}   Pontos: {self.model.score}   Recorde: {self.best_score}   Disparos: {self.model.shots_left}",
        )

        p.setPen(QPen(QColor(99, 229, 111, 140), 2))
        p.drawLine(QPointF(14, FIELD_H - 12), QPointF(FIELD_W - 14, FIELD_H - 12))

        p.setPen(QPen(QColor("#a1887f"), 7, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ANCHOR_X, FIELD_H - 12), QPointF(ANCHOR_X, ANCHOR_Y + 26))
        p.drawLine(QPointF(ANCHOR_X, ANCHOR_Y + 26), QPointF(ANCHOR_X - 18, ANCHOR_Y - 12))
        p.drawLine(QPointF(ANCHOR_X, ANCHOR_Y + 26), QPointF(ANCHOR_X + 18, ANCHOR_Y - 12))

        if self.model.state in ("READY", "AIMING"):
            p.setPen(QPen(QColor("#ffca28"), 3.5))
            p.drawLine(QPointF(ANCHOR_X - 18, ANCHOR_Y - 10), QPointF(self.model.pet_x, self.model.pet_y))
            p.drawLine(QPointF(ANCHOR_X + 18, ANCHOR_Y - 10), QPointF(self.model.pet_x, self.model.pet_y))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 213, 79, 200))
            for idx, (tx, ty) in enumerate(self.model.preview_trajectory()):
                rad = max(2.0, 4.5 - idx * 0.2)
                p.drawEllipse(QPointF(tx, ty), rad, rad)

        for b in self.model.blocks:
            if not b.alive:
                continue
            color = QColor("#ab47bc") if b.kind == "moving" else (QColor("#8d6e63") if b.kind == "wood" else QColor("#ef5350"))
            p.setBrush(color)
            p.setPen(QPen(QColor("#141a16"), 2))
            p.drawRoundedRect(QRectF(b.x, b.y, b.w, b.h), 7, 7)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(b.x, b.y, b.w, b.h), Qt.AlignCenter, "★" if b.kind == "moving" else ("2" if b.hp > 1 else "◎"))

        p.save()
        p.translate(self.model.pet_x, self.model.pet_y)
        p.scale(0.38, 0.38)
        emo = "feliz" if self.model.state == "WON" else ("dramatico" if self.model.state == "FLYING" else "curioso")
        draw_face(
            p,
            dict(EYE_SHAPES[emo]),
            (0.4, 0.0),
            1.0,
            emo,
            aparencia=self.aparencia,
            pet_id=self.pet_id,
            hd_art=self.hd_art,
            art_dir=self.art_dir,
        )
        p.restore()

        for sx, sy, _vx, _vy, age, life in self._sparks:
            c = QColor("#ffd54f")
            c.setAlpha(int(255 * max(0.0, 1.0 - age / life)))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(sx, sy), 4.0, 4.0)

        if self.model.state in ("WON", "OVER"):
            msg = (
                f"FASE {self.model.level} CONCLUÍDA! Clique para próxima fase"
                if self.model.state == "WON"
                else f"SEM DISPAROS • {self.model.score} pts • Clique para tentar de novo"
            )
            p.setBrush(QColor(16, 21, 18, 225))
            p.setPen(QPen(self.aparencia.moldura, 1.5))
            p.drawRoundedRect(QRectF(95, 175, 450, 46), 12, 12)
            p.setPen(QColor("#eef6ef"))
            p.drawText(QRectF(95, 175, 450, 46), Qt.AlignCenter, msg)
        elif self.model.state == "READY" and self.model.level == 1 and self.model.shots_left == 5:
            p.setBrush(QColor(16, 21, 18, 195))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(20, 50, 320, 26), 8, 8)
            p.setPen(QColor("#c8ffd8"))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(28, 50, 304, 26), Qt.AlignVCenter, "Arraste o pet para trás e solte para disparar!")
        p.end()

    def closeEvent(self, event):
        self._timer.stop()
        self.game_closed.emit(self.best_score)
        super().closeEvent(event)
