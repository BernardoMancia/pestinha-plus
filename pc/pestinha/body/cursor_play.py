from __future__ import annotations

import math
import random

from ..plataforma.zorder import nudge_cursor_safe


CURSOR_PLAY_LINES = (
    "Ei! Peguei a pontinha do seu cursor!",
    "Essa setinha mexe rápido demais, deixa eu brincar!",
    "Boop no ponteiro do mouse!",
    "Pega-pega com o cursor: 1 x 0 pra mim!",
)

CURSOR_NUDGE_LINES = (
    "Hehe, empurrei seu cursor de leve! Só pra dar oi!",
    "Me empresta esse ponteiro por 1 segundinho!",
    "Toquinho ninja no mouse — já devolvi!",
)


class CursorPlayController:
    def __init__(self, nudge_fn=None):
        self._nudge_fn = nudge_fn or nudge_cursor_safe
        self._last_visual_t = -1e9
        self._last_nudge_t = -1e9
        self._last_zip_t = -1e9
        self.visual_cooldown = 28.0
        self.nudge_cooldown = 65.0

    def tick(
        self,
        now: float,
        body,
        cursor: tuple[float, float],
        cursor_vel: tuple[float, float],
        *,
        cursor_poke_hz: float,
        emotion: str,
        allow_visual: bool,
        allow_real_nudge: bool,
        idle_seconds: float,
        keyboard_active: bool,
        fullscreen: bool,
        gaming: bool,
        asleep: bool,
        blocked: bool,
    ) -> dict | None:
        if not allow_visual or asleep or blocked or body.held:
            return None

        dx = cursor[0] - body.x
        dy = cursor[1] - body.y
        dist = math.hypot(dx, dy)
        speed = math.hypot(cursor_vel[0], cursor_vel[1])

        if speed >= 950.0 and dist < 175.0 and (now - self._last_zip_t) >= 8.0:
            self._last_zip_t = now
            if body.grounded:
                push = -140.0 if dx > 0 else 140.0
                body.jump(push, -220.0, random.uniform(-90.0, 90.0))
            return {"kind": "zip_react", "comment": "", "sensory": 0.75}

        if (
            allow_real_nudge
            and not fullscreen
            and not gaming
            and not keyboard_active
            and idle_seconds >= 1.2
            and dist < 125.0
            and body.grounded
            and (now - self._last_nudge_t) >= self.nudge_cooldown
            and (cursor_poke_hz >= 7.5 or emotion in ("feliz", "curioso"))
        ):
            self._last_nudge_t = now
            self._last_visual_t = now
            ndx = random.choice((-26, -20, 20, 26))
            ndy = random.choice((-16, -10, 10, 16))
            if self._nudge_fn(ndx, ndy):
                body.jump((1 if dx >= 0 else -1) * 120.0, -240.0)
                return {
                    "kind": "real_nudge",
                    "comment": random.choice(CURSOR_NUDGE_LINES),
                    "sensory": 0.95,
                }

        wants_play = cursor_poke_hz >= 9.0 or (emotion in ("feliz", "curioso") and dist < 210.0)
        if wants_play and 55.0 <= dist <= 420.0 and body.grounded and (now - self._last_visual_t) >= self.visual_cooldown:
            self._last_visual_t = now
            direction = 1.0 if dx >= 0 else -1.0
            body.jump(direction * min(240.0, max(110.0, abs(dx) * 0.65)), -260.0)
            return {
                "kind": "visual_paw",
                "comment": random.choice(CURSOR_PLAY_LINES),
                "sensory": 0.80,
            }
        return None
