from collections import deque
import math
import time

MOTOR_VECTORS = {
    "STARTLE": (-0.2, 1.0),
    "WATCH": (0.0, 0.3),
    "WANDER": (0.25, 0.55),
    "CHEER": (0.9, 0.8),
    "SETTLE": (0.6, -0.45),
    "DROWSE": (0.0, -0.8),
    "ANGRY": (-0.9, 0.9),
    "SAD": (-0.9, -0.6),
    "DANCAR": (0.85, 0.75),
    "PIADA": (0.75, 0.45),
    "CURSOR_POKE": (0.45, 0.55),
    "BOUNCE_JOY": (0.95, 0.85),
    "STRETCH_YAWN": (0.35, -0.35),
    "WIGGLE_EXCITE": (0.85, 0.75),
    "EXPLORE_PEEK": (0.35, 0.50),
    "CELEBRATE": (1.0, 0.90),
    "THINK_DEEP": (0.25, 0.15),
    "DREAM_SHARE": (0.75, 0.25),
    "GOAL_PURSUE": (0.65, 0.65),
    "EMPATHY_CHECK": (0.70, 0.10),
    "SOOTHE_CALM": (0.60, -0.40),
    "IDEA_SPARK": (0.80, 0.70),
    "BOND_NUZZLE": (0.90, 0.20),
}

BASELINE_HZ = 0.5
NEUTRAL_WEIGHT = 2.0
STARTLE_HZ = 7.0
STARTLE_SECONDS = 1.2

EYE_SHAPES = {
    "observando": dict(w=30, h=40, inner=0.14, outer=0.0, smile=0.0, dy=0.0),
    "contente":   dict(w=32, h=34, inner=0.0, outer=0.0, smile=0.36, dy=1.0),
    "feliz":      dict(w=34, h=36, inner=0.0, outer=0.0, smile=0.55, dy=-2.0),
    "curioso":    dict(w=30, h=46, inner=0.0, outer=0.08, smile=0.0, dy=-2.0),
    "bravo":      dict(w=34, h=36, inner=0.55, outer=0.0, smile=0.0, dy=2.0),
    "triste":     dict(w=28, h=34, inner=0.0, outer=0.5, smile=0.0, dy=7.0),
    "assustado":  dict(w=26, h=50, inner=0.0, outer=0.0, smile=0.0, dy=-3.0),
    "dramatico":  dict(w=38, h=52, inner=0.0, outer=0.22, smile=0.0, dy=0.0),
    "dormindo":   dict(w=32, h=4, inner=0.0, outer=0.0, smile=0.0, dy=8.0),
}


def classify(valence, arousal):
    if valence < -0.2:
        return "bravo" if arousal > 0.15 else "triste"
    if valence > 0.18:
        return "feliz" if arousal > 0.3 else "contente"
    if arousal > 0.22:
        return "curioso"
    return "observando"


PRIORITY = {
    "dormindo": 50,
    "assustado": 40,
    "dramatico": 35,
    "voo": 30,
    "carinho": 25,
    "protesto": 20,
}
DEFAULT_PRIORITY = 20


class EmotionState:
    def __init__(self):
        self.valence = 0.0
        self.arousal = 0.0
        self.current = "observando"
        self.since = time.monotonic()
        self.override = None
        self.override_until = 0.0
        self.override_priority = 0
        self.override_reason = ""
        self.last_source = "neural"
        self.last_reason = "Equilíbrio inicial do cérebro"
        self.last_contributions = []
        self.history = deque(maxlen=40)
        self._startled = False

    def force(self, emotion, seconds, now=None, priority=DEFAULT_PRIORITY, reason=""):
        now = time.monotonic() if now is None else now
        if self.override and now < self.override_until and priority < self.override_priority:
            return False
        self.override = emotion
        self.override_until = now + seconds
        self.override_priority = priority
        self.override_reason = str(reason or "").strip()
        return True

    def update(self, motor_activity, dt, prof, now=None):
        if not isinstance(dt, (int, float)) or not math.isfinite(dt) or dt < 0.0:
            dt = 0.0
        total_v = total_a = 0.0
        weight = NEUTRAL_WEIGHT
        contribs = []
        for motor, hz in motor_activity.items():
            vec = MOTOR_VECTORS.get(motor)
            if vec is None:
                continue
            if not isinstance(hz, (int, float)) or not math.isfinite(hz):
                continue
            w = max(0.0, hz - BASELINE_HZ)
            if w <= 0.0:
                continue
            v, a = vec
            total_v += w * v
            total_a += w * a
            weight += w
            contribs.append((motor, float(hz), float(w), float(w * v), float(w * a)))
        target_v = total_v / weight
        target_a = total_a / weight
        contribs.sort(key=lambda item: abs(item[3]) + abs(item[4]), reverse=True)
        self.last_contributions = [
            {
                "motor": m,
                "hz": round(hz, 2),
                "weight": round(w, 2),
                "valence_pull": round(dv / weight, 3),
                "arousal_pull": round(da / weight, 3),
            }
            for m, hz, w, dv, da in contribs[:8]
        ]

        tau = max(1e-3, float(prof.get("emotion_tau", 1.5)))
        k = 1.0 - math.exp(-dt / tau) if dt > 0.0 else 0.0
        if not math.isfinite(self.valence):
            self.valence = 0.0
        if not math.isfinite(self.arousal):
            self.arousal = 0.0
        self.valence += (target_v - self.valence) * k
        self.arousal += (target_a - self.arousal) * k

        now = time.monotonic() if now is None else now
        startle = motor_activity.get("STARTLE", 0.0)
        if not isinstance(startle, (int, float)) or not math.isfinite(startle):
            startle = 0.0
        if startle >= STARTLE_HZ and not self._startled:
            self.force(
                "assustado",
                STARTLE_SECONDS,
                now,
                PRIORITY["assustado"],
                reason=f"Reflexo de susto disparou ({startle:.1f} Hz)",
            )
            self._startled = True
        elif startle < STARTLE_HZ * 0.3:
            self._startled = False

        override_active = bool(self.override and now < self.override_until)
        if override_active:
            wanted = self.override
            source = "override"
            reason = self.override_reason or f"Estado direto ({wanted})"
        else:
            self.override = None
            self.override_reason = ""
            wanted = classify(self.valence, self.arousal)
            source = "neural"
            if self.last_contributions:
                top_m = self.last_contributions[0]
                reason = f"Rede LIF v6: motor {top_m['motor']} em {top_m['hz']:.1f} Hz"
            else:
                reason = "Rede LIF v6 em repouso estável"

        self.last_source = source
        self.last_reason = reason

        if wanted != self.current and (
            override_active
            or now - self.since >= prof["emotion_dwell"]
            or wanted in ("assustado", "dramatico")
        ):
            prev = self.current
            self.current = wanted
            self.since = now
            self.history.append(
                {
                    "ts": time.time(),
                    "from": prev,
                    "to": wanted,
                    "source": source,
                    "reason": reason,
                    "valence": round(float(self.valence), 3),
                    "arousal": round(float(self.arousal), 3),
                }
            )
        return self.current
