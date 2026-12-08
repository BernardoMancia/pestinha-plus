import time

from ..mathutil import clamp, valor_real
from ..store import read_json, write_json

SLEEP_BELOW = 0.18
WAKE_ABOVE = 0.6
BORED_BELOW = 0.35
LONELY_ABOVE = 0.5
TIRED_BELOW = 0.5
TEDIO_PRESO = 3.0
CARENCIA_PRESO = 2.0
ENGAGED_LEVEL = 0.6
ENGAGED_RISE_S = 20.0

STIMULUS = {
    "app": 0.08,
    "novelty": 0.2,
    "poke": 0.15,
    "drag": 0.2,
    "throw": 0.35,
    "mischief": 0.25,
    "caress": 0.08,
    "care": 0.14,
    "snack": 0.18,
    "chat": 0.22,
    "play": 0.25,
    "dance": 0.20,
    "poll": 0.22,
}
CONTACT = {
    "poke": 0.15,
    "drag": 0.1,
    "throw": 0.1,
    "caress": 0.30,
    "dismiss": 0.05,
    "care": 0.22,
    "snack": 0.22,
    "chat": 0.22,
    "play": 0.18,
    "joke": 0.15,
    "dance": 0.15,
    "poll": 0.22,
    "petos": 0.10,
}


class Drives:
    def __init__(self):
        self.energy = 1.0
        self.stimulation = 0.6
        self.contact = 0.0


    def stimulate(self, kind, scale=1.0):
        self.stimulation = clamp(self.stimulation + STIMULUS.get(kind, 0.0) * scale)

    def touched(self, kind, scale=1.0):
        self.contact = clamp(self.contact - CONTACT.get(kind, 0.0) * scale)


    def update(self, dt, prof, asleep, moving, arousal, user_away, engaged=False, preso=False, visitado=False):
        if asleep:
            self.energy = clamp(self.energy + dt / prof["sleep_recover"])
        else:
            effort = 1.0 + 1.5 * moving + max(0.0, arousal)
            self.energy = clamp(self.energy - dt * effort / prof["energy_span"])
        if engaged and not asleep:
            self.stimulation += (ENGAGED_LEVEL - self.stimulation) * min(1.0, dt / ENGAGED_RISE_S)
        else:
            tedio = TEDIO_PRESO if preso else 1.0
            self.stimulation = clamp(self.stimulation - dt * tedio / prof["stim_decay"])
        if asleep:
            falta = 0.0
        else:
            falta = 0.3 if user_away else (CARENCIA_PRESO if preso and not visitado else 1.0)
        self.contact = clamp(self.contact + dt / prof["contact_span"] * falta)

    def channels(self):
        return {
            "BOREDOM": clamp((BORED_BELOW - self.stimulation) / BORED_BELOW),
            "LONELY": clamp((self.contact - LONELY_ABOVE) / (1.0 - LONELY_ABOVE)),
            "FATIGUE": clamp((TIRED_BELOW - self.energy) / TIRED_BELOW),
        }

    def sleepy(self):
        return self.energy < SLEEP_BELOW

    def rested(self):
        return self.energy >= WAKE_ABOVE

    def describe(self):
        return f"energia {self.energy:.2f}  estimulação {self.stimulation:.2f}  contato {self.contact:.2f}"


    def save(self, path):
        data = {"energy": self.energy, "stimulation": self.stimulation,
                "contact": self.contact, "saved_at": time.time()}
        write_json(path, data)

    def load(self, path, prof):
        data = read_json(path, default=None)
        if not isinstance(data, dict):
            return False
        try:
            elapsed = max(0.0, time.time() - valor_real(data.get("saved_at", time.time()), 0.0, 1e13))
            energy = valor_real(data.get("energy", 1.0), 0.0, 1.0)
            stimulation = valor_real(data.get("stimulation", 0.6), 0.0, 1.0)
            contact = valor_real(data.get("contact", 0.0), 0.0, 1.0)
        except (TypeError, ValueError):
            return False
        self.energy = clamp(energy + elapsed / prof["sleep_recover"])
        self.stimulation = clamp(stimulation - elapsed / prof["stim_decay"])
        offline_cap = max(contact, 0.45)
        self.contact = min(offline_cap, clamp(contact + 0.15 * elapsed / prof["contact_span"]))
        return True
