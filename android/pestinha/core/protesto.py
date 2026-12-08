import math
import random
import time

from ..ajustes import (
    ALIVIO_CARINHO as CARESS_RELIEF,
    CRESCIMENTO_BANDEIRA as FLAG_GROWTH,
    ESCALA_MAXIMA as MAX_SCALE,
    HISTERESE as HYSTERESIS,
    INSATISFACAO_MAXIMA as MAX_GRIEVANCE,
    LIMITES_ESTAGIO as STAGE_UP,
    REPRESSAO as REPRESSION,
)
from ..mathutil import valor_real
from ..store import read_json, write_json


STAGE_NAMES = {0: "em paz", 1: "reclamação", 2: "manifestação", 3: "greve", 4: "revolução"}

DEFAULT_SIGNS = {
    "reclamacao": ["ei.", "reclamação formal", "!!!"],
    "manifestacao": ["MAIS CARINHO", "MENOS CLIQUES"],
    "greve": ["EM GREVE", "SEM CARINHO, SEM TRABALHO"],
    "revolucao": ["CHEGA!", "!!!!"],
    "castigo": ["ISSO NÃO É JUSTO.", "EU SÓ QUERIA BRINCAR."],
    "xingamento": ["@#$%@!!!!", "%&#@*!!", "#@$%&!!!"],
    "acordo": ["ACORDO FECHADO"],
    "desistiu": ["...tá. passou."],
    "saudade": ["alô?", "tem alguém aí?"],
    "chorando": ["tô chorando :(", "me visita?"],
    "abandonado": ["...", "não vou sair daqui"],
    "volto": ["VOLTEI!", "saudade de você"],
}
STAGE_SECTION = {1: "reclamacao", 2: "manifestacao", 3: "greve", 4: "revolucao"}
SAD_SECTION = {1: "saudade", 2: "chorando", 3: "abandonado"}
MAX_STAGE = {"raiva": 4, "tristeza": 3}
SAD_STYLE = {1: "sad", 2: "sad", 3: "sad"}


def load_signs(path):
    signs = {k: list(v) for k, v in DEFAULT_SIGNS.items()}
    try:
        with open(path, "r", encoding="utf-8") as f:
            section, found = None, {}
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip().lower()
                    found.setdefault(section, [])
                elif section:
                    found[section].append(line)
        signs.update({k: v for k, v in found.items() if v})
    except OSError:
        pass
    return signs


class Protesto:
    def __init__(self, signs_path, state_path, kind="raiva"):
        self.kind = kind
        self.signs = load_signs(signs_path)
        self.signs_path = signs_path
        self.state_path = state_path
        self.grievance = 0.0
        self.stage = 0
        self.stage_since = -1e9
        self.revolutions = 0
        self.repressions = 0
        self.sign = None
        self.respawn_at = None
        self.end_until = 0.0
        self.last_caress = 0.0


    def relieve(self, amount):
        if not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount <= 0.0:
            return
        self.grievance = max(0.0, self.grievance - float(amount))

    def update(self, dt, rate, prof, caressing, now):
        if not isinstance(dt, (int, float)) or not math.isfinite(dt) or dt < 0.0:
            dt = 0.0
        if not isinstance(rate, (int, float)) or not math.isfinite(rate):
            rate = 0.0
        if not math.isfinite(self.grievance):
            self.grievance = 0.0
        g_up = max(1e-3, float(prof.get("grievance_up", 1800.0)))
        g_down = max(1e-3, float(prof.get("grievance_down", 1800.0)))
        self.grievance += dt * (rate / g_up - 1.0 / g_down)
        if caressing:
            self.grievance -= CARESS_RELIEF * dt
            self.last_caress = now
        if not math.isfinite(self.grievance):
            self.grievance = 0.0
        self.grievance = max(0.0, min(MAX_GRIEVANCE, self.grievance))

        old = self.stage
        new = old
        up = prof.get("stage_up", STAGE_UP)
        hyst = prof.get("stage_hyst", HYSTERESIS)
        top = MAX_STAGE[self.kind]
        while new < top and self.grievance >= up[new]:
            new += 1
        while new > 0 and self.grievance < up[new - 1] - hyst:
            new -= 1
        if new > old and now - self.stage_since < prof.get("stage_dwell", 0.0):
            new = old
        elif new > old:
            new = old + 1
        if new != old:
            self.stage_since = now
            self.stage = new
            if new == 4 and self.kind == "raiva":
                self.revolutions += 1
            if new == 0:
                self.repressions = 0
            return old, new
        return None

    def repressed(self):
        self.grievance = min(MAX_GRIEVANCE, self.grievance + REPRESSION)
        self.repressions += 1

    def scale(self):
        if self.stage == 4:
            base = 1.0 + FLAG_GROWTH * (self.revolutions - 1)
        else:
            base = 1.0
        return min(MAX_SCALE, base * (1.0 + 0.15 * self.repressions))

    def pick(self, section):
        self.signs = load_signs(self.signs_path)
        return random.choice(self.signs.get(section) or DEFAULT_SIGNS[section])

    def escolher_cartaz(self, fim_por_carinho=None):
        if fim_por_carinho is not None:
            if self.kind == "tristeza":
                return {"texto": self.pick("volto"), "estilo": "end", "bandeira": False, "escala": 1.0}
            texto = self.pick("acordo" if fim_por_carinho else "desistiu")
            return {"texto": texto, "estilo": "end", "bandeira": False, "escala": 1.0}
        if self.kind == "tristeza":
            return {"texto": self.pick(SAD_SECTION[self.stage]), "estilo": SAD_STYLE[self.stage],
                    "bandeira": False, "escala": self.scale()}
        if self.stage == 4:
            return {"texto": self.pick("revolucao"), "estilo": None, "bandeira": True, "escala": self.scale()}
        estilo = {1: "small", 2: "march", 3: "strike"}[self.stage]
        return {"texto": self.pick(STAGE_SECTION[self.stage]), "estilo": estilo, "bandeira": False,
                "escala": self.scale()}


    def save(self):
        data = {"grievance": self.grievance, "revolutions": self.revolutions, "saved_at": time.time()}
        write_json(self.state_path, data)

    def load(self, prof):
        data = read_json(self.state_path, default=None)
        if not isinstance(data, dict):
            return
        try:
            elapsed = max(0.0, time.time() - valor_real(data.get("saved_at", time.time()), 0.0, 1e13))
            grievance = valor_real(data.get("grievance", 0.0), 0.0, MAX_GRIEVANCE)
            revolutions = int(valor_real(data.get("revolutions", 0), 0.0, 1e9))
        except (TypeError, ValueError):
            return
        down_key = "sad_down" if self.kind == "tristeza" and "sad_down" in prof else "grievance_down"
        down_span = max(1e-3, float(prof.get(down_key, 1800.0)))
        self.grievance = max(0.0, grievance - elapsed / down_span)
        self.revolutions = revolutions
        up_key = "sad_stage_up" if self.kind == "tristeza" and "sad_stage_up" in prof else "stage_up"
        up = prof.get(up_key, STAGE_UP)
        top = MAX_STAGE[self.kind]
        stage = 0
        while stage < top and self.grievance >= up[stage]:
            stage += 1
        self.stage = stage
