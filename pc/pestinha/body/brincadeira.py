import math
import random

from ..core.physics import GRAVITY
from ..ajustes import (
    ALCANCE_BRINCADEIRA as REACH,
    TEMPO_VOO_ARREMESSO as FLIGHT_TIME,
    INTERVALO_BRINCADEIRA as PLAY_EVERY,
    INTERVALO_PAPEL as PAPER_EVERY,
)

DEFAULT_WEIGHTS = {"bola": 1.0, "arremesso": 0.6, "postit": 0.5}


def weights_of(value):
    if isinstance(value, dict):
        return {k: float(v) for k, v in value.items()}
    presets = {
        "bola": {"bola": 1.0},
        "arremesso": {"arremesso": 1.0},
        "postit": {"postit": 1.0},
        "quieto": {},
    }
    return presets.get(value, dict(DEFAULT_WEIGHTS))


class Play:
    def __init__(self, weights):
        self.w = weights_of(weights)
        self.next_at = 0.0
        self.next_paper = 0.0

    def weight(self, key):
        return self.w.get(key, 0.0)

    def tick(self, now, body, ball, cursor, emotion, pull=1.0):
        happy = emotion == "feliz"
        if ball is None or not ball.isVisible() or now < self.next_at or pull <= 0.0:
            return None
        if getattr(ball, "dragging", False):
            return None
        if math.hypot(ball.body.x - body.x, ball.body.y - body.y) > REACH * (1.4 if happy else 1.0):
            return None
        lo, hi = PLAY_EVERY
        self.next_at = now + random.uniform(lo * 0.5, hi * 0.5) if happy else now + random.uniform(lo, hi)

        if emotion in ("feliz", "curioso", "contente") and self.weight("bola") > 0 \
                and random.random() < 0.7 * self.weight("bola"):
            side = 1 if ball.body.x >= body.x else -1
            ball.kick(side * random.uniform(380.0, 620.0), -random.uniform(300.0, 520.0))
            return "kick"

        if emotion == "bravo" and self.weight("arremesso") > 0 \
                and random.random() < 0.6 * self.weight("arremesso"):
            return self.throw_at(ball, cursor, FLIGHT_TIME, ball.body.x, ball.body.y) and "throw"
        return None

    def throw_at(self, ball, cursor, flight, x0, y0):
        T = flight
        dx = cursor[0] - x0
        dy = cursor[1] - y0
        vx = max(-1400.0, min(1400.0, dx / T))
        vy = (dy - 0.5 * GRAVITY * T * T) / T
        ball.kick(vx, vy)
        return True

    def paper_due(self, now, revolution, body):
        if not revolution or self.weight("arremesso") <= 0 or now < self.next_paper:
            return False
        self.next_paper = now + PAPER_EVERY
        return True
