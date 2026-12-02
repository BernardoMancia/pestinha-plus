from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from ..body.desenho_rosto import PADRAO, draw_face
from ..core.emotion import EYE_SHAPES


class BrickGameWindow(QWidget):

    brick_hit = Signal(int)
    level_won = Signal(int)
    game_closed = Signal(int)

    COLS = 8
    ROWS = 4

    def __init__(self, aparencia=PADRAO, pet_name="Pestinha", best_score=0, on_sfx=None):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(560, 440)
        self.setMouseTracking(True)
        self.aparencia = aparencia
        self.pet_name = pet_name
        self.best_score = int(best_score)
        self.on_sfx = on_sfx

        self.level = 1
        self.score = 0
        self.lives = 3
        self.state = "READY"
        self.paddle_x = 280.0
        self.paddle_y = 382.0
        self.paddle_w = 104.0
        self.ball_x = 280.0
        self.ball_y = 352.0
        self.vx = 0.0
        self.vy = 0.0
        self.bricks: list[bool] = []
        self._fill_bricks()

        self._btn_close = QPushButton("✕", self)
        self._btn_close.setGeometry(518, 10, 30, 28)
        self._btn_close.setStyleSheet(
            "QPushButton { background: rgba(20,26,22,220); color: #eef6ef; border: 1px solid #486250; border-radius: 8px; font-weight: bold; }"
        )
        self._btn_close.clicked.connect(self.close)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _fill_bricks(self):
        self.bricks = [True] * (self.COLS * self.ROWS)
        self._attach_ball()

    def _attach_ball(self):
        self.ball_x = self.paddle_x
        self.ball_y = self.paddle_y - 28.0
        self.vx = 0.0
        self.vy = 0.0

    def _speed(self) -> float:
        return min(460.0, 290.0 + (self.level - 1) * 28.0)

    def _brick_rect(self, i: int) -> QRectF:
        c = i % self.COLS
        r = i // self.COLS
        return QRectF(26 + c * 64, 62 + r * 28, 56, 20)

    def launch(self):
        if self.state == "READY":
            spd = self._speed()
            self.vx = spd * 0.35
            self.vy = -math.sqrt(max(1.0, spd * spd - self.vx * self.vx))
            self.state = "PLAYING"
            if self.on_sfx:
                self.on_sfx("launch")
        elif self.state == "WON":
            self.level += 1
            self.state = "READY"
            self._fill_bricks()
        elif self.state == "OVER":
            self.level = 1
            self.score = 0
            self.lives = 3
            self.state = "READY"
            self._fill_bricks()

    def mouseMoveEvent(self, event):
        x = event.position().x()
        self.paddle_x = max(62.0, min(self.width() - 62.0, x))
        if self.state == "READY":
            self._attach_ball()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.launch()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() == Qt.Key_Space:
            self.launch()
        elif event.key() == Qt.Key_Left:
            self.paddle_x = max(62.0, self.paddle_x - 28.0)
        elif event.key() == Qt.Key_Right:
            self.paddle_x = min(self.width() - 62.0, self.paddle_x + 28.0)
        if self.state == "READY":
            self._attach_ball()

    def _tick(self):
        if self.state != "PLAYING":
            self.update()
            return
        dt = 0.016
        r = 7.0
        self.ball_x += self.vx * dt
        self.ball_y += self.vy * dt

        if self.ball_x < 12 + r:
            self.ball_x = 12 + r
            self.vx = abs(self.vx)
        elif self.ball_x > self.width() - 12 - r:
            self.ball_x = self.width() - 12 - r
            self.vx = -abs(self.vx)
        if self.ball_y < 48 + r:
            self.ball_y = 48 + r
            self.vy = abs(self.vy)

        if self.vy > 0 and self.paddle_y - 26 <= self.ball_y + r <= self.paddle_y + 10:
            if abs(self.ball_x - self.paddle_x) <= self.paddle_w / 2 + r:
                hit = max(-1.0, min(1.0, (self.ball_x - self.paddle_x) / (self.paddle_w / 2)))
                spd = self._speed()
                self.vx = math.sin(hit * 1.05) * spd
                self.vy = -math.sqrt(max(1.0, spd * spd - self.vx * self.vx))
                self.ball_y = self.paddle_y - 26 - r
                if self.on_sfx:
                    self.on_sfx("bounce")

        for i, alive in enumerate(self.bricks):
            if not alive:
                continue
            rect = self._brick_rect(i)
            nx = max(rect.left(), min(rect.right(), self.ball_x))
            ny = max(rect.top(), min(rect.bottom(), self.ball_y))
            if (self.ball_x - nx) ** 2 + (self.ball_y - ny) ** 2 <= r * r:
                self.bricks[i] = False
                self.vy = -self.vy
                self.score += (self.ROWS - i // self.COLS) * 10
                self.best_score = max(self.best_score, self.score)
                if self.on_sfx:
                    self.on_sfx("brick")
                self.brick_hit.emit(self.score)
                if not any(self.bricks):
                    self.state = "WON"
                    if self.on_sfx:
                        self.on_sfx("win")
                    self.level_won.emit(self.score)
                break

        if self.ball_y > self.height() + 10:
            self.lives -= 1
            if self.lives <= 0:
                self.state = "OVER"
                if self.on_sfx:
                    self.on_sfx("protest")
            else:
                self.state = "READY"
                self._attach_ball()

        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        p.setPen(QPen(QColor(99, 229, 111, 160), 2))
        p.setBrush(QColor(16, 21, 18, 22))
        p.drawRoundedRect(QRectF(4, 4, self.width() - 8, self.height() - 8), 18, 18)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(16, 21, 18, 215))
        p.drawRoundedRect(QRectF(10, 8, 496, 32), 10, 10)
        p.setPen(QColor("#eef6ef"))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        p.drawText(
            QRectF(20, 8, 480, 32),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"QUEBRA-BLOCOS • {self.pet_name}   Fase {self.level}   Pontos: {self.score}   Recorde: {self.best_score}   Vidas: {'♥' * self.lives}",
        )

        row_colors = [QColor("#ff6b6b"), QColor("#ffd166"), QColor("#63e56f"), QColor("#4fc3f7")]
        for i, alive in enumerate(self.bricks):
            if not alive:
                continue
            rect = self._brick_rect(i)
            p.setBrush(row_colors[i // self.COLS])
            p.setPen(QPen(QColor(16, 21, 18, 180), 1.5))
            p.drawRoundedRect(rect, 6, 6)

        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(self.aparencia.moldura, 2))
        p.drawEllipse(QPointF(self.ball_x, self.ball_y), 7, 7)

        p.save()
        p.translate(self.paddle_x, self.paddle_y)
        p.scale(0.68, 0.56)
        emo = "feliz" if self.state == "WON" else ("bravo" if self.state == "OVER" else "curioso")
        draw_face(p, dict(EYE_SHAPES[emo]), (0.0, -0.4), 1.0, emo, aparencia=self.aparencia)
        p.restore()

        if self.state in ("READY", "WON", "OVER"):
            msg = {
                "READY": "Clique ou aperte ESPAÇO para lançar • Mova o mouse para controlar o pet",
                "WON": f"FASE {self.level} VENCIDA! Clique para próxima fase",
                "OVER": f"FIM DE JOGO • {self.score} pts • Clique para jogar novamente",
            }[self.state]
            p.setBrush(QColor(16, 21, 18, 220))
            p.setPen(QPen(self.aparencia.moldura, 1.5))
            p.drawRoundedRect(QRectF(56, 210, 448, 44), 12, 12)
            p.setPen(QColor("#eef6ef"))
            p.drawText(QRectF(56, 210, 448, 44), Qt.AlignCenter, msg)
        p.end()

    def closeEvent(self, event):
        self._timer.stop()
        self.game_closed.emit(self.best_score)
        super().closeEvent(event)
