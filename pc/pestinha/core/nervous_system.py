from ..log import log
import math
import time
from collections import deque
from abc import ABC, abstractmethod

import numpy as np

from ..mathutil import valor_real
from ..store import read_json, write_json


SENSORY_SPEC = {
    "MOTION":  (12, 120.0, 0.0004,   600.0),
    "TYPING":  (12,  60.0, 0.00007, 1200.0),
    "NOVELTY": (12, 100.0, 0.0004,   900.0),
    "SILENCE": (12,  40.0, 0.0,        1.0),
    "WORK":    (12,  40.0, 0.00007, 1200.0),
    "PLAY":    (12,  60.0, 0.00010,  900.0),
    "SOUND":   (12,  40.0, 0.00007, 1200.0),
    "SOCIAL":  (12,  50.0, 0.00008,  900.0),
    "WEB":     (12,  50.0, 0.00008,  900.0),
    "FATIGUE": (12,  40.0, 0.0,        1.0),
    "POKE":    (12,  80.0, 0.0009,   150.0),
    "DRAG":    (12,  60.0, 0.0002,   600.0),
    "DISMISS": (12,  80.0, 0.00005, 1800.0),
    "LONELY":  (12,  40.0, 0.0,        1.0),
    "CARESS":  (12,  60.0, 0.0,        1.0),
    "ANTICIPATE": (12, 80.0, 0.0,      1.0),
    "TOY_NEAR": (12,  40.0, 0.0,       1.0),
    "TOY_TAKEN": (12, 80.0, 0.0002,  600.0),
    "THROW":   (12,  80.0, 0.0008,   300.0),
    "IMPACT":  (12, 100.0, 0.0002,   600.0),
    "BOREDOM": (12,  60.0, 0.0,        1.0),
    "PEDIDO":  (12,  60.0, 0.0,        1.0),
    "PRESO":   (12,  40.0, 0.0004,   900.0),
    "LEMBRA_FUGA": (12, 40.0, 0.0,     1.0),
    "RECUSA":  (12,  80.0, 0.0,        1.0),
    "PLACA":   (12,  30.0, 0.0001,  1200.0),
    "ANTECIPA_PLACA": (12, 80.0, 0.0,  1.0),
    "VISITA":  (12,  60.0, 0.0,        1.0),
    "RECEIO":  (12,  40.0, 0.0,        1.0),
    "RANCOR":  (12,  40.0, 0.0,        1.0),
    "HUMOR":   (12,  85.0, 0.0001,   900.0),
    "TRUQUE":  (12,  75.0, 0.0,        1.0),
    "ROTINA":  (12,  55.0, 0.0,        1.0),
    "MADRUGADA": (12, 45.0, 0.0,       1.0),
    "JOGO_ATIVO": (12, 80.0, 0.00008, 900.0),
    "CONQUISTA": (12, 95.0, 0.0,       1.0),
    "MEDIA_MUSIC": (12, 85.0, 0.00008, 900.0),
    "MEDIA_VIDEO": (12, 70.0, 0.00010, 900.0),
    "MEDIA_VOICE": (12, 80.0, 0.00012, 600.0),
    "SCREEN_SCENE": (12, 75.0, 0.00015, 600.0),
    "CURSOR_PLAY": (12, 90.0, 0.00020, 450.0),
}


PLASTIC_POSTS = {
    "PLAYFUL": 1.0,
    "CALM": 1.0,
    "WIT": 1.0,
    "DOPAMINE": 1.0,
    "HIPPO": 0.85,
    "EMPATHY": 0.9,
    "FRUSTRATION": -1.0,
    "GLOOM": -1.0,
}
INTER_PLASTIC_POOLS = ("ASSOC", "HIPPO", "WIT", "PLAYFUL", "CALM", "CURIOUS")
PLASTIC_DENSITY = 0.65
INTER_PLASTIC_DENSITY = 0.55
LEARN_MIN, LEARN_MAX = -0.05, 0.08
INTER_LEARN_MIN, INTER_LEARN_MAX = -0.025, 0.045
ELIGIBILITY_TAU = 4.0
LEARNED_VERSION = 4


INTER_SPEC = [
    ("ALERT",   "exc", 36,  20.0, 0.030, 1.5, (0.28, 0.08)),
    ("FOCUS",   "exc", 36, 120.0, 0.020, 2.0, (0.28, 0.24)),
    ("CURIOUS", "exc", 36,  80.0, 0.020, 2.0, (0.28, 0.40)),
    ("PLAYFUL", "exc", 32,  60.0, 0.020, 2.0, (0.28, 0.56)),
    ("CALM",    "exc", 32, 300.0, 0.010, 3.0, (0.48, 0.20)),
    ("TIRED",   "exc", 28, 400.0, 0.010, 3.0, (0.48, 0.44)),
    ("QUIET",   "inh", 28,  30.0, 0.000, 1.0, (0.48, 0.68)),
    ("INHIB",   "inh", 48,  10.0, 0.000, 1.0, (0.42, 0.90)),
    ("FRUSTRATION", "exc", 28, 300.0, 0.010, 3.0, (0.68, 0.30)),
    ("GLOOM",   "exc", 28, 400.0, 0.010, 4.0, (0.68, 0.56)),
    ("DOPAMINE", "exc", 28, 70.0, 0.015, 2.5, (0.38, 0.74)),
    ("HIPPO",   "exc", 32, 160.0, 0.012, 3.5, (0.56, 0.12)),
    ("WIT",     "exc", 28,  65.0, 0.018, 2.0, (0.56, 0.82)),
    ("ASSOC",   "exc", 28, 110.0, 0.015, 2.5, (0.64, 0.16)),
    ("EMPATHY", "exc", 20, 220.0, 0.010, 3.0, (0.64, 0.78)),
    ("IMPULSE_CTRL", "inh", 20, 24.0, 0.000, 1.2, (0.56, 0.92)),
]


MOTOR_SPEC = [
    ("STARTLE", 18, 25.0, 0.060, 1.0),
    ("WATCH",   18, 50.0, 0.040, 3.0),
    ("WANDER",  18, 50.0, 0.050, 3.0),
    ("CHEER",   18, 50.0, 0.040, 3.0),
    ("SETTLE",  18, 60.0, 0.030, 4.0),
    ("DROWSE",  18, 80.0, 0.020, 5.0),
    ("ANGRY",   18, 50.0, 0.030, 4.0),
    ("SAD",     18, 80.0, 0.020, 5.0),
    ("SENTAR",  18, 60.0, 0.030, 4.0),
    ("FUGIR",   18, 40.0, 0.030, 4.0),
    ("CARTAZ",  18, 60.0, 0.030, 4.0),
    ("CANTO",   18, 80.0, 0.020, 5.0),
    ("TRAVESSURA", 18, 60.0, 0.030, 4.0),
    ("PAPEL",   18, 60.0, 0.030, 4.0),
    ("ACEITAR", 18, 80.0, 0.020, 4.0),
    ("DANCAR",  18, 55.0, 0.035, 3.0),
    ("BRINCAR_NINJA", 18, 45.0, 0.035, 3.0),
    ("PIADA",   18, 65.0, 0.030, 3.5),
    ("HIDE_BEHIND", 18, 55.0, 0.035, 3.5),
    ("CURSOR_POKE", 18, 45.0, 0.040, 3.0),
]

_BASE_POOL_N = {
    "ALERT": 16,
    "FOCUS": 16,
    "CURIOUS": 16,
    "PLAYFUL": 12,
    "CALM": 12,
    "TIRED": 12,
    "QUIET": 12,
    "INHIB": 20,
    "FRUSTRATION": 12,
    "GLOOM": 12,
}


CONNECTIONS = [
    ("MOTION",  "ALERT",   0.14, 0.6),
    ("NOVELTY", "ALERT",   0.06, 0.6),
    ("TYPING",  "ALERT",   0.02, 0.6),
    ("PLAY",    "ALERT",   0.03, 0.6),
    ("NOVELTY", "CURIOUS", 0.10, 0.6),
    ("WEB",     "CURIOUS", 0.06, 0.6),
    ("SOCIAL",  "CURIOUS", 0.04, 0.6),
    ("TYPING",  "FOCUS",   0.05, 0.6),
    ("WORK",    "FOCUS",   0.14, 0.6),
    ("WORK",    "CALM",    0.03, 0.6),
    ("PLAY",    "PLAYFUL", 0.08, 0.6),
    ("SOUND",   "PLAYFUL", 0.02, 0.6),
    ("SOUND",   "CALM",    0.06, 0.6),
    ("SILENCE", "CALM",    0.03, 0.6),
    ("SILENCE", "TIRED",   0.06, 0.6),
    ("SILENCE", "QUIET",   0.08, 0.6),
    ("FATIGUE", "TIRED",   0.08, 0.6),
    ("FATIGUE", "QUIET",   0.03, 0.6),
    ("POKE",    "ALERT",   0.08, 0.6),
    ("POKE",    "PLAYFUL", 0.08, 0.6),
    ("POKE",    "CURIOUS", 0.05, 0.6),
    ("DRAG",    "ALERT",   0.06, 0.6),
    ("DRAG",    "CURIOUS", 0.07, 0.6),
    ("DRAG",    "PLAYFUL", 0.05, 0.6),
    ("DRAG",    "FRUSTRATION", 0.03, 0.6),
    ("DISMISS", "FRUSTRATION", 0.12, 0.6),
    ("DISMISS", "ALERT",   0.03, 0.6),
    ("DISMISS", "GLOOM",   0.03, 0.6),
    ("LONELY",  "GLOOM",   0.08, 0.6),
    ("LONELY",  "QUIET",   0.03, 0.6),
    ("CARESS",  "CALM",    0.07, 0.6),
    ("ANTICIPATE", "ALERT",  0.12, 0.6),
    ("ANTICIPATE", "WATCH",  0.05, 0.6),
    ("TOY_NEAR", "PLAYFUL",  0.10, 0.6),
    ("TOY_NEAR", "CURIOUS",  0.06, 0.6),
    ("TOY_TAKEN", "ALERT",   0.06, 0.6),
    ("TOY_TAKEN", "FRUSTRATION", 0.10, 0.6),
    ("TOY_TAKEN", "GLOOM",   0.10, 0.6),
    ("CARESS",  "PLAYFUL", 0.05, 0.6),
    ("THROW",   "PLAYFUL", 0.08, 0.6),
    ("THROW",   "ALERT",   0.05, 0.6),
    ("THROW",   "CURIOUS", 0.03, 0.6),
    ("IMPACT",  "ALERT",   0.10, 0.6),
    ("IMPACT",  "FRUSTRATION", 0.06, 0.6),
    ("IMPACT",  "GLOOM",   0.02, 0.6),
    ("BOREDOM", "CURIOUS", 0.12, 0.6),
    ("BOREDOM", "PLAYFUL", 0.09, 0.6),

    ("TIRED",   "GLOOM",   0.03, 0.5),
    ("FRUSTRATION", "INHIB",   0.04, 0.5),
    ("FRUSTRATION", "CALM",   -0.06, 0.5),
    ("FRUSTRATION", "PLAYFUL", -0.05, 0.5),
    ("GLOOM",   "PLAYFUL", -0.06, 0.5),
    ("GLOOM",   "CURIOUS", -0.04, 0.5),
    ("PLAYFUL", "GLOOM",  -0.05, 0.5),
    ("CALM",    "FRUSTRATION", -0.03, 0.5),
    ("ALERT",   "CURIOUS", 0.05, 0.4),
    ("ALERT",   "INHIB",   0.10, 0.5),
    ("FOCUS",   "INHIB",   0.06, 0.5),
    ("CURIOUS", "INHIB",   0.06, 0.5),
    ("PLAYFUL", "INHIB",   0.06, 0.5),
    ("CALM",    "ALERT",  -0.06, 0.5),
    ("TIRED",   "ALERT",  -0.05, 0.5),
    ("TIRED",   "PLAYFUL", -0.05, 0.5),
    ("TIRED",   "CURIOUS", -0.04, 0.5),
    ("QUIET",   "FOCUS",  -0.08, 0.5),
    ("QUIET",   "ALERT",  -0.04, 0.5),
    ("QUIET",   "CURIOUS", -0.05, 0.5),
    ("INHIB",   "ALERT",  -0.04, 0.5),
    ("INHIB",   "FOCUS",  -0.03, 0.5),
    ("INHIB",   "CURIOUS", -0.03, 0.5),
    ("INHIB",   "PLAYFUL", -0.03, 0.5),

    ("ALERT",   "STARTLE", 0.50, 0.6),
    ("ALERT",   "WATCH",   0.20, 0.6),
    ("FOCUS",   "WATCH",   0.35, 0.6),
    ("FOCUS",   "WANDER", -0.20, 0.5),
    ("CURIOUS", "WANDER",  0.35, 0.6),
    ("CURIOUS", "WATCH",   0.12, 0.6),
    ("PLAYFUL", "CHEER",   0.70, 0.6),
    ("CALM",    "SETTLE",  0.50, 0.6),
    ("TIRED",   "DROWSE",  0.30, 0.6),
    ("CALM",    "DROWSE",  0.05, 0.6),
    ("INHIB",   "STARTLE", -0.08, 0.5),
    ("INHIB",   "WATCH",   -0.08, 0.5),
    ("INHIB",   "WANDER",  -0.08, 0.5),
    ("INHIB",   "CHEER",   -0.08, 0.5),
    ("FRUSTRATION", "ANGRY", 0.55, 0.6),
    ("ALERT",   "ANGRY",   0.05, 0.6),
    ("GLOOM",   "SAD",     0.45, 0.6),
    ("INHIB",   "ANGRY",  -0.04, 0.5),

    ("PEDIDO",  "SENTAR",  0.55, 0.6),
    ("PEDIDO",  "FOCUS",   0.12, 0.6),
    ("FOCUS",   "SENTAR",  0.45, 0.6),
    ("PLAYFUL", "SENTAR", -0.40, 0.6),
    ("CURIOUS", "SENTAR", -0.25, 0.6),
    ("FRUSTRATION", "SENTAR", -0.35, 0.6),
    ("GLOOM",   "SENTAR", -0.60, 0.6),
    ("ALERT",   "SENTAR", -0.10, 0.5),
    ("RECUSA",  "FRUSTRATION", 0.25, 0.6),
    ("RECUSA",  "GLOOM",   0.05, 0.5),
    ("PRESO",   "FRUSTRATION", 0.10, 0.6),
    ("PRESO",   "ALERT",   0.04, 0.6),
    ("PRESO",   "SENTAR",  -0.30, 0.6),
    ("FRUSTRATION", "FUGIR", 0.35, 0.6),
    ("LEMBRA_FUGA", "FUGIR", 0.30, 0.6),
    ("CALM",    "FUGIR",  -0.30, 0.5),
    ("FRUSTRATION", "CARTAZ", 0.25, 0.6),
    ("CALM",    "CARTAZ", -0.20, 0.5),
    ("GLOOM",   "CANTO",   0.50, 0.6),
    ("TIRED",   "CANTO",   0.05, 0.5),
    ("BOREDOM", "TRAVESSURA", 0.30, 0.6),
    ("CURIOUS", "TRAVESSURA", 0.20, 0.6),
    ("PLAYFUL", "TRAVESSURA", 0.12, 0.6),
    ("CALM",    "TRAVESSURA", -0.30, 0.5),
    ("GLOOM",   "TRAVESSURA", -0.50, 0.5),
    ("FRUSTRATION", "PAPEL", 0.40, 0.6),
    ("CALM",    "PAPEL",  -0.40, 0.5),

    ("PLACA",   "TRAVESSURA", -0.60, 0.6),
    ("PLACA",   "ALERT",   0.02, 0.6),
    ("ANTECIPA_PLACA", "FUGIR", 0.15, 0.6),
    ("ANTECIPA_PLACA", "ALERT", 0.12, 0.6),
    ("RANCOR",  "SENTAR", -0.30, 0.6),
    ("RANCOR",  "TRAVESSURA", 0.15, 0.6),
    ("RANCOR",  "FRUSTRATION", 0.04, 0.6),
    ("CALM",    "ACEITAR", 0.45, 0.6),
    ("CARESS",  "ACEITAR", 0.30, 0.6),
    ("VISITA",  "ACEITAR", 0.08, 0.6),
    ("FRUSTRATION", "ACEITAR", -0.40, 0.6),
    ("RANCOR",  "ACEITAR", -0.20, 0.6),
    ("VISITA",  "WATCH",   0.20, 0.6),
    ("VISITA",  "CALM",    0.05, 0.6),
    ("VISITA",  "GLOOM",  -0.10, 0.6),
    ("RECEIO",  "FUGIR",  -0.40, 0.6),
    ("RECEIO",  "GLOOM",   0.04, 0.6),
    ("CARTAZ",  "FRUSTRATION", -0.20, 0.6),
    ("BOREDOM", "FUGIR",   0.15, 0.6),
]

CORTICAL_CONNECTIONS = [
    ("HUMOR", "WIT", 0.14, 0.78),
    ("HUMOR", "DOPAMINE", 0.09, 0.75),
    ("HUMOR", "PLAYFUL", 0.05, 0.72),
    ("TRUQUE", "HIPPO", 0.14, 0.78),
    ("TRUQUE", "ASSOC", 0.10, 0.75),
    ("TRUQUE", "DOPAMINE", 0.08, 0.72),
    ("ROTINA", "HIPPO", 0.12, 0.78),
    ("ROTINA", "ASSOC", 0.08, 0.75),
    ("ROTINA", "CALM", 0.03, 0.68),
    ("MADRUGADA", "WIT", 0.06, 0.72),
    ("MADRUGADA", "TIRED", 0.05, 0.70),
    ("MADRUGADA", "HIPPO", 0.04, 0.68),
    ("JOGO_ATIVO", "DOPAMINE", 0.11, 0.76),
    ("JOGO_ATIVO", "WIT", 0.08, 0.75),
    ("JOGO_ATIVO", "PLAYFUL", 0.06, 0.72),
    ("CONQUISTA", "DOPAMINE", 0.16, 0.80),
    ("CONQUISTA", "EMPATHY", 0.08, 0.75),
    ("CONQUISTA", "HIPPO", 0.08, 0.74),

    ("CARESS", "DOPAMINE", 0.09, 0.72),
    ("CARESS", "EMPATHY", 0.10, 0.75),
    ("VISITA", "EMPATHY", 0.08, 0.72),
    ("NOVELTY", "HIPPO", 0.08, 0.72),
    ("NOVELTY", "ASSOC", 0.06, 0.70),
    ("WORK", "HIPPO", 0.05, 0.70),
    ("PLAY", "DOPAMINE", 0.07, 0.72),
    ("PLAY", "WIT", 0.06, 0.72),
    ("SOUND", "WIT", 0.05, 0.70),
    ("BOREDOM", "WIT", 0.06, 0.70),
    ("SOCIAL", "EMPATHY", 0.06, 0.70),

    ("PLAYFUL", "WIT", 0.05, 0.70),
    ("CURIOUS", "ASSOC", 0.06, 0.72),
    ("FOCUS", "ASSOC", 0.05, 0.72),
    ("CALM", "EMPATHY", 0.04, 0.70),
    ("ALERT", "HIPPO", 0.04, 0.68),
    ("DOPAMINE", "HIPPO", 0.06, 0.75),
    ("DOPAMINE", "WIT", 0.07, 0.75),
    ("DOPAMINE", "ASSOC", 0.05, 0.72),
    ("HIPPO", "ASSOC", 0.06, 0.78),
    ("ASSOC", "HIPPO", 0.05, 0.78),
    ("ASSOC", "WIT", 0.06, 0.76),
    ("WIT", "ASSOC", 0.05, 0.76),
    ("EMPATHY", "ASSOC", 0.04, 0.72),
    ("ASSOC", "EMPATHY", 0.04, 0.72),
    ("WIT", "DOPAMINE", 0.04, 0.70),
    ("EMPATHY", "DOPAMINE", 0.04, 0.70),
    ("HIPPO", "IMPULSE_CTRL", 0.05, 0.72),
    ("ASSOC", "IMPULSE_CTRL", 0.06, 0.75),
    ("WIT", "IMPULSE_CTRL", 0.05, 0.72),
    ("DOPAMINE", "IMPULSE_CTRL", 0.06, 0.72),
    ("IMPULSE_CTRL", "WIT", -0.04, 0.72),
    ("IMPULSE_CTRL", "ASSOC", -0.04, 0.72),
    ("IMPULSE_CTRL", "HIPPO", -0.03, 0.70),
    ("IMPULSE_CTRL", "DOPAMINE", -0.04, 0.72),

    ("WIT", "DANCAR", 0.36, 0.76),
    ("DOPAMINE", "DANCAR", 0.32, 0.76),
    ("PLAYFUL", "DANCAR", 0.18, 0.72),
    ("SOUND", "DANCAR", 0.14, 0.72),
    ("WIT", "BRINCAR_NINJA", 0.32, 0.76),
    ("CURIOUS", "BRINCAR_NINJA", 0.20, 0.72),
    ("ASSOC", "BRINCAR_NINJA", 0.24, 0.74),
    ("BOREDOM", "BRINCAR_NINJA", 0.16, 0.72),
    ("WIT", "PIADA", 0.40, 0.78),
    ("HIPPO", "PIADA", 0.26, 0.76),
    ("EMPATHY", "PIADA", 0.18, 0.72),
    ("HUMOR", "PIADA", 0.24, 0.76),
    ("IMPULSE_CTRL", "DANCAR", -0.06, 0.65),
    ("IMPULSE_CTRL", "BRINCAR_NINJA", -0.06, 0.65),
    ("IMPULSE_CTRL", "PIADA", -0.05, 0.65),

    ("MEDIA_MUSIC", "PLAYFUL", 0.07, 0.74),
    ("MEDIA_MUSIC", "CALM", 0.05, 0.72),
    ("MEDIA_MUSIC", "WIT", 0.08, 0.74),
    ("MEDIA_MUSIC", "DOPAMINE", 0.09, 0.74),
    ("MEDIA_MUSIC", "DANCAR", 0.24, 0.76),
    ("MEDIA_VIDEO", "CURIOUS", 0.08, 0.74),
    ("MEDIA_VIDEO", "FOCUS", 0.05, 0.72),
    ("MEDIA_VIDEO", "WIT", 0.06, 0.72),
    ("MEDIA_VOICE", "CURIOUS", 0.09, 0.75),
    ("MEDIA_VOICE", "EMPATHY", 0.08, 0.74),
    ("MEDIA_VOICE", "WIT", 0.09, 0.74),
    ("MEDIA_VOICE", "HIPPO", 0.07, 0.72),
    ("SCREEN_SCENE", "CURIOUS", 0.08, 0.74),
    ("SCREEN_SCENE", "ASSOC", 0.07, 0.74),
    ("SCREEN_SCENE", "WIT", 0.07, 0.72),
    ("CURSOR_PLAY", "PLAYFUL", 0.10, 0.75),
    ("CURSOR_PLAY", "WIT", 0.08, 0.74),
    ("CURSOR_PLAY", "DOPAMINE", 0.08, 0.74),
    ("CURSOR_PLAY", "CURSOR_POKE", 0.34, 0.78),
    ("PLAYFUL", "CURSOR_POKE", 0.20, 0.74),
    ("CURIOUS", "CURSOR_POKE", 0.16, 0.72),
    ("WIT", "CURSOR_POKE", 0.24, 0.74),
    ("DOPAMINE", "CURSOR_POKE", 0.20, 0.74),
    ("ALERT", "HIDE_BEHIND", 0.26, 0.74),
    ("GLOOM", "HIDE_BEHIND", 0.28, 0.74),
    ("FRUSTRATION", "HIDE_BEHIND", 0.16, 0.72),
    ("ASSOC", "HIDE_BEHIND", 0.14, 0.70),
    ("CALM", "HIDE_BEHIND", -0.10, 0.65),
    ("IMPULSE_CTRL", "HIDE_BEHIND", -0.05, 0.65),
    ("IMPULSE_CTRL", "CURSOR_POKE", -0.06, 0.65),
]

DECISION_MOTORS = {"SENTAR", "FUGIR", "CARTAZ", "CANTO", "TRAVESSURA", "PAPEL", "ACEITAR"}
EXPRESSIVE_MOTORS = {"DANCAR", "BRINCAR_NINJA", "PIADA", "HIDE_BEHIND", "CURSOR_POKE"}
LATERAL_INHIBITION = 0.05
STARTLE_INHIBITION = 0.10

T_REF = 3
NOISE_SIGMA = 0.025
READ_TAU = 0.5
TRACE_DECAY = math.exp(-1.0 / 120.0)
RASTER_BIN_MS = 10
RASTER_BINS = 300


class Brain(ABC):
    sensory_names = []
    motor_names = []

    @abstractmethod
    def stimulate(self, intensities):
        pass

    @abstractmethod
    def step(self, dt_ms):
        pass

    @abstractmethod
    def motor_activity(self):
        pass

    @abstractmethod
    def snapshot(self):
        pass

    def save(self, path):
        pass

    def load(self, path):
        return False

    def describe(self):
        return ""


class LIFBrain(Brain):
    SEED = 7

    def __init__(self, seed=None, temperament=None, noise_seed=None):
        self.seed = self.SEED if seed is None else seed
        self.temperament = dict(temperament or {})
        rng = np.random.default_rng(self.seed)
        self.rng = np.random.default_rng(noise_seed) if noise_seed is not None else np.random.default_rng()

        self.pools = []
        self._pool_index = {}
        cursor = 0

        def add_pool(name, group, n, kind, center):
            nonlocal cursor
            pool = {
                "name": name, "group": group, "kind": kind,
                "start": cursor, "n": n, "center": center,
            }
            self._pool_index[name] = len(self.pools)
            self.pools.append(pool)
            cursor += n
            return pool

        n_sens_pools = len(SENSORY_SPEC)
        for i, (name, (n, *_rest)) in enumerate(SENSORY_SPEC.items()):
            add_pool(name, "sensory", n, "sens", (0.05, 0.03 + i * (0.94 / max(1, n_sens_pools - 1))))

        for name, kind, n, _tau, _b, _bt, center in INTER_SPEC:
            add_pool(name, "inter", n, kind, center)

        n_mot_pools = len(MOTOR_SPEC)
        for i, (name, n, *_rest) in enumerate(MOTOR_SPEC):
            add_pool(name, "motor", n, "exc", (0.95, 0.04 + i * (0.92 / max(1, n_mot_pools - 1))))

        self.N = cursor
        self.Ns = sum(p["n"] for p in self.pools if p["group"] == "sensory")
        self.Nl = self.N - self.Ns

        self.sensory_names = list(SENSORY_SPEC.keys())
        self.motor_names = [m[0] for m in MOTOR_SPEC]

        tau_m = np.full(self.N, 20.0)
        adapt_b = np.zeros(self.N)
        adapt_tau = np.full(self.N, 1.0)

        s_rate = np.zeros(self.Ns)
        s_d = np.zeros(self.Ns)
        s_tau_rec = np.ones(self.Ns)

        for name, kind, n, tau, b, bt, _c in INTER_SPEC:
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            tau_m[sl], adapt_b[sl], adapt_tau[sl] = tau, b, bt

        for name, n, tau, b, bt in MOTOR_SPEC:
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            tau_m[sl], adapt_b[sl], adapt_tau[sl] = tau, b, bt

        for name, (n, rate, d, rec) in SENSORY_SPEC.items():
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            s_rate[sl], s_d[sl], s_tau_rec[sl] = rate, d, rec

        tau_m *= rng.uniform(0.9, 1.1, self.N)

        Ns = self.Ns
        self.decay = np.exp(-1.0 / tau_m[Ns:]).astype(np.float32)
        self.adapt_b = adapt_b[Ns:].astype(np.float32)
        self.adapt_decay = np.exp(-1.0 / (adapt_tau[Ns:] * 1000.0)).astype(np.float32)

        self.s_rate = s_rate
        self.s_d = s_d
        self.s_rec = 0.001 / s_tau_rec
        self.s_tau_rec = s_tau_rec
        self.s_prob = np.zeros(Ns)

        W = np.zeros((self.N, self.N), dtype=np.float32)

        def connect(pre, post, weight, density, scaled_density=None):
            a, b = self.pool(pre), self.pool(post)
            d_eff = density if scaled_density is None else scaled_density
            mask = rng.random((a["n"], b["n"])) < d_eff
            strength = rng.lognormal(0.0, 0.25, (a["n"], b["n"]))
            strength /= np.exp(0.25 ** 2 / 2)
            block = (weight * strength * mask).astype(np.float32)
            W[a["start"]:a["start"] + a["n"], b["start"]:b["start"] + b["n"]] += block

        def base_n_for(name):
            if name in SENSORY_SPEC:
                return 6.0
            if name in _BASE_POOL_N:
                return float(_BASE_POOL_N[name])
            return 10.0

        for pre, post, weight, density in CONNECTIONS:
            if pre in SENSORY_SPEC:
                weight *= self.temperament.get(f"{pre}->{post}", self.temperament.get(post, 1.0))
            a = self.pool(pre)
            d_new = min(0.82, density + 0.18)
            mf_scale = (base_n_for(pre) * density) / (a["n"] * d_new)
            connect(pre, post, weight * mf_scale, density, scaled_density=d_new)

        for pre, post, weight, density in CORTICAL_CONNECTIONS:
            if pre in SENSORY_SPEC:
                weight *= self.temperament.get(f"{pre}->{post}", self.temperament.get(post, 1.0))
            a = self.pool(pre)
            ref_n = 6.0 if pre in SENSORY_SPEC else 14.0
            mf_scale = (ref_n * 0.6) / (a["n"] * density)
            connect(pre, post, weight * mf_scale, density, scaled_density=density)

        def motor_group(name):
            if name in DECISION_MOTORS:
                return 1
            if name in EXPRESSIVE_MOTORS:
                return 2
            return 0

        motors = [m[0] for m in MOTOR_SPEC]
        for a_name in motors:
            ga = motor_group(a_name)
            a_pool = self.pool(a_name)
            for b_name in motors:
                if a_name != b_name and ga == motor_group(b_name):
                    w_inh = -(STARTLE_INHIBITION if a_name == "STARTLE" else LATERAL_INHIBITION)
                    d_inh = 0.80
                    mf_scale = (10.0 * 0.7) / (a_pool["n"] * d_inh)
                    connect(a_name, b_name, w_inh * mf_scale, 0.7, scaled_density=d_inh)

        self.W = W
        self.W_base = W.copy()

        plastic_rng = np.random.default_rng(self.seed + 1)
        self.plastic_posts = list(PLASTIC_POSTS)
        self.post_sign = np.array([PLASTIC_POSTS[name] for name in self.plastic_posts], dtype=np.float64)
        self.plastic_masks = {}
        for c in self.sensory_names:
            a = self.pool(c)
            scale = (6.0 * 0.5) / (a["n"] * PLASTIC_DENSITY)
            for post in self.plastic_posts:
                b = self.pool(post)
                mask = plastic_rng.random((a["n"], b["n"])) < PLASTIC_DENSITY
                strength = plastic_rng.lognormal(0.0, 0.25, (a["n"], b["n"])) / np.exp(0.25 ** 2 / 2)
                self.plastic_masks[(c, post)] = (mask * strength * scale).astype(np.float32)
        self.learned = np.zeros((len(self.sensory_names), len(self.plastic_posts)), dtype=np.float64)
        self.eligibility = np.zeros(len(self.sensory_names), dtype=np.float64)
        self._levels = np.zeros(len(self.sensory_names), dtype=np.float64)

        self.inter_plastic_pools = list(INTER_PLASTIC_POOLS)
        self.inter_plastic_masks = {}
        for pre in self.inter_plastic_pools:
            a = self.pool(pre)
            scale = (14.0 * 0.5) / (a["n"] * INTER_PLASTIC_DENSITY)
            for post in self.inter_plastic_pools:
                if pre == post:
                    continue
                b = self.pool(post)
                mask = plastic_rng.random((a["n"], b["n"])) < INTER_PLASTIC_DENSITY
                strength = plastic_rng.lognormal(0.0, 0.25, (a["n"], b["n"])) / np.exp(0.25 ** 2 / 2)
                self.inter_plastic_masks[(pre, post)] = (mask * strength * scale).astype(np.float32)
        n_ip = len(self.inter_plastic_pools)
        self.inter_learned = np.zeros((n_ip, n_ip), dtype=np.float64)
        self.inter_eligibility = np.zeros(n_ip, dtype=np.float64)
        self._applied_learned = np.zeros_like(self.learned)
        self._applied_inter = np.zeros_like(self.inter_learned)
        self.consolidation_count = 0
        self.dirty = False

        self.W_lif = np.ascontiguousarray(W[:, Ns:], dtype=np.float32)
        self._n_synapses_cache = int((W != 0).sum())
        self._synapses_dirty = False

        self.v = np.zeros(self.Nl, dtype=np.float32)
        self.a = np.zeros(self.Nl, dtype=np.float32)
        self.ref = np.zeros(self.Nl, dtype=np.int16)
        self.spikes = np.zeros(self.N, dtype=np.float32)

        self.pre_gain = np.ones(self.N, dtype=np.float32)
        self.p = self.pre_gain[:Ns]

        self.trace = np.zeros(self.N, dtype=np.float32)

        onehot = np.zeros((self.N, len(self.pools)), dtype=np.float32)
        for i, p in enumerate(self.pools):
            onehot[p["start"]:p["start"] + p["n"], i] = 1.0
        self.onehot = onehot
        self.pool_sizes = np.array([p["n"] for p in self.pools], dtype=float)
        self.pool_counts = np.zeros(len(self.pools), dtype=float)
        self.pool_rate = np.zeros(len(self.pools), dtype=float)

        pos = np.zeros((self.N, 2))
        for p in self.pools:
            cx, cy = p["center"]
            idx = np.arange(p["start"], p["start"] + p["n"])
            if p["group"] == "sensory":
                for k, i in enumerate(idx):
                    pos[i] = (cx + (k % 3) * 0.015, cy - 0.02 + (k // 3) * 0.014)
            else:
                pos[idx, 0] = cx + rng.normal(0, 0.020, p["n"])
                pos[idx, 1] = cy + rng.normal(0, 0.022, p["n"])
        self.pos = np.clip(pos, 0.01, 0.99)

        kind = np.zeros(self.N, dtype=int)
        for p in self.pools:
            sl = slice(p["start"], p["start"] + p["n"])
            if p["group"] == "sensory":
                kind[sl] = 0
            elif p["group"] == "motor":
                kind[sl] = 3
            else:
                kind[sl] = 2 if p["kind"] == "inh" else 1
        self.kind = kind

        self.time_ms = 0.0

        self.recording = False
        self.raster = deque(maxlen=RASTER_BINS)
        self._bin = np.zeros(self.N, dtype=bool)


    @property
    def n_synapses(self) -> int:
        if self._synapses_dirty:
            self._n_synapses_cache = int((self.W != 0).sum())
            self._synapses_dirty = False
        return self._n_synapses_cache

    def pool(self, name):
        return self.pools[self._pool_index[name]]


    def stimulate(self, intensities):
        self.s_prob[:] = 0.0
        for k, name in enumerate(self.sensory_names):
            raw = intensities.get(name, 0.0)
            try:
                level = float(raw)
            except (TypeError, ValueError):
                level = 0.0
            if not math.isfinite(level):
                level = 0.0
            level = 0.0 if level < 0 else 1.0 if level > 1 else level
            self._levels[k] = level
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            self.s_prob[sl] = self.s_rate[sl] * level * 0.001

    def _substep(self):
        rng = self.rng
        Ns = self.Ns

        active = np.flatnonzero(self.spikes)
        v = self.v
        v *= self.decay
        if active.size:
            v += self.pre_gain[active] @ self.W_lif[active]
        v += np.float32(NOISE_SIGMA) * rng.standard_normal(self.Nl, dtype=np.float32)

        in_ref = self.ref > 0
        v[in_ref] = 0.0
        self.ref[in_ref] -= 1
        np.maximum(v, np.float32(-0.5), out=v)

        fired = v >= (np.float32(1.0) + self.a)
        v[fired] = 0.0
        self.ref[fired] = T_REF
        self.a *= self.adapt_decay
        self.a[fired] += self.adapt_b[fired]

        s_fired = rng.random(Ns) < self.s_prob

        self.p[s_fired] *= (1.0 - self.s_d[s_fired]).astype(np.float32)
        self.p += ((1.0 - self.p) * self.s_rec).astype(np.float32)

        self.spikes[:Ns] = s_fired
        self.spikes[Ns:] = fired

        self.trace *= np.float32(TRACE_DECAY)
        self.trace[self.spikes > 0] = 1.0
        new_active = np.flatnonzero(self.spikes)
        if new_active.size:
            self.pool_counts += self.onehot[new_active].sum(axis=0)

    def step(self, dt_ms):
        n = int(max(1, min(400, round(dt_ms))))
        for i in range(n):
            self._substep()
            if self.recording:
                self._bin |= self.spikes > 0
                if (self.time_ms + i + 1) % RASTER_BIN_MS == 0:
                    self.raster.append(self._bin)
                    self._bin = np.zeros(self.N, dtype=bool)

        dt_s = n * 0.001
        rate = self.pool_counts / (dt_s * self.pool_sizes)
        alpha = 1.0 - math.exp(-dt_s / READ_TAU)
        self.pool_rate += alpha * (rate - self.pool_rate)
        self.pool_counts[:] = 0.0
        self.time_ms += n

    def motor_activity(self):
        return {name: float(self.pool_rate[self._pool_index[name]]) for name in self.motor_names}

    def pool_rates(self):
        return {p["name"]: float(self.pool_rate[i]) for i, p in enumerate(self.pools)}

    def efficacy(self):
        out = {}
        for name in self.sensory_names:
            p = self.pool(name)
            out[name] = float(self.p[p["start"]:p["start"] + p["n"]].mean())
        return out

    def reset_habituation(self):
        self.p[:] = 1.0


    def learn(self, reward, dt_s, rate):
        try:
            r_val = float(reward)
            dt_val = float(dt_s)
            rt_val = float(rate)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(r_val) and math.isfinite(dt_val) and math.isfinite(rt_val)) or dt_val <= 0.0:
            return
        k = 1.0 - math.exp(-dt_val / ELIGIBILITY_TAU)
        safe_levels = np.nan_to_num(self._levels, nan=0.0, posinf=1.0, neginf=0.0)
        self.eligibility += (safe_levels - self.eligibility) * k
        np.nan_to_num(self.eligibility, copy=False, nan=0.0, posinf=1.0, neginf=0.0)
        inter_act = np.array([
            min(1.0, max(0.0, float(self.pool_rate[self._pool_index[name]]) / 35.0))
            if math.isfinite(float(self.pool_rate[self._pool_index[name]])) else 0.0
            for name in self.inter_plastic_pools
        ], dtype=np.float64)
        self.inter_eligibility += (inter_act - self.inter_eligibility) * k
        np.nan_to_num(self.inter_eligibility, copy=False, nan=0.0, posinf=1.0, neginf=0.0)
        if r_val == 0.0:
            return
        dopa_hz = float(self.pool_rate[self._pool_index["DOPAMINE"]])
        if not math.isfinite(dopa_hz):
            dopa_hz = 0.0
        dopa_gain = 1.0 + min(0.85, max(0.0, dopa_hz) / 40.0)
        eff_rate = rt_val * dopa_gain
        delta = eff_rate * r_val * dt_val * np.outer(self.eligibility, self.post_sign)
        np.nan_to_num(delta, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
        self.learned = np.clip(self.learned + delta, LEARN_MIN, LEARN_MAX)

        coact = np.outer(self.inter_eligibility, inter_act)
        np.fill_diagonal(coact, 0.0)
        inter_delta = eff_rate * 0.55 * r_val * dt_val * coact
        np.nan_to_num(inter_delta, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
        self.inter_learned = np.clip(self.inter_learned + inter_delta, INTER_LEARN_MIN, INTER_LEARN_MAX)
        self.dirty = True
        self._apply_learning(full=False)

    def consolidate_synapses(self, boost=1.12, prune_thresh=0.002):
        strong = np.abs(self.learned) >= prune_thresh
        weak = ~strong
        self.learned[strong] = np.clip(self.learned[strong] * boost, LEARN_MIN, LEARN_MAX)
        self.learned[weak] *= 0.65

        inter_strong = np.abs(self.inter_learned) >= (prune_thresh * 0.6)
        self.inter_learned[inter_strong] = np.clip(
            self.inter_learned[inter_strong] * (1.0 + (boost - 1.0) * 0.75),
            INTER_LEARN_MIN,
            INTER_LEARN_MAX,
        )
        self.inter_learned[~inter_strong] *= 0.65
        np.fill_diagonal(self.inter_learned, 0.0)

        mean_abs = float(np.abs(self.learned).mean())
        if mean_abs > 0.032:
            self.learned *= 0.032 / mean_abs

        self.consolidation_count += 1
        self.dirty = True
        self._apply_learning(full=True)
        return {
            "consolidations": self.consolidation_count,
            "strong_sensory": int(strong.sum()),
            "strong_cortical": int(inter_strong.sum()),
            "synapses": self.n_synapses,
        }

    def _apply_learning(self, full: bool = False):
        if not (np.isfinite(self.learned).all() and np.isfinite(self.inter_learned).all()):
            np.nan_to_num(self.learned, copy=False, nan=0.0, posinf=LEARN_MAX, neginf=LEARN_MIN)
            np.nan_to_num(self.inter_learned, copy=False, nan=0.0, posinf=INTER_LEARN_MAX, neginf=INTER_LEARN_MIN)
            full = True
        if full:
            W = self.W_base.copy()
            for i, c in enumerate(self.sensory_names):
                a = self.pool(c)
                a_sl = slice(a["start"], a["start"] + a["n"])
                for j, post in enumerate(self.plastic_posts):
                    w_val = float(self.learned[i, j])
                    if w_val == 0.0:
                        continue
                    b = self.pool(post)
                    b_sl = slice(b["start"], b["start"] + b["n"])
                    W[a_sl, b_sl] += np.float32(w_val) * self.plastic_masks[(c, post)]
            for i, pre in enumerate(self.inter_plastic_pools):
                a = self.pool(pre)
                a_sl = slice(a["start"], a["start"] + a["n"])
                for j, post in enumerate(self.inter_plastic_pools):
                    if i == j:
                        continue
                    w_val = float(self.inter_learned[i, j])
                    if w_val == 0.0:
                        continue
                    b = self.pool(post)
                    b_sl = slice(b["start"], b["start"] + b["n"])
                    W[a_sl, b_sl] += np.float32(w_val) * self.inter_plastic_masks[(pre, post)]
            self.W = W
            self.W_lif = np.ascontiguousarray(W[:, self.Ns:], dtype=np.float32)
            self._applied_learned[:] = self.learned
            self._applied_inter[:] = self.inter_learned
            self._synapses_dirty = True
            return

        ns = self.Ns
        d_sens = self.learned - self._applied_learned
        nz_s = np.argwhere(np.abs(d_sens) > 1e-12)
        changed = False
        for i, j in nz_s:
            dw = float(d_sens[i, j])
            c = self.sensory_names[i]
            post = self.plastic_posts[j]
            a = self.pool(c)
            b = self.pool(post)
            a_sl = slice(a["start"], a["start"] + a["n"])
            b_sl = slice(b["start"], b["start"] + b["n"])
            inc = np.float32(dw) * self.plastic_masks[(c, post)]
            self.W[a_sl, b_sl] += inc
            if b["start"] >= ns:
                self.W_lif[a_sl, b["start"] - ns:b["start"] + b["n"] - ns] += inc
            self._applied_learned[i, j] = self.learned[i, j]
            changed = True

        d_inter = self.inter_learned - self._applied_inter
        nz_i = np.argwhere(np.abs(d_inter) > 1e-12)
        for i, j in nz_i:
            if i == j:
                continue
            dw = float(d_inter[i, j])
            pre = self.inter_plastic_pools[i]
            post = self.inter_plastic_pools[j]
            a = self.pool(pre)
            b = self.pool(post)
            a_sl = slice(a["start"], a["start"] + a["n"])
            b_sl = slice(b["start"], b["start"] + b["n"])
            inc = np.float32(dw) * self.inter_plastic_masks[(pre, post)]
            self.W[a_sl, b_sl] += inc
            if b["start"] >= ns:
                self.W_lif[a_sl, b["start"] - ns:b["start"] + b["n"] - ns] += inc
            self._applied_inter[i, j] = self.inter_learned[i, j]
            changed = True

        if changed:
            self._synapses_dirty = True

    def learned_summary(self, top=8):
        pairs = [
            (c, post, float(self.learned[i, j]))
            for i, c in enumerate(self.sensory_names)
            for j, post in enumerate(self.plastic_posts)
            if abs(self.learned[i, j]) > 1e-4
        ]
        for i, pre in enumerate(self.inter_plastic_pools):
            for j, post in enumerate(self.inter_plastic_pools):
                if i != j and abs(self.inter_learned[i, j]) > 1e-4:
                    pairs.append((pre, post, float(self.inter_learned[i, j])))
        return sorted(pairs, key=lambda x: -abs(x[2]))[:top]

    def brain_stats(self):
        rates = self.pool_rates()
        n_inter = sum(p["n"] for p in self.pools if p["group"] == "inter")
        n_motor = sum(p["n"] for p in self.pools if p["group"] == "motor")
        active_plastic = int((np.abs(self.learned) > 1e-4).sum() + (np.abs(self.inter_learned) > 1e-4).sum())
        return {
            "neurons": int(self.N),
            "sensory": int(self.Ns),
            "inter": int(n_inter),
            "motor": int(n_motor),
            "pools": len(self.pools),
            "synapses": int(self.n_synapses),
            "plastic_pathways": int(len(self.plastic_masks) + len(self.inter_plastic_masks)),
            "active_plastic": active_plastic,
            "consolidations": int(self.consolidation_count),
            "dopamine_hz": round(rates.get("DOPAMINE", 0.0), 2),
            "hippo_hz": round(rates.get("HIPPO", 0.0), 2),
            "wit_hz": round(rates.get("WIT", 0.0), 2),
            "assoc_hz": round(rates.get("ASSOC", 0.0), 2),
            "empathy_hz": round(rates.get("EMPATHY", 0.0), 2),
        }

    def snapshot(self):
        return {
            "pos": self.pos,
            "trace": self.trace,
            "kind": self.kind,
            "pools": self.pools,
            "motor": self.motor_activity(),
            "efficacy": self.efficacy(),
            "pool_rate": self.pool_rates(),
            "stats": self.brain_stats(),
        }

    def describe(self):
        n_fmt = f"{self.N:,}".replace(",", ".")
        s_fmt = f"{self.n_synapses:,}".replace(",", ".")
        return f"LIF v3 · {n_fmt} neurônios, {s_fmt} sinapses ({len(self.pools)} núcleos, plasticidade 3-fatores)"


    def to_state_dict(self):
        return {
            "version": 1,
            "seed": self.seed,
            "saved_at": time.time(),
            "efficacy": {
                name: [round(float(x), 5) for x in
                       self.p[self.pool(name)["start"]:self.pool(name)["start"] + self.pool(name)["n"]]]
                for name in self.sensory_names
            },
            "learned_version": LEARNED_VERSION,
            "consolidation_count": int(self.consolidation_count),
            "learned": {
                c: {post: round(float(self.learned[i, j]), 6) for j, post in enumerate(self.plastic_posts)}
                for i, c in enumerate(self.sensory_names)
            },
            "inter_learned": {
                pre: {
                    post: round(float(self.inter_learned[i, j]), 6)
                    for j, post in enumerate(self.inter_plastic_pools)
                    if i != j
                }
                for i, pre in enumerate(self.inter_plastic_pools)
            },
        }

    def save(self, path):
        write_json(path, self.to_state_dict(), keep_backup=True)
        self.dirty = False

    def load(self, path):
        data = read_json(path, default=None)
        if not isinstance(data, dict):
            return False
        try:
            if data.get("version") != 1 or data.get("seed") != self.seed:
                return False
            elapsed = max(0.0, time.time() - valor_real(data["saved_at"], 0.0, 1e13))
            lv = int(data.get("learned_version", 1))

            saved_learned = data.get("learned", {})
            if not isinstance(saved_learned, dict):
                return False
            learned = np.zeros_like(self.learned)
            for i, c in enumerate(self.sensory_names):
                por_canal = saved_learned.get(c, {})
                if not isinstance(por_canal, dict):
                    return False
                for j, post in enumerate(self.plastic_posts):
                    learned[i, j] = valor_real(por_canal.get(post, 0.0), LEARN_MIN, LEARN_MAX)
            if lv < 2:
                learned[self.sensory_names.index("TYPING"), :] = 0.0
                log("[nervous] aprendizado de TYPING zerado (vinha do mouse do carinho)")

            inter_learned = np.zeros_like(self.inter_learned)
            saved_inter = data.get("inter_learned")
            if saved_inter is not None:
                if not isinstance(saved_inter, dict):
                    return False
                for i, pre in enumerate(self.inter_plastic_pools):
                    row = saved_inter.get(pre, {})
                    if not isinstance(row, dict):
                        return False
                    for j, post in enumerate(self.inter_plastic_pools):
                        if i != j:
                            inter_learned[i, j] = valor_real(row.get(post, 0.0), INTER_LEARN_MIN, INTER_LEARN_MAX)

            saved_eff = data.get("efficacy", {})
            if not isinstance(saved_eff, dict):
                return False
            recuperado = {}
            for name in self.sensory_names:
                if name not in saved_eff:
                    continue
                p = self.pool(name)
                sl = slice(p["start"], p["start"] + p["n"])
                saved = np.array(saved_eff[name], dtype=float)
                if saved.ndim != 1 or not np.isfinite(saved).all() or ((saved < 0) | (saved > 1)).any():
                    return False
                if saved.shape == (p["n"],):
                    expanded = saved
                elif lv < 3 and saved.shape == (6,) and p["n"] == 12:
                    expanded = np.repeat(saved, 2)
                else:
                    return False
                recuperado[name] = np.clip(1.0 - (1.0 - expanded) * np.exp(-elapsed / self.s_tau_rec[sl]), 0.0, 1.0)

            self.learned[:] = learned
            self.inter_learned[:] = inter_learned
            self.consolidation_count = max(0, int(data.get("consolidation_count", 0)))
            self._apply_learning(full=True)
            for name, valores in recuperado.items():
                p = self.pool(name)
                self.p[p["start"]:p["start"] + p["n"]] = valores.astype(np.float32)
            self.restored_after = elapsed
            self.dirty = False
            return True
        except Exception as error:
            log(f"[nervous] estado ilegível ({error}); começando do zero")
            return False


class MotorDecoder:

    def __init__(self, threshold=6.0, margin=1.3, min_dwell=1.2, exit_ratio=0.5):
        self.threshold = threshold
        self.exit_ratio = exit_ratio
        self.margin = margin
        self.min_dwell = min_dwell
        self.current = None
        self.since = float("-inf")

    def update(self, activity, now=None):
        now = time.monotonic() if now is None else now
        if not activity:
            return self.current, False

        top = max(activity, key=activity.get)
        candidate = top if activity[top] >= self.threshold else None
        exit_level = self.threshold * self.exit_ratio

        if candidate is None and self.current is not None and activity[self.current] >= exit_level:
            candidate = self.current
        if activity.get("STARTLE", 0.0) >= self.threshold:
            candidate = "STARTLE"

        if candidate == self.current:
            return self.current, False

        dwell = now - self.since
        urgent = candidate == "STARTLE"

        if not urgent:
            if dwell < self.min_dwell:
                return self.current, False
            if (
                candidate is not None
                and self.current is not None
                and activity[self.current] >= exit_level
                and activity[candidate] < self.margin * activity[self.current]
            ):
                return self.current, False

        self.current = candidate
        self.since = now
        return self.current, True


def _run(brain, intensities, seconds):
    peak = {m: 0.0 for m in brain.motor_names}
    for _ in range(int(seconds * 10)):
        brain.stimulate(intensities)
        brain.step(100)
        for m, hz in brain.motor_activity().items():
            peak[m] = max(peak[m], hz)
    return peak


def _fmt(activity):
    return " ".join(f"{m[:4]}={hz:4.1f}" for m, hz in activity.items())


def demo():
    brain = LIFBrain()
    log(brain.describe())
    log()

    scenarios = [
        ("repouso", {}, 8),
        ("MOTION forte", {"MOTION": 1.0}, 3),
        ("NOVELTY", {"NOVELTY": 1.0}, 3),
        ("WORK + TYPING", {"WORK": 1.0, "TYPING": 0.8}, 10),
        ("PLAY", {"PLAY": 1.0}, 10),
        ("SOUND", {"SOUND": 1.0}, 10),
        ("WEB + NOVELTY", {"WEB": 1.0, "NOVELTY": 0.5}, 8),
        ("SILENCE 60s", {"SILENCE": 1.0}, 60),
        ("FATIGUE + SILENCE", {"FATIGUE": 0.8, "SILENCE": 1.0}, 20),
        ("POKE", {"POKE": 1.0}, 3),
        ("DRAG", {"DRAG": 1.0}, 4),
        ("DISMISS", {"DISMISS": 1.0}, 8),
        ("LONELY", {"LONELY": 1.0, "SILENCE": 0.5}, 20),
        ("HUMOR + CONQUISTA", {"HUMOR": 1.0, "CONQUISTA": 0.9}, 6),
    ]

    for label, stim, secs in scenarios:
        fresh = LIFBrain()
        _run(fresh, {}, 2)
        peak = _run(fresh, stim, secs)
        log(f"{label:<20} {_fmt(peak)}")


if __name__ == "__main__":
    demo()
