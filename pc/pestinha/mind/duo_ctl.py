from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .. import config
from ..body.desenho_rosto import aparencia_de
from ..body.pet import PetWindow, overlay_flags
from ..body.pet_state import PetState
from ..core.emotion import EmotionState
from ..core.homeostasis import Drives
from ..core.nervous_system import LIFBrain
from ..core.physics import wrap_angle
from ..core.screens import screen_for_point
from ..store import read_json

DUO_LINES = [
    "Ei {other}, bora brincar!",
    "Olha só, {other}, a bolinha é minha!",
    "Tudo certo aí, {other}?",
    "{other}, faz uma pausa comigo!",
    "Dupla imbatível na área!",
]


class _DuoBubble(QWidget):

    def __init__(self):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(230, 44)
        self._text = ""
        self._until = 0.0
        self._border = QColor("#63e56f")

    def say(self, text: str, x: float, y: float, border_color: QColor, duration: float = 3.5, min_y: float = 10.0):
        self._text = text
        self._border = border_color
        self._until = time.monotonic() + duration
        self.move(int(x - self.width() / 2), max(int(min_y), int(y - 108)))
        self.show()
        self.update()

    def sync(self, now: float):
        if self.isVisible() and now >= self._until:
            self.hide()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(18, 24, 20, 232))
        p.setPen(QPen(self._border, 1.8))
        p.drawRoundedRect(QRectF(2, 2, self.width() - 4, self.height() - 4), 12, 12)
        p.setPen(QColor("#eef6ef"))
        p.setFont(QFont("Segoe UI", 9, QFont.Medium))
        p.drawText(QRectF(10, 4, self.width() - 20, self.height() - 8), Qt.AlignCenter | Qt.TextWordWrap, self._text)
        p.end()


class DuoController:

    def __init__(self, paths, primary_id: str, primary_name: str, on_sfx=None, worker_factory=None):
        self.paths = paths
        self.primary_id = primary_id
        self.primary_name = primary_name
        self.on_sfx = on_sfx
        self._worker_factory = worker_factory
        self._worker = None
        self.active = False
        self.buddy_id: str | None = None
        self.buddy_name = ""
        self.window: PetWindow | None = None
        self.state: PetState | None = None
        self.brain: LIFBrain | None = None
        self.drives: Drives | None = None
        self.emotion: EmotionState | None = None
        self.bubble = _DuoBubble()
        self._next_chat = 0.0
        self._next_kick_sfx = 0.0

    def start(self, buddy_id: str, bounds, visible: bool = True, hd_art: bool = True) -> bool:
        self.stop()
        if not buddy_id or buddy_id == self.primary_id:
            return False
        pet_def = config.load_pet(self.paths, buddy_id)
        self.buddy_id = buddy_id
        self.buddy_name = pet_def["nome"]
        buddy_paths = self.paths.pet(buddy_id)
        buddy_paths.base.mkdir(parents=True, exist_ok=True)

        self.brain = LIFBrain(seed=pet_def["seed"], temperament=pet_def.get("temperamento"), scale_profile="android")
        self.brain.load(str(buddy_paths.nervous))
        self._worker = self._worker_factory(self.brain, name="pestinha-duo-brain") if self._worker_factory else None
        self.drives = Drives()
        self.drives.load(buddy_paths.drives, config.PROFILES["normal"])
        self.emotion = EmotionState()
        self.state = PetState()

        left, top, _right, _bottom = bounds
        self.window = PetWindow(left + 160, top + 140, self.state)
        self.window.pet_id = buddy_id
        self.window.art_dir = self.paths.art
        self.window.hd_art_enabled = bool(hd_art)
        saved_ap = read_json(buddy_paths.appearance, default=None)
        self.window.aparencia = aparencia_de(saved_ap if isinstance(saved_ap, dict) else pet_def.get("aparencia"))
        self.window.poked.connect(self._on_buddy_poke)
        self.active = True
        self._next_chat = time.monotonic() + 4.0
        if visible:
            self.window.show()
            self.window.emit_particles("stars", 8)
            self.bubble.say(
                f"Cheguei, {self.primary_name}!",
                self.window.body.x,
                self.window.body.y,
                self.window.aparencia.moldura,
                min_y=top + 10,
            )
        return True

    def _on_buddy_poke(self):
        if not self.active or self.window is None or self.emotion is None:
            return
        self.emotion.force("feliz", 2.0, priority=12)
        if self.window.body.grounded:
            self.window.body.jump(0.0, -340.0)
        self.window.emit_particles("hearts", 5)
        if self.on_sfx:
            self.on_sfx("poke")

    def set_visible(self, visible: bool):
        if not self.active or self.window is None:
            return
        self.window.setVisible(visible)
        if not visible:
            self.bubble.hide()

    def think(
        self,
        dt: float,
        primary_body,
        primary_emotion: str,
        now: float,
        screens=None,
        audio_level: float = 0.0,
        audio_beat: float = 0.0,
        audio_groove: float = 0.0,
    ):
        if not self.active or self.window is None or self.brain is None or self.drives is None or self.emotion is None:
            return
        self.window.set_audio_level(audio_level, audio_beat, audio_groove)
        dist = math.hypot(primary_body.x - self.window.body.x, primary_body.y - self.window.body.y)
        near = dist < 210.0
        inputs = {"NOVELTY": 0.45 if near else 0.1, "TOY_NEAR": 0.5 if near else 0.0}
        if audio_level > 0.05:
            inputs["SOUND"] = max(0.0, min(1.0, float(audio_level)))
        if primary_emotion == "feliz":
            inputs["CARESS"] = 0.25
        elif primary_emotion == "bravo":
            inputs["IMPACT"] = 0.2
        prof = config.PROFILES["normal"]
        self.drives.update(dt, prof, False, 0.2, self.emotion.arousal, False)
        step_ms = min(150, max(1, round(dt * 1000)))
        worker = getattr(self, "_worker", None)
        if worker is not None and worker.active:
            worker.submit(inputs, step_ms, 0.0, 0.0, 0.0)
        else:
            self.brain.stimulate(inputs)
            self.brain.step(step_ms)
        motors = self.brain.motor_activity()
        emo = self.emotion.update(motors, dt, prof)
        self.state.emotion = emo
        if self.state.feliz_fechado():
            self.window.emit_particles("hearts", 2)

        if near and now >= self._next_chat:
            self._next_chat = now + random.uniform(14.0, 28.0)
            line = random.choice(DUO_LINES).format(other=self.primary_name)
            min_y = 10.0
            if screens:
                min_y = screen_for_point(self.window.body.x, self.window.body.y, screens)[1] + 10.0
            self.bubble.say(line, self.window.body.x, self.window.body.y, self.window.aparencia.moldura, min_y=min_y)
            self.window.emit_particles("hearts", 4)
            if self.window.body.grounded:
                self.window.body.jump((primary_body.x - self.window.body.x) * 0.4, -240.0)

    def frame(self, dt: float, bounds, platforms, primary_body, ball_body, ball_visible: bool, now: float, screens=None):
        if not self.active or self.window is None:
            return
        body = self.window.body
        if body.grounded and not body.held:
            if not body.upright():
                body.jump(0.0, -440.0, -wrap_angle(body.angle) * 2.0)
            else:
                target_x = ball_body.x if (ball_visible and ball_body is not None) else primary_body.x + 150
                dx = target_x - body.x
                if abs(dx) > 95:
                    body.vx += max(-120.0, min(120.0, dx * 0.6)) * dt
                if ball_visible and ball_body is not None and math.hypot(ball_body.x - body.x, ball_body.y - body.y) < 70 and now >= self._next_kick_sfx:
                    self._next_kick_sfx = now + 0.45
                    ball_body.vx = (1 if ball_body.x >= body.x else -1) * 320.0
                    ball_body.vy = -220.0
                    if self.on_sfx:
                        self.on_sfx("bounce")
        body.step(dt, bounds, platforms, screens=screens, allow_step_jump=True)
        self.window.animate(now)
        self.bubble.sync(now)

    def save(self):
        if not self.active or not self.buddy_id or self.brain is None or self.drives is None:
            return
        bp = self.paths.pet(self.buddy_id)
        try:
            self.brain.save(str(bp.nervous))
            self.drives.save(bp.drives)
        except Exception:
            pass

    def stop(self):
        worker = getattr(self, "_worker", None)
        if worker is not None:
            worker.stop()
            self._worker = None
        if self.active:
            self.save()
        self.active = False
        self.bubble.hide()
        if self.window is not None:
            self.window.close()
            self.window.deleteLater()
            self.window = None
        self.buddy_id = None
