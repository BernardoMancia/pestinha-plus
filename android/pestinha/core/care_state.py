import math


class CareState:
    def __init__(self, raw=None):
        raw = raw if isinstance(raw, dict) else {}

        def number(key, default, low, high):
            value = raw.get(key, default)
            return max(low, min(high, float(value))) if type(value) in (int, float) and math.isfinite(value) else default

        self.hunger = number("hunger", 0.2, 0.0, 1.0)
        self.illness = number("illness", 0.0, 0.0, 1.0)
        self.temperature = number("temperature", 0.0, -1.0, 1.0)
        self.ambient = number("ambient", 0.0, -1.0, 1.0)

    def tick(self, seconds):
        if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
            return
        self.hunger = min(1.0, self.hunger + seconds / 7200.0)
        self.temperature += (self.ambient - self.temperature) * min(1.0, seconds / 300.0)
        if self.hunger > 0.85 or abs(self.temperature) > 0.8:
            self.illness = min(1.0, self.illness + seconds / 18000.0)
        else:
            self.illness = max(0.0, self.illness - seconds / 36000.0)

    def act(self, action):
        if action == "feed":
            self.hunger = max(0.0, self.hunger - 0.35)
            return "Lanchinho servido!"
        if action == "snack":
            self.hunger = max(0.0, self.hunger - 0.22)
            self.illness = max(0.0, self.illness - 0.08)
            return "Nhac! Petisco delicioso!"
        if action == "treat":
            self.illness = max(0.0, self.illness - 0.30)
            return "Cuidado e descanso. É uma simulação, não orientação médica."
        if action == "warm":
            self.ambient = 0.0
            self.temperature = min(0.0, self.temperature + 0.4) if self.temperature < 0 else self.temperature
            return "Cobertor preparado."
        if action == "cool":
            self.ambient = 0.0
            self.temperature = max(0.0, self.temperature - 0.4) if self.temperature > 0 else self.temperature
            return "Uma sombra e uma brisa."
        if action in ("cold", "hot", "mild"):
            self.ambient = {"cold": -0.9, "hot": 0.9, "mild": 0.0}[action]
            return "Clima de brincadeira ajustado. Não é um sensor do aparelho."
        return None

    def comfort_label(self):
        if self.temperature < -0.3:
            return "frio"
        if self.temperature > 0.3:
            return "calor"
        return "confortável"

    def snapshot(self):
        return {
            "hunger": self.hunger,
            "illness": self.illness,
            "temperature": self.temperature,
            "ambient": self.ambient,
        }
