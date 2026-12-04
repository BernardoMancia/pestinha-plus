import math

from ..store import read_json, write_json

WINDOW = 1.5
JANELAS = {
    "PLACA": 4.0,
    "TRUQUE": 6.0,
    "PIADA": 5.0,
    "JOGO": 5.0,
    "CARINHO_RAPIDO": 3.0,
    "MADRUGADA": 8.0,
}
MIN_V = 0.0
MAX_V = 1.0


class Conditioning:
    def __init__(self, path=None, rate=0.12):
        self.path = path
        self.rate = rate
        self.V = {
            "PRESS": 0.0,
            "APPROACH": 0.0,
            "PLACA": 0.0,
            "CARINHO_RAPIDO": 0.0,
            "JOGO": 0.0,
            "PIADA": 0.0,
            "TRUQUE": 0.0,
            "MADRUGADA": 0.0,
        }
        self.active = {}
        self.ended = []

    def set_cue(self, cue, on, now):
        if on and cue not in self.active:
            self.active[cue] = {"start": now, "hit": False}
        elif not on and cue in self.active:
            info = self.active.pop(cue)
            self.ended.append([cue, now, info["hit"]])

    def outcome(self, now, cues=("PRESS", "APPROACH")):
        for cue, info in self.active.items():
            if cue in cues:
                info["hit"] = True
        for ep in self.ended:
            if ep[0] in cues and now - ep[1] <= JANELAS.get(ep[0], WINDOW):
                ep[2] = True

    def tick(self, now):
        still = []
        for ep in self.ended:
            cue, end, hit = ep
            if now - end < JANELAS.get(cue, WINDOW):
                still.append(ep)
                continue
            lam = 1.0 if hit else 0.0
            v = self.V.get(cue, 0.0)
            self.V[cue] = min(MAX_V, max(MIN_V, v + self.rate * (lam - v)))
        self.ended = still

    def expectancy(self):
        return {cue: self.V.get(cue, 0.0) for cue in self.active}

    def strength(self, cues=("PRESS", "APPROACH")):
        return max((v for cue, v in self.expectancy().items() if cue in cues), default=0.0)

    def save(self):
        if self.path is None:
            return
        write_json(self.path, {"V": self.V})

    def load(self):
        if self.path is None:
            return
        data = read_json(self.path, default=None)
        if isinstance(data, dict) and isinstance(data.get("V"), dict):
            for cue, v in data["V"].items():
                if cue in self.V and isinstance(v, (int, float)) and math.isfinite(v):
                    self.V[cue] = min(MAX_V, max(MIN_V, float(v)))
