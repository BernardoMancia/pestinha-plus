from ..log import log
import math
import threading
import time
from collections import deque
from abc import ABC, abstractmethod

import numpy as np

from ..mathutil import valor_real
from ..store import read_json, write_json


SCALE_PROFILES = {
    "pc": {
        "sens_n": 22,
        "inter_scale": 0.98,
        "motor_n": 30,
        "density_boost": 0.0,
        "cortical_density_mult": 0.70,
        "recurrent_density": 0.28,
        "motor_lat_density": 0.54,
        "plastic_density": 0.14,
        "inter_plastic_density": 0.12,
    },
    "pc_cuda_extreme": {
        "sens_n": 22,
        "inter_scale": 0.98,
        "motor_n": 30,
        "density_boost": 0.0,
        "cortical_density_mult": 0.70,
        "recurrent_density": 0.28,
        "motor_lat_density": 0.54,
        "plastic_density": 0.14,
        "inter_plastic_density": 0.12,
        "cuda_target_neurons": 65536,
        "cuda_target_synapses": 280_000_000,
    },
    "android": {
        "sens_n": 16,
        "inter_scale": 0.72,
        "motor_n": 22,
        "density_boost": 0.0,
        "cortical_density_mult": 0.66,
        "recurrent_density": 0.28,
        "motor_lat_density": 0.52,
        "plastic_density": 0.14,
        "inter_plastic_density": 0.12,
    },
    "android_low": {
        "sens_n": 16,
        "inter_scale": 0.72,
        "motor_n": 22,
        "density_boost": 0.0,
        "cortical_density_mult": 0.66,
        "recurrent_density": 0.28,
        "motor_lat_density": 0.52,
        "plastic_density": 0.14,
        "inter_plastic_density": 0.12,
    },
    "android_8gb": {
        "sens_n": 24,
        "inter_scale": 1.18,
        "motor_n": 34,
        "density_boost": 0.0,
        "cortical_density_mult": 0.75,
        "recurrent_density": 0.28,
        "motor_lat_density": 0.54,
        "plastic_density": 0.14,
        "inter_plastic_density": 0.12,
    },
}

DEFAULT_SCALE_PROFILE = "pc"

NEUROMODULATORS = (
    "DOPAMINE",
    "SEROTONIN",
    "NORADREN",
    "ACETYLCHOLINE",
    "OXYTOCIN",
    "ENDORPHIN",
    "CORTISOL",
    "MELATONIN",
    "GABA_TONIC",
    "GLUTAMATE",
    "ANANDAMIDE",
    "ADENOSINE",
    "HISTAMINE",
    "VASOPRESSIN",
)

SENSORY_SPEC = {
    "MOTION": (24, 120.0, 0.0004, 600.0),
    "TYPING": (24, 60.0, 0.00007, 1200.0),
    "NOVELTY": (24, 100.0, 0.0004, 900.0),
    "SILENCE": (24, 40.0, 0.0, 1.0),
    "WORK": (24, 40.0, 0.00007, 1200.0),
    "PLAY": (24, 60.0, 0.00010, 900.0),
    "SOUND": (24, 40.0, 0.00007, 1200.0),
    "SOCIAL": (24, 50.0, 0.00008, 900.0),
    "WEB": (24, 50.0, 0.00008, 900.0),
    "FATIGUE": (24, 40.0, 0.0, 1.0),
    "POKE": (24, 80.0, 0.0009, 150.0),
    "DRAG": (24, 60.0, 0.0002, 600.0),
    "DISMISS": (24, 80.0, 0.00005, 1800.0),
    "LONELY": (24, 40.0, 0.0, 1.0),
    "CARESS": (24, 60.0, 0.0, 1.0),
    "ANTICIPATE": (24, 80.0, 0.0, 1.0),
    "TOY_NEAR": (24, 40.0, 0.0, 1.0),
    "TOY_TAKEN": (24, 80.0, 0.0002, 600.0),
    "THROW": (24, 80.0, 0.0008, 300.0),
    "IMPACT": (24, 100.0, 0.0002, 600.0),
    "BOREDOM": (24, 60.0, 0.0, 1.0),
    "PEDIDO": (24, 60.0, 0.0, 1.0),
    "PRESO": (24, 40.0, 0.0004, 900.0),
    "LEMBRA_FUGA": (24, 40.0, 0.0, 1.0),
    "RECUSA": (24, 80.0, 0.0, 1.0),
    "PLACA": (24, 30.0, 0.0001, 1200.0),
    "ANTECIPA_PLACA": (24, 80.0, 0.0, 1.0),
    "VISITA": (24, 60.0, 0.0, 1.0),
    "RECEIO": (24, 40.0, 0.0, 1.0),
    "RANCOR": (24, 40.0, 0.0, 1.0),
    "HUMOR": (24, 85.0, 0.0001, 900.0),
    "TRUQUE": (24, 75.0, 0.0, 1.0),
    "ROTINA": (24, 55.0, 0.0, 1.0),
    "MADRUGADA": (24, 45.0, 0.0, 1.0),
    "JOGO_ATIVO": (24, 80.0, 0.00008, 900.0),
    "CONQUISTA": (24, 95.0, 0.0, 1.0),
    "MEDIA_MUSIC": (24, 85.0, 0.00008, 900.0),
    "MEDIA_VIDEO": (24, 70.0, 0.00010, 900.0),
    "MEDIA_VOICE": (24, 80.0, 0.00012, 600.0),
    "SCREEN_SCENE": (24, 75.0, 0.00015, 600.0),
    "CURSOR_PLAY": (24, 90.0, 0.00020, 450.0),
    "SURPRISE": (24, 95.0, 0.00025, 450.0),
    "SOCIAL_CHAT": (24, 85.0, 0.00010, 900.0),
    "CARE_WELLNESS": (24, 70.0, 0.0, 1.0),
    "CREATIVE": (24, 80.0, 0.00010, 900.0),
    "WEATHER_MOOD": (24, 55.0, 0.0, 1.0),
    "BOND_WARMTH": (24, 70.0, 0.0, 1.0),
    "STRESS_LOAD": (24, 70.0, 0.00008, 900.0),
    "CIRCADIAN_NIGHT": (24, 50.0, 0.0, 1.0),
    "GOAL_DRIVE": (24, 75.0, 0.0, 1.0),
    "DREAM_ECHO": (24, 65.0, 0.0, 1.0),
    "OWNER_FOCUS": (24, 60.0, 0.00006, 1200.0),
    "OWNER_STRESS": (24, 65.0, 0.00008, 900.0),
    "OWNER_RELAXED": (24, 55.0, 0.0, 1.0),
    "METACOG_DOUBT": (24, 65.0, 0.0, 1.0),
    "CURIOSITY_PEAK": (24, 85.0, 0.00015, 600.0),
    "PLAY_RUSH": (24, 85.0, 0.00010, 900.0),
    "MEMORY_RECALL": (24, 70.0, 0.0, 1.0),
    "VOICE_EMOTION": (24, 75.0, 0.00010, 600.0),
    "TOPIC_MATCH": (24, 80.0, 0.0, 1.0),
    "MIC_VOICE": (24, 85.0, 0.00010, 600.0),
    "MIC_ENERGY": (24, 80.0, 0.00012, 600.0),
    "MUSIC_PLAYING": (24, 85.0, 0.00008, 900.0),
    "SELF_PREF_MATCH": (24, 85.0, 0.0, 1.0),
    "SELF_PREF_DISLIKE": (24, 75.0, 0.0, 1.0),
    "FORGE_CURIOSITY": (24, 80.0, 0.0, 1.0),
    "AGENCY_DRIVE": (24, 85.0, 0.0, 1.0),
    "MEME_FEEDBACK": (24, 90.0, 0.0, 1.0),
}

PLASTIC_POSTS = {
    "PLAYFUL": 1.0,
    "CALM": 1.0,
    "WIT": 1.0,
    "DOPAMINE": 1.0,
    "HIPPO": 0.85,
    "EMPATHY": 0.9,
    "SEROTONIN": 0.95,
    "OXYTOCIN": 0.95,
    "ENDORPHIN": 0.90,
    "PREFRONTAL": 0.85,
    "CURIOSITY_NET": 0.80,
    "SEMANTIC": 0.85,
    "WORKING_MEM": 0.80,
    "GOAL_EXEC": 0.85,
    "ANANDAMIDE": 0.92,
    "VASOPRESSIN": 0.88,
    "CREATIVE_CORTEX": 0.90,
    "SELF_IDENTITY": 0.88,
    "FORGE_ENGINE": 0.85,
    "FRUSTRATION": -1.0,
    "GLOOM": -1.0,
}

INTER_PLASTIC_POOLS = (
    "ASSOC",
    "HIPPO",
    "WIT",
    "PLAYFUL",
    "CALM",
    "CURIOUS",
    "PREFRONTAL",
    "CURIOSITY_NET",
    "SEMANTIC",
    "EMPATHY",
    "WORKING_MEM",
    "GOAL_EXEC",
    "TOM_SOCIAL",
    "METACOG",
    "SEMANTIC_HUB",
    "OXYTOCIN",
    "ANANDAMIDE",
    "CREATIVE_CORTEX",
    "SELF_IDENTITY",
    "FORGE_ENGINE",
    "MOTOR_AGENCY",
)

PLASTIC_DENSITY = 0.14
INTER_PLASTIC_DENSITY = 0.12
LEARN_MIN, LEARN_MAX = -0.05, 0.08
INTER_LEARN_MIN, INTER_LEARN_MAX = -0.025, 0.045
ELIGIBILITY_TAU = 4.0
STDP_FAST_TAU = 1.6
STDP_SLOW_TAU = 5.5
LEARNED_VERSION = 7


INTER_SPEC = [
    ("ALERT", "exc", 96, 20.0, 0.030, 1.5, (0.24, 0.05)),
    ("FOCUS", "exc", 96, 120.0, 0.020, 2.0, (0.24, 0.14)),
    ("CURIOUS", "exc", 96, 80.0, 0.020, 2.0, (0.24, 0.23)),
    ("PLAYFUL", "exc", 92, 60.0, 0.020, 2.0, (0.24, 0.32)),
    ("CALM", "exc", 92, 300.0, 0.010, 3.0, (0.34, 0.14)),
    ("TIRED", "exc", 84, 400.0, 0.010, 3.0, (0.34, 0.26)),
    ("QUIET", "inh", 84, 30.0, 0.000, 1.0, (0.34, 0.38)),
    ("INHIB", "inh", 120, 10.0, 0.000, 1.0, (0.34, 0.90)),
    ("FRUSTRATION", "exc", 84, 300.0, 0.010, 3.0, (0.76, 0.24)),
    ("GLOOM", "exc", 84, 400.0, 0.010, 4.0, (0.76, 0.42)),
    ("DOPAMINE", "exc", 92, 70.0, 0.015, 2.5, (0.28, 0.56)),
    ("HIPPO", "exc", 104, 160.0, 0.012, 3.5, (0.48, 0.08)),
    ("WIT", "exc", 92, 65.0, 0.018, 2.0, (0.48, 0.64)),
    ("ASSOC", "exc", 104, 110.0, 0.015, 2.5, (0.56, 0.12)),
    ("EMPATHY", "exc", 88, 220.0, 0.010, 3.0, (0.56, 0.60)),
    ("IMPULSE_CTRL", "inh", 88, 24.0, 0.000, 1.2, (0.50, 0.92)),
    ("SEROTONIN", "exc", 92, 220.0, 0.012, 3.0, (0.34, 0.62)),
    ("NORADREN", "exc", 92, 45.0, 0.025, 1.8, (0.28, 0.08)),
    ("ACETYLCHOLINE", "exc", 92, 110.0, 0.015, 2.5, (0.40, 0.22)),
    ("PREFRONTAL", "exc", 112, 140.0, 0.014, 3.0, (0.54, 0.32)),
    ("CEREBELLUM", "exc", 92, 35.0, 0.020, 2.0, (0.74, 0.68)),
    ("CURIOSITY_NET", "exc", 96, 90.0, 0.018, 2.2, (0.32, 0.46)),
    ("SEMANTIC", "exc", 100, 150.0, 0.014, 3.0, (0.64, 0.18)),
    ("CORTEX_INH", "inh", 96, 18.0, 0.000, 1.2, (0.44, 0.86)),
    ("OXYTOCIN", "exc", 88, 200.0, 0.012, 3.0, (0.38, 0.72)),
    ("ENDORPHIN", "exc", 88, 120.0, 0.015, 2.6, (0.28, 0.72)),
    ("CORTISOL", "exc", 84, 240.0, 0.012, 3.2, (0.76, 0.12)),
    ("MELATONIN", "exc", 84, 320.0, 0.010, 3.5, (0.40, 0.48)),
    ("GABA_TONIC", "inh", 100, 22.0, 0.000, 1.4, (0.60, 0.88)),
    ("GLUTAMATE", "exc", 96, 55.0, 0.020, 2.0, (0.44, 0.34)),
    ("WORKING_MEM", "exc", 104, 150.0, 0.014, 3.2, (0.50, 0.20)),
    ("GOAL_EXEC", "exc", 100, 130.0, 0.015, 2.8, (0.60, 0.36)),
    ("TOM_SOCIAL", "exc", 96, 180.0, 0.012, 3.0, (0.64, 0.56)),
    ("METACOG", "exc", 100, 170.0, 0.013, 3.2, (0.60, 0.46)),
    ("DREAM_GEN", "exc", 92, 260.0, 0.010, 3.6, (0.48, 0.50)),
    ("SEMANTIC_HUB", "exc", 104, 160.0, 0.014, 3.0, (0.68, 0.28)),
    ("AMYGDALA", "exc", 88, 60.0, 0.020, 2.2, (0.72, 0.34)),
    ("INSULA", "exc", 88, 160.0, 0.012, 2.8, (0.68, 0.48)),
    ("ANANDAMIDE", "exc", 92, 130.0, 0.014, 2.6, (0.42, 0.58)),
    ("ADENOSINE", "exc", 84, 340.0, 0.010, 3.6, (0.36, 0.34)),
    ("HISTAMINE", "exc", 88, 55.0, 0.022, 1.9, (0.30, 0.16)),
    ("VASOPRESSIN", "exc", 88, 210.0, 0.012, 3.2, (0.44, 0.74)),
    ("CREATIVE_CORTEX", "exc", 104, 120.0, 0.015, 2.6, (0.56, 0.52)),
    ("SELF_IDENTITY", "exc", 100, 170.0, 0.013, 3.0, (0.62, 0.64)),
    ("VOICE_PROSODY", "exc", 92, 75.0, 0.018, 2.2, (0.70, 0.58)),
    ("FORGE_ENGINE", "exc", 100, 145.0, 0.014, 2.8, (0.66, 0.20)),
    ("MOTOR_AGENCY", "exc", 96, 110.0, 0.016, 2.4, (0.74, 0.50)),
    ("HOMEO_PLAST", "inh", 96, 20.0, 0.000, 1.3, (0.52, 0.88)),
]


MOTOR_SPEC = [
    ("STARTLE", 32, 25.0, 0.060, 1.0),
    ("WATCH", 32, 50.0, 0.040, 3.0),
    ("WANDER", 32, 50.0, 0.050, 3.0),
    ("CHEER", 32, 50.0, 0.040, 3.0),
    ("SETTLE", 32, 60.0, 0.030, 4.0),
    ("DROWSE", 32, 80.0, 0.020, 5.0),
    ("ANGRY", 32, 50.0, 0.030, 4.0),
    ("SAD", 32, 80.0, 0.020, 5.0),
    ("SENTAR", 32, 60.0, 0.030, 4.0),
    ("FUGIR", 32, 40.0, 0.030, 4.0),
    ("CARTAZ", 32, 60.0, 0.030, 4.0),
    ("CANTO", 32, 80.0, 0.020, 5.0),
    ("TRAVESSURA", 32, 60.0, 0.030, 4.0),
    ("PAPEL", 32, 60.0, 0.030, 4.0),
    ("ACEITAR", 32, 80.0, 0.020, 4.0),
    ("DANCAR", 32, 55.0, 0.035, 3.0),
    ("BRINCAR_NINJA", 32, 45.0, 0.035, 3.0),
    ("PIADA", 32, 65.0, 0.030, 3.5),
    ("HIDE_BEHIND", 32, 55.0, 0.035, 3.5),
    ("CURSOR_POKE", 32, 45.0, 0.040, 3.0),
    ("BOUNCE_JOY", 32, 45.0, 0.040, 3.0),
    ("STRETCH_YAWN", 32, 70.0, 0.025, 4.0),
    ("WIGGLE_EXCITE", 32, 45.0, 0.040, 3.0),
    ("EXPLORE_PEEK", 32, 55.0, 0.035, 3.5),
    ("CELEBRATE", 32, 45.0, 0.040, 3.0),
    ("THINK_DEEP", 32, 75.0, 0.025, 4.0),
    ("DREAM_SHARE", 32, 70.0, 0.025, 4.0),
    ("GOAL_PURSUE", 32, 55.0, 0.035, 3.5),
    ("EMPATHY_CHECK", 32, 65.0, 0.030, 3.5),
    ("SOOTHE_CALM", 32, 70.0, 0.025, 4.0),
    ("IDEA_SPARK", 32, 50.0, 0.035, 3.0),
    ("BOND_NUZZLE", 32, 65.0, 0.030, 3.5),
    ("FLOW_CREATE", 32, 55.0, 0.035, 3.0),
    ("MEMORY_REMINISCE", 32, 70.0, 0.025, 4.0),
    ("MEME_IMPULSE", 32, 50.0, 0.038, 3.0),
    ("LOYAL_GUARD", 32, 65.0, 0.030, 3.5),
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
    ("MOTION", "ALERT", 0.14, 0.6),
    ("NOVELTY", "ALERT", 0.06, 0.6),
    ("TYPING", "ALERT", 0.02, 0.6),
    ("PLAY", "ALERT", 0.03, 0.6),
    ("NOVELTY", "CURIOUS", 0.10, 0.6),
    ("WEB", "CURIOUS", 0.06, 0.6),
    ("SOCIAL", "CURIOUS", 0.04, 0.6),
    ("TYPING", "FOCUS", 0.05, 0.6),
    ("WORK", "FOCUS", 0.14, 0.6),
    ("WORK", "CALM", 0.03, 0.6),
    ("PLAY", "PLAYFUL", 0.08, 0.6),
    ("SOUND", "PLAYFUL", 0.02, 0.6),
    ("SOUND", "CALM", 0.06, 0.6),
    ("SILENCE", "CALM", 0.03, 0.6),
    ("SILENCE", "TIRED", 0.06, 0.6),
    ("SILENCE", "QUIET", 0.08, 0.6),
    ("FATIGUE", "TIRED", 0.08, 0.6),
    ("FATIGUE", "QUIET", 0.03, 0.6),
    ("POKE", "ALERT", 0.08, 0.6),
    ("POKE", "PLAYFUL", 0.08, 0.6),
    ("POKE", "CURIOUS", 0.05, 0.6),
    ("DRAG", "ALERT", 0.06, 0.6),
    ("DRAG", "CURIOUS", 0.07, 0.6),
    ("DRAG", "PLAYFUL", 0.05, 0.6),
    ("DRAG", "FRUSTRATION", 0.03, 0.6),
    ("DISMISS", "FRUSTRATION", 0.12, 0.6),
    ("DISMISS", "ALERT", 0.03, 0.6),
    ("DISMISS", "GLOOM", 0.03, 0.6),
    ("LONELY", "GLOOM", 0.08, 0.6),
    ("LONELY", "QUIET", 0.03, 0.6),
    ("CARESS", "CALM", 0.07, 0.6),
    ("ANTICIPATE", "ALERT", 0.12, 0.6),
    ("ANTICIPATE", "WATCH", 0.05, 0.6),
    ("TOY_NEAR", "PLAYFUL", 0.10, 0.6),
    ("TOY_NEAR", "CURIOUS", 0.06, 0.6),
    ("TOY_TAKEN", "ALERT", 0.06, 0.6),
    ("TOY_TAKEN", "FRUSTRATION", 0.10, 0.6),
    ("TOY_TAKEN", "GLOOM", 0.10, 0.6),
    ("CARESS", "PLAYFUL", 0.05, 0.6),
    ("THROW", "PLAYFUL", 0.08, 0.6),
    ("THROW", "ALERT", 0.05, 0.6),
    ("THROW", "CURIOUS", 0.03, 0.6),
    ("IMPACT", "ALERT", 0.10, 0.6),
    ("IMPACT", "FRUSTRATION", 0.06, 0.6),
    ("IMPACT", "GLOOM", 0.02, 0.6),
    ("BOREDOM", "CURIOUS", 0.12, 0.6),
    ("BOREDOM", "PLAYFUL", 0.09, 0.6),
    ("TIRED", "GLOOM", 0.03, 0.5),
    ("FRUSTRATION", "INHIB", 0.04, 0.5),
    ("FRUSTRATION", "CALM", -0.06, 0.5),
    ("FRUSTRATION", "PLAYFUL", -0.05, 0.5),
    ("GLOOM", "PLAYFUL", -0.06, 0.5),
    ("GLOOM", "CURIOUS", -0.04, 0.5),
    ("PLAYFUL", "GLOOM", -0.05, 0.5),
    ("CALM", "FRUSTRATION", -0.03, 0.5),
    ("ALERT", "CURIOUS", 0.05, 0.4),
    ("ALERT", "INHIB", 0.10, 0.5),
    ("FOCUS", "INHIB", 0.06, 0.5),
    ("CURIOUS", "INHIB", 0.06, 0.5),
    ("PLAYFUL", "INHIB", 0.06, 0.5),
    ("CALM", "ALERT", -0.06, 0.5),
    ("TIRED", "ALERT", -0.05, 0.5),
    ("TIRED", "PLAYFUL", -0.05, 0.5),
    ("TIRED", "CURIOUS", -0.04, 0.5),
    ("QUIET", "FOCUS", -0.08, 0.5),
    ("QUIET", "ALERT", -0.04, 0.5),
    ("QUIET", "CURIOUS", -0.05, 0.5),
    ("INHIB", "ALERT", -0.04, 0.5),
    ("INHIB", "FOCUS", -0.03, 0.5),
    ("INHIB", "CURIOUS", -0.03, 0.5),
    ("INHIB", "PLAYFUL", -0.03, 0.5),
    ("ALERT", "STARTLE", 0.50, 0.6),
    ("ALERT", "WATCH", 0.20, 0.6),
    ("FOCUS", "WATCH", 0.35, 0.6),
    ("FOCUS", "WANDER", -0.20, 0.5),
    ("CURIOUS", "WANDER", 0.35, 0.6),
    ("CURIOUS", "WATCH", 0.12, 0.6),
    ("PLAYFUL", "CHEER", 0.70, 0.6),
    ("CALM", "SETTLE", 0.50, 0.6),
    ("TIRED", "DROWSE", 0.30, 0.6),
    ("CALM", "DROWSE", 0.05, 0.6),
    ("INHIB", "STARTLE", -0.08, 0.5),
    ("INHIB", "WATCH", -0.08, 0.5),
    ("INHIB", "WANDER", -0.08, 0.5),
    ("INHIB", "CHEER", -0.08, 0.5),
    ("FRUSTRATION", "ANGRY", 0.55, 0.6),
    ("ALERT", "ANGRY", 0.05, 0.6),
    ("GLOOM", "SAD", 0.45, 0.6),
    ("INHIB", "ANGRY", -0.04, 0.5),
    ("PEDIDO", "SENTAR", 0.55, 0.6),
    ("PEDIDO", "FOCUS", 0.12, 0.6),
    ("FOCUS", "SENTAR", 0.45, 0.6),
    ("PLAYFUL", "SENTAR", -0.40, 0.6),
    ("CURIOUS", "SENTAR", -0.25, 0.6),
    ("FRUSTRATION", "SENTAR", -0.35, 0.6),
    ("GLOOM", "SENTAR", -0.60, 0.6),
    ("ALERT", "SENTAR", -0.10, 0.5),
    ("RECUSA", "FRUSTRATION", 0.25, 0.6),
    ("RECUSA", "GLOOM", 0.05, 0.5),
    ("PRESO", "FRUSTRATION", 0.10, 0.6),
    ("PRESO", "ALERT", 0.04, 0.6),
    ("PRESO", "SENTAR", -0.30, 0.6),
    ("FRUSTRATION", "FUGIR", 0.35, 0.6),
    ("LEMBRA_FUGA", "FUGIR", 0.30, 0.6),
    ("CALM", "FUGIR", -0.30, 0.5),
    ("FRUSTRATION", "CARTAZ", 0.25, 0.6),
    ("CALM", "CARTAZ", -0.20, 0.5),
    ("GLOOM", "CANTO", 0.50, 0.6),
    ("TIRED", "CANTO", 0.05, 0.5),
    ("BOREDOM", "TRAVESSURA", 0.30, 0.6),
    ("CURIOUS", "TRAVESSURA", 0.20, 0.6),
    ("PLAYFUL", "TRAVESSURA", 0.12, 0.6),
    ("CALM", "TRAVESSURA", -0.30, 0.5),
    ("GLOOM", "TRAVESSURA", -0.50, 0.5),
    ("FRUSTRATION", "PAPEL", 0.40, 0.6),
    ("CALM", "PAPEL", -0.40, 0.5),
    ("PLACA", "TRAVESSURA", -0.60, 0.6),
    ("PLACA", "ALERT", 0.02, 0.6),
    ("ANTECIPA_PLACA", "FUGIR", 0.15, 0.6),
    ("ANTECIPA_PLACA", "ALERT", 0.12, 0.6),
    ("RANCOR", "SENTAR", -0.38, 0.6),
    ("RANCOR", "TRAVESSURA", 0.15, 0.6),
    ("RANCOR", "FRUSTRATION", 0.04, 0.6),
    ("CALM", "ACEITAR", 0.45, 0.6),
    ("CARESS", "ACEITAR", 0.30, 0.6),
    ("VISITA", "ACEITAR", 0.08, 0.6),
    ("FRUSTRATION", "ACEITAR", -0.40, 0.6),
    ("RANCOR", "ACEITAR", -0.20, 0.6),
    ("VISITA", "WATCH", 0.20, 0.6),
    ("VISITA", "CALM", 0.05, 0.6),
    ("VISITA", "GLOOM", -0.10, 0.6),
    ("RECEIO", "FUGIR", -0.40, 0.6),
    ("RECEIO", "GLOOM", 0.04, 0.6),
    ("CARTAZ", "FRUSTRATION", -0.20, 0.6),
    ("BOREDOM", "FUGIR", 0.15, 0.6),
]

CORTICAL_CONNECTIONS = [
    ("HUMOR", "WIT", 0.14, 0.80),
    ("HUMOR", "DOPAMINE", 0.09, 0.78),
    ("HUMOR", "ENDORPHIN", 0.10, 0.78),
    ("HUMOR", "PLAYFUL", 0.05, 0.74),
    ("TRUQUE", "HIPPO", 0.14, 0.80),
    ("TRUQUE", "ASSOC", 0.10, 0.78),
    ("TRUQUE", "DOPAMINE", 0.08, 0.75),
    ("TRUQUE", "PREFRONTAL", 0.09, 0.76),
    ("TRUQUE", "WORKING_MEM", 0.08, 0.76),
    ("ROTINA", "HIPPO", 0.12, 0.80),
    ("ROTINA", "ASSOC", 0.08, 0.78),
    ("ROTINA", "ACETYLCHOLINE", 0.10, 0.78),
    ("ROTINA", "CALM", 0.03, 0.70),
    ("ROTINA", "WORKING_MEM", 0.07, 0.74),
    ("MADRUGADA", "WIT", 0.06, 0.74),
    ("MADRUGADA", "TIRED", 0.05, 0.72),
    ("MADRUGADA", "MELATONIN", 0.14, 0.80),
    ("MADRUGADA", "DREAM_GEN", 0.10, 0.78),
    ("MADRUGADA", "HIPPO", 0.04, 0.70),
    ("JOGO_ATIVO", "DOPAMINE", 0.11, 0.78),
    ("JOGO_ATIVO", "ENDORPHIN", 0.12, 0.80),
    ("JOGO_ATIVO", "WIT", 0.08, 0.76),
    ("JOGO_ATIVO", "PLAYFUL", 0.06, 0.74),
    ("JOGO_ATIVO", "CEREBELLUM", 0.08, 0.76),
    ("CONQUISTA", "DOPAMINE", 0.16, 0.82),
    ("CONQUISTA", "SEROTONIN", 0.12, 0.80),
    ("CONQUISTA", "ENDORPHIN", 0.15, 0.82),
    ("CONQUISTA", "OXYTOCIN", 0.08, 0.76),
    ("CONQUISTA", "EMPATHY", 0.08, 0.76),
    ("CONQUISTA", "HIPPO", 0.08, 0.76),
    ("CONQUISTA", "PREFRONTAL", 0.09, 0.76),
    ("CONQUISTA", "GOAL_EXEC", 0.10, 0.78),
    ("SURPRISE", "NORADREN", 0.18, 0.82),
    ("SURPRISE", "AMYGDALA", 0.14, 0.80),
    ("SURPRISE", "CURIOUS", 0.10, 0.78),
    ("SURPRISE", "CURIOSITY_NET", 0.14, 0.80),
    ("SURPRISE", "PREFRONTAL", 0.09, 0.76),
    ("SURPRISE", "WORKING_MEM", 0.10, 0.78),
    ("SURPRISE", "ALERT", 0.06, 0.74),
    ("SOCIAL_CHAT", "SEMANTIC", 0.15, 0.82),
    ("SOCIAL_CHAT", "SEMANTIC_HUB", 0.14, 0.82),
    ("SOCIAL_CHAT", "EMPATHY", 0.12, 0.80),
    ("SOCIAL_CHAT", "OXYTOCIN", 0.12, 0.80),
    ("SOCIAL_CHAT", "TOM_SOCIAL", 0.14, 0.82),
    ("SOCIAL_CHAT", "SEROTONIN", 0.10, 0.78),
    ("SOCIAL_CHAT", "DOPAMINE", 0.09, 0.76),
    ("SOCIAL_CHAT", "WIT", 0.09, 0.76),
    ("SOCIAL_CHAT", "HIPPO", 0.08, 0.76),
    ("SOCIAL_CHAT", "WORKING_MEM", 0.11, 0.80),
    ("CARE_WELLNESS", "SEROTONIN", 0.045, 0.80),
    ("CARE_WELLNESS", "OXYTOCIN", 0.035, 0.78),
    ("CARE_WELLNESS", "ENDORPHIN", 0.035, 0.76),
    ("CARE_WELLNESS", "INSULA", 0.045, 0.78),
    ("CARE_WELLNESS", "CALM", 0.025, 0.76),
    ("CARE_WELLNESS", "DOPAMINE", 0.035, 0.76),
    ("CARE_WELLNESS", "CEREBELLUM", 0.030, 0.76),
    ("CREATIVE", "SEMANTIC", 0.12, 0.80),
    ("CREATIVE", "SEMANTIC_HUB", 0.12, 0.80),
    ("CREATIVE", "GLUTAMATE", 0.10, 0.78),
    ("CREATIVE", "WIT", 0.12, 0.80),
    ("CREATIVE", "CURIOSITY_NET", 0.12, 0.80),
    ("CREATIVE", "PREFRONTAL", 0.10, 0.78),
    ("CREATIVE", "DREAM_GEN", 0.09, 0.76),
    ("WEATHER_MOOD", "CURIOSITY_NET", 0.09, 0.76),
    ("WEATHER_MOOD", "SEMANTIC", 0.08, 0.76),
    ("WEATHER_MOOD", "INSULA", 0.09, 0.76),
    ("WEATHER_MOOD", "CALM", 0.05, 0.72),
    ("BOND_WARMTH", "OXYTOCIN", 0.18, 0.84),
    ("BOND_WARMTH", "SEROTONIN", 0.11, 0.80),
    ("BOND_WARMTH", "EMPATHY", 0.14, 0.82),
    ("BOND_WARMTH", "TOM_SOCIAL", 0.12, 0.80),
    ("BOND_WARMTH", "ENDORPHIN", 0.09, 0.78),
    ("STRESS_LOAD", "CORTISOL", 0.18, 0.84),
    ("STRESS_LOAD", "AMYGDALA", 0.14, 0.82),
    ("STRESS_LOAD", "INSULA", 0.11, 0.80),
    ("STRESS_LOAD", "NORADREN", 0.10, 0.78),
    ("STRESS_LOAD", "FRUSTRATION", 0.04, 0.72),
    ("CIRCADIAN_NIGHT", "MELATONIN", 0.20, 0.84),
    ("CIRCADIAN_NIGHT", "DREAM_GEN", 0.12, 0.80),
    ("CIRCADIAN_NIGHT", "GABA_TONIC", 0.09, 0.78),
    ("CIRCADIAN_NIGHT", "CALM", 0.06, 0.74),
    ("GOAL_DRIVE", "GOAL_EXEC", 0.18, 0.84),
    ("GOAL_DRIVE", "PREFRONTAL", 0.13, 0.82),
    ("GOAL_DRIVE", "DOPAMINE", 0.11, 0.80),
    ("GOAL_DRIVE", "GLUTAMATE", 0.10, 0.78),
    ("GOAL_DRIVE", "WORKING_MEM", 0.12, 0.80),
    ("DREAM_ECHO", "DREAM_GEN", 0.18, 0.84),
    ("DREAM_ECHO", "HIPPO", 0.12, 0.80),
    ("DREAM_ECHO", "SEMANTIC_HUB", 0.11, 0.80),
    ("DREAM_ECHO", "METACOG", 0.10, 0.78),
    ("OWNER_FOCUS", "TOM_SOCIAL", 0.14, 0.82),
    ("OWNER_FOCUS", "GABA_TONIC", 0.10, 0.78),
    ("OWNER_FOCUS", "ACETYLCHOLINE", 0.10, 0.78),
    ("OWNER_FOCUS", "PREFRONTAL", 0.08, 0.76),
    ("OWNER_STRESS", "TOM_SOCIAL", 0.16, 0.82),
    ("OWNER_STRESS", "EMPATHY", 0.12, 0.80),
    ("OWNER_STRESS", "OXYTOCIN", 0.10, 0.78),
    ("OWNER_STRESS", "GABA_TONIC", 0.09, 0.78),
    ("OWNER_STRESS", "CORTISOL", 0.07, 0.76),
    ("OWNER_RELAXED", "TOM_SOCIAL", 0.12, 0.80),
    ("OWNER_RELAXED", "SEROTONIN", 0.10, 0.78),
    ("OWNER_RELAXED", "PLAYFUL", 0.06, 0.74),
    ("OWNER_RELAXED", "OXYTOCIN", 0.09, 0.78),
    ("METACOG_DOUBT", "METACOG", 0.18, 0.84),
    ("METACOG_DOUBT", "PREFRONTAL", 0.12, 0.80),
    ("METACOG_DOUBT", "WORKING_MEM", 0.11, 0.80),
    ("METACOG_DOUBT", "ACETYLCHOLINE", 0.09, 0.78),
    ("CURIOSITY_PEAK", "CURIOSITY_NET", 0.18, 0.84),
    ("CURIOSITY_PEAK", "GLUTAMATE", 0.12, 0.80),
    ("CURIOSITY_PEAK", "DOPAMINE", 0.11, 0.80),
    ("CURIOSITY_PEAK", "SEMANTIC_HUB", 0.11, 0.80),
    ("PLAY_RUSH", "ENDORPHIN", 0.18, 0.84),
    ("PLAY_RUSH", "DOPAMINE", 0.13, 0.82),
    ("PLAY_RUSH", "CEREBELLUM", 0.12, 0.80),
    ("PLAY_RUSH", "PLAYFUL", 0.06, 0.74),
    ("MEMORY_RECALL", "HIPPO", 0.18, 0.84),
    ("MEMORY_RECALL", "WORKING_MEM", 0.14, 0.82),
    ("MEMORY_RECALL", "SEMANTIC_HUB", 0.12, 0.80),
    ("MEMORY_RECALL", "METACOG", 0.10, 0.78),
    ("VOICE_EMOTION", "TOM_SOCIAL", 0.14, 0.82),
    ("VOICE_EMOTION", "AMYGDALA", 0.11, 0.78),
    ("VOICE_EMOTION", "EMPATHY", 0.11, 0.80),
    ("VOICE_EMOTION", "OXYTOCIN", 0.09, 0.78),
    ("TOPIC_MATCH", "SEMANTIC_HUB", 0.18, 0.84),
    ("TOPIC_MATCH", "SEMANTIC", 0.14, 0.82),
    ("TOPIC_MATCH", "CURIOSITY_NET", 0.13, 0.80),
    ("TOPIC_MATCH", "DOPAMINE", 0.10, 0.78),
    ("CARESS", "DOPAMINE", 0.09, 0.76),
    ("CARESS", "SEROTONIN", 0.12, 0.80),
    ("CARESS", "OXYTOCIN", 0.16, 0.82),
    ("CARESS", "ENDORPHIN", 0.11, 0.80),
    ("CARESS", "EMPATHY", 0.10, 0.78),
    ("VISITA", "EMPATHY", 0.08, 0.74),
    ("VISITA", "OXYTOCIN", 0.10, 0.78),
    ("VISITA", "SEROTONIN", 0.07, 0.74),
    ("NOVELTY", "HIPPO", 0.08, 0.74),
    ("NOVELTY", "ASSOC", 0.06, 0.72),
    ("NOVELTY", "NORADREN", 0.11, 0.78),
    ("NOVELTY", "CURIOSITY_NET", 0.10, 0.78),
    ("NOVELTY", "GLUTAMATE", 0.09, 0.76),
    ("WORK", "HIPPO", 0.05, 0.72),
    ("WORK", "ACETYLCHOLINE", 0.10, 0.78),
    ("WORK", "GLUTAMATE", 0.08, 0.76),
    ("WORK", "PREFRONTAL", 0.08, 0.76),
    ("WORK", "WORKING_MEM", 0.08, 0.76),
    ("PLAY", "DOPAMINE", 0.07, 0.74),
    ("PLAY", "ENDORPHIN", 0.09, 0.76),
    ("PLAY", "WIT", 0.06, 0.74),
    ("PLAY", "CEREBELLUM", 0.07, 0.74),
    ("SOUND", "WIT", 0.05, 0.72),
    ("SOUND", "CEREBELLUM", 0.06, 0.72),
    ("BOREDOM", "WIT", 0.06, 0.72),
    ("BOREDOM", "CURIOSITY_NET", 0.11, 0.78),
    ("BOREDOM", "GOAL_EXEC", 0.08, 0.76),
    ("SOCIAL", "EMPATHY", 0.06, 0.72),
    ("SOCIAL", "TOM_SOCIAL", 0.09, 0.76),
    ("SOCIAL", "SEMANTIC", 0.08, 0.74),
    ("WEB", "SEMANTIC", 0.08, 0.74),
    ("WEB", "SEMANTIC_HUB", 0.08, 0.74),
    ("WEB", "CURIOSITY_NET", 0.09, 0.76),
    ("DISMISS", "CORTISOL", 0.10, 0.78),
    ("DISMISS", "AMYGDALA", 0.09, 0.76),
    ("PRESO", "CORTISOL", 0.12, 0.80),
    ("PRESO", "INSULA", 0.08, 0.76),
    ("LONELY", "CORTISOL", 0.06, 0.74),
    ("LONELY", "INSULA", 0.09, 0.76),
    ("FATIGUE", "MELATONIN", 0.12, 0.80),
    ("FATIGUE", "INSULA", 0.09, 0.76),
    ("PLAYFUL", "WIT", 0.05, 0.74),
    ("PLAYFUL", "CEREBELLUM", 0.06, 0.76),
    ("PLAYFUL", "ENDORPHIN", 0.06, 0.76),
    ("CURIOUS", "ASSOC", 0.06, 0.76),
    ("CURIOUS", "CURIOSITY_NET", 0.07, 0.78),
    ("CURIOUS", "WORKING_MEM", 0.06, 0.76),
    ("FOCUS", "ASSOC", 0.05, 0.74),
    ("FOCUS", "ACETYLCHOLINE", 0.06, 0.76),
    ("FOCUS", "PREFRONTAL", 0.06, 0.76),
    ("FOCUS", "WORKING_MEM", 0.06, 0.76),
    ("CALM", "EMPATHY", 0.04, 0.74),
    ("CALM", "SEROTONIN", 0.06, 0.76),
    ("CALM", "GABA_TONIC", 0.06, 0.76),
    ("ALERT", "HIPPO", 0.04, 0.72),
    ("ALERT", "NORADREN", 0.06, 0.76),
    ("ALERT", "AMYGDALA", 0.07, 0.78),
    ("DOPAMINE", "HIPPO", 0.06, 0.78),
    ("DOPAMINE", "WIT", 0.07, 0.78),
    ("DOPAMINE", "ASSOC", 0.05, 0.76),
    ("DOPAMINE", "PREFRONTAL", 0.06, 0.78),
    ("DOPAMINE", "CURIOSITY_NET", 0.06, 0.76),
    ("DOPAMINE", "GOAL_EXEC", 0.07, 0.80),
    ("DOPAMINE", "WORKING_MEM", 0.06, 0.78),
    ("SEROTONIN", "CALM", 0.025, 0.78),
    ("SEROTONIN", "EMPATHY", 0.06, 0.78),
    ("SEROTONIN", "PREFRONTAL", 0.05, 0.76),
    ("SEROTONIN", "METACOG", 0.05, 0.78),
    ("SEROTONIN", "GLOOM", -0.07, 0.76),
    ("SEROTONIN", "FRUSTRATION", -0.06, 0.76),
    ("SEROTONIN", "CORTISOL", -0.06, 0.78),
    ("NORADREN", "CURIOUS", 0.06, 0.78),
    ("NORADREN", "CURIOSITY_NET", 0.07, 0.78),
    ("NORADREN", "PREFRONTAL", 0.05, 0.76),
    ("NORADREN", "HIPPO", 0.06, 0.78),
    ("NORADREN", "AMYGDALA", 0.06, 0.78),
    ("NORADREN", "WORKING_MEM", 0.05, 0.78),
    ("ACETYLCHOLINE", "FOCUS", 0.035, 0.78),
    ("ACETYLCHOLINE", "HIPPO", 0.06, 0.78),
    ("ACETYLCHOLINE", "SEMANTIC", 0.06, 0.78),
    ("ACETYLCHOLINE", "SEMANTIC_HUB", 0.06, 0.78),
    ("ACETYLCHOLINE", "PREFRONTAL", 0.06, 0.78),
    ("ACETYLCHOLINE", "WORKING_MEM", 0.07, 0.80),
    ("ACETYLCHOLINE", "METACOG", 0.06, 0.78),
    ("OXYTOCIN", "EMPATHY", 0.08, 0.82),
    ("OXYTOCIN", "TOM_SOCIAL", 0.08, 0.82),
    ("OXYTOCIN", "SEROTONIN", 0.035, 0.78),
    ("OXYTOCIN", "CALM", 0.025, 0.78),
    ("OXYTOCIN", "CORTISOL", -0.08, 0.80),
    ("OXYTOCIN", "GLOOM", -0.07, 0.78),
    ("OXYTOCIN", "AMYGDALA", -0.05, 0.76),
    ("ENDORPHIN", "DOPAMINE", 0.07, 0.80),
    ("ENDORPHIN", "SEROTONIN", 0.06, 0.78),
    ("ENDORPHIN", "PLAYFUL", 0.05, 0.76),
    ("ENDORPHIN", "CORTISOL", -0.07, 0.80),
    ("ENDORPHIN", "GLOOM", -0.06, 0.78),
    ("ENDORPHIN", "FRUSTRATION", -0.06, 0.78),
    ("CORTISOL", "AMYGDALA", 0.07, 0.80),
    ("CORTISOL", "INSULA", 0.06, 0.78),
    ("CORTISOL", "NORADREN", 0.05, 0.78),
    ("CORTISOL", "METACOG", 0.04, 0.76),
    ("CORTISOL", "DOPAMINE", -0.04, 0.76),
    ("CORTISOL", "OXYTOCIN", -0.04, 0.76),
    ("MELATONIN", "TIRED", 0.06, 0.78),
    ("MELATONIN", "DREAM_GEN", 0.09, 0.82),
    ("MELATONIN", "HIPPO", 0.06, 0.78),
    ("MELATONIN", "GABA_TONIC", 0.07, 0.80),
    ("MELATONIN", "NORADREN", -0.06, 0.78),
    ("MELATONIN", "GLUTAMATE", -0.05, 0.78),
    ("GLUTAMATE", "WORKING_MEM", 0.07, 0.80),
    ("GLUTAMATE", "PREFRONTAL", 0.06, 0.80),
    ("GLUTAMATE", "GOAL_EXEC", 0.07, 0.80),
    ("GLUTAMATE", "SEMANTIC_HUB", 0.06, 0.80),
    ("GLUTAMATE", "METACOG", 0.06, 0.80),
    ("GLUTAMATE", "HIPPO", 0.06, 0.80),
    ("GLUTAMATE", "CURIOSITY_NET", 0.06, 0.80),
    ("GLUTAMATE", "GABA_TONIC", 0.08, 0.82),
    ("GABA_TONIC", "GLUTAMATE", -0.06, 0.80),
    ("GABA_TONIC", "AMYGDALA", -0.06, 0.80),
    ("GABA_TONIC", "CORTISOL", -0.05, 0.78),
    ("GABA_TONIC", "PREFRONTAL", -0.04, 0.78),
    ("GABA_TONIC", "WORKING_MEM", -0.04, 0.78),
    ("GABA_TONIC", "GOAL_EXEC", -0.04, 0.78),
    ("GABA_TONIC", "METACOG", -0.03, 0.76),
    ("GABA_TONIC", "CURIOSITY_NET", -0.04, 0.78),
    ("GABA_TONIC", "SEMANTIC_HUB", -0.04, 0.78),
    ("GABA_TONIC", "DREAM_GEN", -0.03, 0.76),
    ("HIPPO", "ASSOC", 0.06, 0.80),
    ("ASSOC", "HIPPO", 0.05, 0.80),
    ("HIPPO", "SEMANTIC", 0.06, 0.80),
    ("SEMANTIC", "HIPPO", 0.05, 0.80),
    ("HIPPO", "SEMANTIC_HUB", 0.06, 0.82),
    ("SEMANTIC_HUB", "HIPPO", 0.05, 0.82),
    ("HIPPO", "WORKING_MEM", 0.06, 0.82),
    ("WORKING_MEM", "HIPPO", 0.06, 0.82),
    ("HIPPO", "DREAM_GEN", 0.07, 0.82),
    ("DREAM_GEN", "HIPPO", 0.06, 0.80),
    ("ASSOC", "SEMANTIC", 0.06, 0.80),
    ("SEMANTIC", "ASSOC", 0.06, 0.80),
    ("ASSOC", "SEMANTIC_HUB", 0.06, 0.82),
    ("SEMANTIC_HUB", "ASSOC", 0.06, 0.82),
    ("SEMANTIC", "SEMANTIC_HUB", 0.07, 0.84),
    ("SEMANTIC_HUB", "SEMANTIC", 0.06, 0.84),
    ("ASSOC", "WIT", 0.06, 0.78),
    ("WIT", "ASSOC", 0.05, 0.78),
    ("SEMANTIC", "WIT", 0.06, 0.78),
    ("WIT", "SEMANTIC", 0.05, 0.78),
    ("SEMANTIC_HUB", "WIT", 0.06, 0.80),
    ("WIT", "SEMANTIC_HUB", 0.05, 0.80),
    ("EMPATHY", "ASSOC", 0.04, 0.76),
    ("ASSOC", "EMPATHY", 0.04, 0.76),
    ("EMPATHY", "SEMANTIC", 0.05, 0.76),
    ("SEMANTIC", "EMPATHY", 0.05, 0.76),
    ("EMPATHY", "TOM_SOCIAL", 0.07, 0.82),
    ("TOM_SOCIAL", "EMPATHY", 0.07, 0.82),
    ("TOM_SOCIAL", "SEMANTIC_HUB", 0.06, 0.80),
    ("SEMANTIC_HUB", "TOM_SOCIAL", 0.06, 0.80),
    ("TOM_SOCIAL", "PREFRONTAL", 0.06, 0.80),
    ("PREFRONTAL", "TOM_SOCIAL", 0.06, 0.80),
    ("TOM_SOCIAL", "WORKING_MEM", 0.06, 0.80),
    ("WORKING_MEM", "TOM_SOCIAL", 0.05, 0.80),
    ("TOM_SOCIAL", "GOAL_EXEC", 0.06, 0.80),
    ("GOAL_EXEC", "TOM_SOCIAL", 0.05, 0.80),
    ("PREFRONTAL", "ASSOC", 0.05, 0.78),
    ("ASSOC", "PREFRONTAL", 0.06, 0.78),
    ("PREFRONTAL", "SEMANTIC", 0.06, 0.78),
    ("SEMANTIC", "PREFRONTAL", 0.06, 0.78),
    ("PREFRONTAL", "SEMANTIC_HUB", 0.06, 0.82),
    ("SEMANTIC_HUB", "PREFRONTAL", 0.06, 0.82),
    ("PREFRONTAL", "HIPPO", 0.05, 0.78),
    ("HIPPO", "PREFRONTAL", 0.05, 0.78),
    ("PREFRONTAL", "WORKING_MEM", 0.07, 0.84),
    ("WORKING_MEM", "PREFRONTAL", 0.07, 0.84),
    ("PREFRONTAL", "GOAL_EXEC", 0.07, 0.84),
    ("GOAL_EXEC", "PREFRONTAL", 0.06, 0.84),
    ("PREFRONTAL", "METACOG", 0.07, 0.84),
    ("METACOG", "PREFRONTAL", 0.07, 0.84),
    ("WORKING_MEM", "GOAL_EXEC", 0.07, 0.82),
    ("GOAL_EXEC", "WORKING_MEM", 0.06, 0.82),
    ("WORKING_MEM", "METACOG", 0.07, 0.82),
    ("METACOG", "WORKING_MEM", 0.06, 0.82),
    ("WORKING_MEM", "SEMANTIC_HUB", 0.06, 0.82),
    ("SEMANTIC_HUB", "WORKING_MEM", 0.06, 0.82),
    ("GOAL_EXEC", "METACOG", 0.06, 0.82),
    ("METACOG", "GOAL_EXEC", 0.06, 0.82),
    ("GOAL_EXEC", "CEREBELLUM", 0.06, 0.80),
    ("CEREBELLUM", "GOAL_EXEC", 0.05, 0.78),
    ("METACOG", "INSULA", 0.06, 0.80),
    ("INSULA", "METACOG", 0.06, 0.80),
    ("INSULA", "AMYGDALA", 0.05, 0.78),
    ("AMYGDALA", "INSULA", 0.06, 0.78),
    ("AMYGDALA", "HIPPO", 0.06, 0.80),
    ("HIPPO", "AMYGDALA", 0.04, 0.76),
    ("AMYGDALA", "PREFRONTAL", 0.05, 0.78),
    ("PREFRONTAL", "AMYGDALA", -0.04, 0.78),
    ("DREAM_GEN", "SEMANTIC_HUB", 0.07, 0.82),
    ("SEMANTIC_HUB", "DREAM_GEN", 0.06, 0.80),
    ("DREAM_GEN", "ASSOC", 0.06, 0.80),
    ("ASSOC", "DREAM_GEN", 0.05, 0.78),
    ("DREAM_GEN", "METACOG", 0.06, 0.80),
    ("METACOG", "DREAM_GEN", 0.05, 0.78),
    ("PREFRONTAL", "CURIOSITY_NET", 0.05, 0.78),
    ("CURIOSITY_NET", "PREFRONTAL", 0.06, 0.78),
    ("CURIOSITY_NET", "SEMANTIC", 0.06, 0.78),
    ("SEMANTIC", "CURIOSITY_NET", 0.05, 0.78),
    ("CURIOSITY_NET", "SEMANTIC_HUB", 0.06, 0.82),
    ("SEMANTIC_HUB", "CURIOSITY_NET", 0.06, 0.82),
    ("CURIOSITY_NET", "GOAL_EXEC", 0.06, 0.80),
    ("GOAL_EXEC", "CURIOSITY_NET", 0.05, 0.80),
    ("CURIOSITY_NET", "ASSOC", 0.05, 0.78),
    ("ASSOC", "CURIOSITY_NET", 0.05, 0.78),
    ("PREFRONTAL", "CEREBELLUM", 0.06, 0.78),
    ("CEREBELLUM", "PREFRONTAL", 0.04, 0.76),
    ("WIT", "DOPAMINE", 0.04, 0.74),
    ("EMPATHY", "DOPAMINE", 0.04, 0.74),
    ("CURIOSITY_NET", "DOPAMINE", 0.05, 0.76),
    ("GOAL_EXEC", "DOPAMINE", 0.05, 0.78),
    ("TOM_SOCIAL", "OXYTOCIN", 0.05, 0.78),
    ("PREFRONTAL", "SEROTONIN", 0.04, 0.74),
    ("METACOG", "SEROTONIN", 0.04, 0.76),
    ("WORKING_MEM", "GLUTAMATE", 0.05, 0.78),
    ("HIPPO", "IMPULSE_CTRL", 0.05, 0.76),
    ("ASSOC", "IMPULSE_CTRL", 0.06, 0.78),
    ("WIT", "IMPULSE_CTRL", 0.05, 0.76),
    ("DOPAMINE", "IMPULSE_CTRL", 0.06, 0.76),
    ("PREFRONTAL", "IMPULSE_CTRL", 0.07, 0.78),
    ("SEMANTIC", "IMPULSE_CTRL", 0.05, 0.76),
    ("WORKING_MEM", "IMPULSE_CTRL", 0.06, 0.78),
    ("GOAL_EXEC", "IMPULSE_CTRL", 0.06, 0.78),
    ("METACOG", "IMPULSE_CTRL", 0.06, 0.78),
    ("CURIOSITY_NET", "CORTEX_INH", 0.06, 0.78),
    ("PREFRONTAL", "CORTEX_INH", 0.07, 0.78),
    ("SEMANTIC", "CORTEX_INH", 0.06, 0.78),
    ("SEMANTIC_HUB", "CORTEX_INH", 0.07, 0.80),
    ("WORKING_MEM", "CORTEX_INH", 0.07, 0.80),
    ("GOAL_EXEC", "CORTEX_INH", 0.07, 0.80),
    ("TOM_SOCIAL", "CORTEX_INH", 0.06, 0.78),
    ("METACOG", "CORTEX_INH", 0.06, 0.78),
    ("DREAM_GEN", "CORTEX_INH", 0.05, 0.78),
    ("AMYGDALA", "CORTEX_INH", 0.06, 0.78),
    ("INSULA", "CORTEX_INH", 0.05, 0.78),
    ("CEREBELLUM", "CORTEX_INH", 0.05, 0.76),
    ("NORADREN", "CORTEX_INH", 0.06, 0.76),
    ("ACETYLCHOLINE", "CORTEX_INH", 0.05, 0.76),
    ("SEROTONIN", "CORTEX_INH", 0.05, 0.76),
    ("OXYTOCIN", "CORTEX_INH", 0.05, 0.76),
    ("ENDORPHIN", "CORTEX_INH", 0.05, 0.76),
    ("CORTISOL", "CORTEX_INH", 0.05, 0.76),
    ("GLUTAMATE", "CORTEX_INH", 0.07, 0.80),
    ("IMPULSE_CTRL", "WIT", -0.04, 0.74),
    ("IMPULSE_CTRL", "ASSOC", -0.04, 0.74),
    ("IMPULSE_CTRL", "HIPPO", -0.03, 0.74),
    ("IMPULSE_CTRL", "DOPAMINE", -0.04, 0.74),
    ("IMPULSE_CTRL", "GOAL_EXEC", -0.04, 0.76),
    ("IMPULSE_CTRL", "WORKING_MEM", -0.04, 0.76),
    ("IMPULSE_CTRL", "AMYGDALA", -0.05, 0.76),
    ("CORTEX_INH", "PREFRONTAL", -0.04, 0.76),
    ("CORTEX_INH", "SEMANTIC", -0.04, 0.76),
    ("CORTEX_INH", "SEMANTIC_HUB", -0.04, 0.78),
    ("CORTEX_INH", "WORKING_MEM", -0.04, 0.78),
    ("CORTEX_INH", "GOAL_EXEC", -0.04, 0.78),
    ("CORTEX_INH", "TOM_SOCIAL", -0.04, 0.76),
    ("CORTEX_INH", "METACOG", -0.04, 0.76),
    ("CORTEX_INH", "DREAM_GEN", -0.04, 0.76),
    ("CORTEX_INH", "INSULA", -0.04, 0.76),
    ("CORTEX_INH", "CURIOSITY_NET", -0.04, 0.76),
    ("CORTEX_INH", "CEREBELLUM", -0.04, 0.76),
    ("CORTEX_INH", "NORADREN", -0.04, 0.74),
    ("CORTEX_INH", "ACETYLCHOLINE", -0.03, 0.74),
    ("CORTEX_INH", "SEROTONIN", -0.03, 0.74),
    ("CORTEX_INH", "GLUTAMATE", -0.05, 0.78),
    ("WIT", "DANCAR", 0.36, 0.78),
    ("DOPAMINE", "DANCAR", 0.32, 0.78),
    ("ENDORPHIN", "DANCAR", 0.28, 0.78),
    ("PLAYFUL", "DANCAR", 0.18, 0.74),
    ("CEREBELLUM", "DANCAR", 0.22, 0.76),
    ("SOUND", "DANCAR", 0.14, 0.74),
    ("WIT", "BRINCAR_NINJA", 0.32, 0.78),
    ("CURIOUS", "BRINCAR_NINJA", 0.20, 0.74),
    ("ASSOC", "BRINCAR_NINJA", 0.24, 0.76),
    ("BOREDOM", "BRINCAR_NINJA", 0.16, 0.74),
    ("WIT", "PIADA", 0.40, 0.80),
    ("HIPPO", "PIADA", 0.26, 0.78),
    ("SEMANTIC", "PIADA", 0.28, 0.78),
    ("SEMANTIC_HUB", "PIADA", 0.24, 0.78),
    ("EMPATHY", "PIADA", 0.18, 0.74),
    ("HUMOR", "PIADA", 0.24, 0.78),
    ("DOPAMINE", "BOUNCE_JOY", 0.34, 0.78),
    ("ENDORPHIN", "BOUNCE_JOY", 0.30, 0.78),
    ("SEROTONIN", "BOUNCE_JOY", 0.24, 0.76),
    ("PLAYFUL", "BOUNCE_JOY", 0.26, 0.76),
    ("CEREBELLUM", "BOUNCE_JOY", 0.24, 0.76),
    ("TIRED", "STRETCH_YAWN", 0.26, 0.76),
    ("MELATONIN", "STRETCH_YAWN", 0.28, 0.78),
    ("CALM", "STRETCH_YAWN", 0.24, 0.76),
    ("SEROTONIN", "STRETCH_YAWN", 0.20, 0.74),
    ("CEREBELLUM", "STRETCH_YAWN", 0.20, 0.74),
    ("CURIOSITY_NET", "WIGGLE_EXCITE", 0.28, 0.78),
    ("DOPAMINE", "WIGGLE_EXCITE", 0.28, 0.78),
    ("ENDORPHIN", "WIGGLE_EXCITE", 0.24, 0.78),
    ("CEREBELLUM", "WIGGLE_EXCITE", 0.22, 0.76),
    ("CREATIVE", "WIGGLE_EXCITE", 0.20, 0.76),
    ("CURIOSITY_NET", "EXPLORE_PEEK", 0.34, 0.78),
    ("NORADREN", "EXPLORE_PEEK", 0.26, 0.76),
    ("SEMANTIC", "EXPLORE_PEEK", 0.24, 0.76),
    ("PREFRONTAL", "EXPLORE_PEEK", 0.20, 0.76),
    ("DOPAMINE", "CELEBRATE", 0.38, 0.80),
    ("ENDORPHIN", "CELEBRATE", 0.34, 0.80),
    ("SEROTONIN", "CELEBRATE", 0.24, 0.76),
    ("CEREBELLUM", "CELEBRATE", 0.28, 0.78),
    ("PREFRONTAL", "CELEBRATE", 0.18, 0.74),
    ("METACOG", "THINK_DEEP", 0.36, 0.80),
    ("PREFRONTAL", "THINK_DEEP", 0.28, 0.78),
    ("WORKING_MEM", "THINK_DEEP", 0.26, 0.78),
    ("SEMANTIC_HUB", "THINK_DEEP", 0.22, 0.76),
    ("DREAM_GEN", "DREAM_SHARE", 0.38, 0.80),
    ("HIPPO", "DREAM_SHARE", 0.26, 0.78),
    ("SEMANTIC_HUB", "DREAM_SHARE", 0.22, 0.76),
    ("OXYTOCIN", "DREAM_SHARE", 0.18, 0.76),
    ("GOAL_EXEC", "GOAL_PURSUE", 0.38, 0.80),
    ("PREFRONTAL", "GOAL_PURSUE", 0.26, 0.78),
    ("DOPAMINE", "GOAL_PURSUE", 0.24, 0.78),
    ("GLUTAMATE", "GOAL_PURSUE", 0.20, 0.76),
    ("TOM_SOCIAL", "EMPATHY_CHECK", 0.36, 0.80),
    ("OXYTOCIN", "EMPATHY_CHECK", 0.28, 0.78),
    ("EMPATHY", "EMPATHY_CHECK", 0.26, 0.78),
    ("INSULA", "EMPATHY_CHECK", 0.20, 0.76),
    ("GABA_TONIC", "SOOTHE_CALM", 0.34, 0.80),
    ("SEROTONIN", "SOOTHE_CALM", 0.28, 0.78),
    ("INSULA", "SOOTHE_CALM", 0.22, 0.76),
    ("CALM", "SOOTHE_CALM", 0.22, 0.76),
    ("SEMANTIC_HUB", "IDEA_SPARK", 0.34, 0.80),
    ("CURIOSITY_NET", "IDEA_SPARK", 0.28, 0.78),
    ("GLUTAMATE", "IDEA_SPARK", 0.24, 0.78),
    ("WIT", "IDEA_SPARK", 0.22, 0.76),
    ("OXYTOCIN", "BOND_NUZZLE", 0.38, 0.80),
    ("EMPATHY", "BOND_NUZZLE", 0.28, 0.78),
    ("SEROTONIN", "BOND_NUZZLE", 0.22, 0.76),
    ("ENDORPHIN", "BOND_NUZZLE", 0.20, 0.76),
    ("IMPULSE_CTRL", "DANCAR", -0.06, 0.68),
    ("IMPULSE_CTRL", "BRINCAR_NINJA", -0.06, 0.68),
    ("IMPULSE_CTRL", "PIADA", -0.05, 0.68),
    ("CORTEX_INH", "BOUNCE_JOY", -0.05, 0.68),
    ("CORTEX_INH", "WIGGLE_EXCITE", -0.05, 0.68),
    ("CORTEX_INH", "EXPLORE_PEEK", -0.05, 0.68),
    ("CORTEX_INH", "CELEBRATE", -0.05, 0.68),
    ("GABA_TONIC", "THINK_DEEP", -0.04, 0.68),
    ("GABA_TONIC", "GOAL_PURSUE", -0.04, 0.68),
    ("GABA_TONIC", "IDEA_SPARK", -0.04, 0.68),
    ("MEDIA_MUSIC", "PLAYFUL", 0.07, 0.76),
    ("MEDIA_MUSIC", "CALM", 0.05, 0.74),
    ("MEDIA_MUSIC", "WIT", 0.08, 0.76),
    ("MEDIA_MUSIC", "DOPAMINE", 0.09, 0.76),
    ("MEDIA_MUSIC", "ENDORPHIN", 0.10, 0.78),
    ("MEDIA_MUSIC", "DANCAR", 0.24, 0.78),
    ("MEDIA_VIDEO", "CURIOUS", 0.08, 0.76),
    ("MEDIA_VIDEO", "FOCUS", 0.05, 0.74),
    ("MEDIA_VIDEO", "WIT", 0.06, 0.74),
    ("MEDIA_VIDEO", "SEMANTIC", 0.08, 0.74),
    ("MEDIA_VIDEO", "SEMANTIC_HUB", 0.08, 0.76),
    ("MEDIA_VOICE", "CURIOUS", 0.09, 0.76),
    ("MEDIA_VOICE", "EMPATHY", 0.08, 0.76),
    ("MEDIA_VOICE", "TOM_SOCIAL", 0.09, 0.78),
    ("MEDIA_VOICE", "WIT", 0.09, 0.76),
    ("MEDIA_VOICE", "HIPPO", 0.07, 0.74),
    ("MEDIA_VOICE", "SEMANTIC", 0.08, 0.74),
    ("SCREEN_SCENE", "CURIOUS", 0.08, 0.76),
    ("SCREEN_SCENE", "ASSOC", 0.07, 0.76),
    ("SCREEN_SCENE", "WORKING_MEM", 0.08, 0.76),
    ("SCREEN_SCENE", "WIT", 0.07, 0.74),
    ("SCREEN_SCENE", "SEMANTIC", 0.08, 0.74),
    ("CURSOR_PLAY", "PLAYFUL", 0.10, 0.76),
    ("CURSOR_PLAY", "WIT", 0.08, 0.76),
    ("CURSOR_PLAY", "DOPAMINE", 0.08, 0.76),
    ("CURSOR_PLAY", "ENDORPHIN", 0.08, 0.76),
    ("CURSOR_PLAY", "CURSOR_POKE", 0.34, 0.80),
    ("PLAYFUL", "CURSOR_POKE", 0.20, 0.76),
    ("CURIOUS", "CURSOR_POKE", 0.16, 0.74),
    ("WIT", "CURSOR_POKE", 0.24, 0.76),
    ("DOPAMINE", "CURSOR_POKE", 0.20, 0.76),
    ("ALERT", "HIDE_BEHIND", 0.26, 0.76),
    ("GLOOM", "HIDE_BEHIND", 0.28, 0.76),
    ("FRUSTRATION", "HIDE_BEHIND", 0.16, 0.74),
    ("ASSOC", "HIDE_BEHIND", 0.14, 0.72),
    ("CALM", "HIDE_BEHIND", -0.10, 0.68),
    ("IMPULSE_CTRL", "HIDE_BEHIND", -0.05, 0.68),
    ("IMPULSE_CTRL", "CURSOR_POKE", -0.06, 0.68),
    ("MIC_VOICE", "TOM_SOCIAL", 0.16, 0.80),
    ("MIC_VOICE", "VOICE_PROSODY", 0.18, 0.82),
    ("MIC_VOICE", "SEMANTIC_HUB", 0.14, 0.78),
    ("MIC_VOICE", "HISTAMINE", 0.12, 0.78),
    ("MIC_ENERGY", "VOICE_PROSODY", 0.16, 0.80),
    ("MIC_ENERGY", "NORADREN", 0.10, 0.76),
    ("MIC_ENERGY", "AMYGDALA", 0.08, 0.74),
    ("MUSIC_PLAYING", "ANANDAMIDE", 0.18, 0.82),
    ("MUSIC_PLAYING", "CREATIVE_CORTEX", 0.16, 0.80),
    ("MUSIC_PLAYING", "ENDORPHIN", 0.12, 0.78),
    ("MUSIC_PLAYING", "DANCAR", 0.24, 0.78),
    ("SELF_PREF_MATCH", "SELF_IDENTITY", 0.18, 0.82),
    ("SELF_PREF_MATCH", "ANANDAMIDE", 0.14, 0.80),
    ("SELF_PREF_MATCH", "VASOPRESSIN", 0.12, 0.78),
    ("SELF_PREF_MATCH", "DOPAMINE", 0.12, 0.78),
    ("SELF_PREF_DISLIKE", "SELF_IDENTITY", 0.16, 0.80),
    ("SELF_PREF_DISLIKE", "INSULA", 0.14, 0.78),
    ("SELF_PREF_DISLIKE", "CORTISOL", 0.09, 0.76),
    ("FORGE_CURIOSITY", "FORGE_ENGINE", 0.20, 0.84),
    ("FORGE_CURIOSITY", "PREFRONTAL", 0.12, 0.78),
    ("FORGE_CURIOSITY", "ANANDAMIDE", 0.12, 0.78),
    ("AGENCY_DRIVE", "MOTOR_AGENCY", 0.20, 0.84),
    ("AGENCY_DRIVE", "CREATIVE_CORTEX", 0.14, 0.80),
    ("AGENCY_DRIVE", "HISTAMINE", 0.11, 0.78),
    ("MEME_FEEDBACK", "CREATIVE_CORTEX", 0.16, 0.80),
    ("MEME_FEEDBACK", "WIT", 0.14, 0.78),
    ("MEME_FEEDBACK", "DOPAMINE", 0.12, 0.78),
    ("MEME_FEEDBACK", "ANANDAMIDE", 0.12, 0.78),
    ("FATIGUE", "ADENOSINE", 0.18, 0.82),
    ("CIRCADIAN_NIGHT", "ADENOSINE", 0.14, 0.80),
    ("BOND_WARMTH", "VASOPRESSIN", 0.16, 0.82),
    ("CARESS", "VASOPRESSIN", 0.12, 0.78),
    ("ANANDAMIDE", "CREATIVE_CORTEX", 0.08, 0.82),
    ("ANANDAMIDE", "WIT", 0.06, 0.78),
    ("ANANDAMIDE", "SEROTONIN", 0.04, 0.76),
    ("ANANDAMIDE", "CORTISOL", -0.06, 0.78),
    ("ADENOSINE", "TIRED", 0.07, 0.80),
    ("ADENOSINE", "MELATONIN", 0.07, 0.80),
    ("ADENOSINE", "HISTAMINE", -0.07, 0.80),
    ("HISTAMINE", "ALERT", 0.04, 0.76),
    ("HISTAMINE", "CURIOSITY_NET", 0.06, 0.78),
    ("HISTAMINE", "ADENOSINE", -0.05, 0.78),
    ("VASOPRESSIN", "OXYTOCIN", 0.07, 0.80),
    ("VASOPRESSIN", "SELF_IDENTITY", 0.07, 0.80),
    ("VASOPRESSIN", "EMPATHY", 0.06, 0.78),
    ("CREATIVE_CORTEX", "FLOW_CREATE", 0.36, 0.80),
    ("ANANDAMIDE", "FLOW_CREATE", 0.28, 0.78),
    ("CREATIVE_CORTEX", "MEME_IMPULSE", 0.36, 0.80),
    ("WIT", "MEME_IMPULSE", 0.26, 0.78),
    ("MOTOR_AGENCY", "MEME_IMPULSE", 0.28, 0.78),
    ("HIPPO", "MEMORY_REMINISCE", 0.34, 0.80),
    ("SELF_IDENTITY", "MEMORY_REMINISCE", 0.28, 0.78),
    ("VASOPRESSIN", "LOYAL_GUARD", 0.36, 0.80),
    ("OXYTOCIN", "LOYAL_GUARD", 0.26, 0.78),
    ("SELF_IDENTITY", "LOYAL_GUARD", 0.24, 0.78),
    ("FORGE_ENGINE", "IDEA_SPARK", 0.26, 0.78),
    ("FORGE_ENGINE", "THINK_DEEP", 0.24, 0.78),
    ("VOICE_PROSODY", "PIADA", 0.18, 0.76),
    ("VOICE_PROSODY", "EMPATHY_CHECK", 0.18, 0.76),
    ("CREATIVE_CORTEX", "HOMEO_PLAST", 0.07, 0.78),
    ("SELF_IDENTITY", "HOMEO_PLAST", 0.06, 0.78),
    ("FORGE_ENGINE", "HOMEO_PLAST", 0.07, 0.78),
    ("MOTOR_AGENCY", "HOMEO_PLAST", 0.07, 0.78),
    ("HOMEO_PLAST", "CREATIVE_CORTEX", -0.04, 0.78),
    ("HOMEO_PLAST", "SELF_IDENTITY", -0.04, 0.78),
    ("HOMEO_PLAST", "FORGE_ENGINE", -0.04, 0.78),
    ("HOMEO_PLAST", "MOTOR_AGENCY", -0.04, 0.78),
    ("HOMEO_PLAST", "FLOW_CREATE", -0.04, 0.70),
    ("HOMEO_PLAST", "MEME_IMPULSE", -0.04, 0.70),
]

DECISION_MOTORS = {"SENTAR", "FUGIR", "CARTAZ", "CANTO", "TRAVESSURA", "PAPEL", "ACEITAR"}
EXPRESSIVE_MOTORS = {
    "DANCAR",
    "BRINCAR_NINJA",
    "PIADA",
    "HIDE_BEHIND",
    "CURSOR_POKE",
    "BOUNCE_JOY",
    "STRETCH_YAWN",
    "WIGGLE_EXCITE",
    "EXPLORE_PEEK",
    "CELEBRATE",
    "THINK_DEEP",
    "DREAM_SHARE",
    "GOAL_PURSUE",
    "EMPATHY_CHECK",
    "SOOTHE_CALM",
    "IDEA_SPARK",
    "BOND_NUZZLE",
    "FLOW_CREATE",
    "MEMORY_REMINISCE",
    "MEME_IMPULSE",
    "LOYAL_GUARD",
}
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

    def __init__(self, seed=None, temperament=None, noise_seed=None, scale_profile=DEFAULT_SCALE_PROFILE):
        self.seed = self.SEED if seed is None else seed
        self.temperament = dict(temperament or {})
        prof_key = str(scale_profile or DEFAULT_SCALE_PROFILE).strip().lower()
        if prof_key not in SCALE_PROFILES:
            prof_key = DEFAULT_SCALE_PROFILE
        self.scale_profile = prof_key
        cfg = SCALE_PROFILES[prof_key]

        rng = np.random.default_rng(self.seed)
        self.rng = np.random.default_rng(noise_seed) if noise_seed is not None else np.random.default_rng()

        self.pools = []
        self._pool_index = {}
        cursor = 0

        def add_pool(name, group, n, kind, center):
            nonlocal cursor
            pool = {
                "name": name,
                "group": group,
                "kind": kind,
                "start": cursor,
                "n": int(n),
                "center": center,
            }
            self._pool_index[name] = len(self.pools)
            self.pools.append(pool)
            cursor += int(n)
            return pool

        sens_n = int(cfg["sens_n"])
        inter_scale = float(cfg["inter_scale"])
        motor_n = int(cfg["motor_n"])

        n_sens_pools = len(SENSORY_SPEC)
        for i, name in enumerate(SENSORY_SPEC.keys()):
            add_pool(name, "sensory", sens_n, "sens", (0.05, 0.02 + i * (0.96 / max(1, n_sens_pools - 1))))

        for name, kind, base_n, _tau, _b, _bt, center in INTER_SPEC:
            scaled_n = max(24, int(round(base_n * inter_scale)))
            add_pool(name, "inter", scaled_n, kind, center)

        n_mot_pools = len(MOTOR_SPEC)
        for i, (name, _base_n, *_rest) in enumerate(MOTOR_SPEC):
            add_pool(name, "motor", motor_n, "exc", (0.95, 0.02 + i * (0.96 / max(1, n_mot_pools - 1))))

        self.N = cursor
        self.Ns = sum(p["n"] for p in self.pools if p["group"] == "sensory")
        self.Nl = self.N - self.Ns
        self._num_pools = len(self.pools)

        self.sensory_names = list(SENSORY_SPEC.keys())
        self.motor_names = [m[0] for m in MOTOR_SPEC]

        tau_m = np.full(self.N, 20.0)
        adapt_b = np.zeros(self.N)
        adapt_tau = np.full(self.N, 1.0)

        s_rate = np.zeros(self.Ns)
        s_d = np.zeros(self.Ns)
        s_tau_rec = np.ones(self.Ns)

        for name, _kind, _bn, tau, b, bt, _c in INTER_SPEC:
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            tau_m[sl], adapt_b[sl], adapt_tau[sl] = tau, b, bt

        for name, _bn, tau, b, bt in MOTOR_SPEC:
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            tau_m[sl], adapt_b[sl], adapt_tau[sl] = tau, b, bt

        for name, (_bn, rate, d, rec) in SENSORY_SPEC.items():
            p = self.pool(name)
            sl = slice(p["start"], p["start"] + p["n"])
            s_rate[sl], s_d[sl], s_tau_rec[sl] = rate, d, rec

        tau_m *= rng.uniform(0.9, 1.1, self.N)

        Ns = self.Ns
        self.decay = np.exp(-1.0 / tau_m[Ns:]).astype(np.float32)
        self.adapt_b = adapt_b[Ns:].astype(np.float32)
        self.adapt_decay = np.exp(-1.0 / (adapt_tau[Ns:] * 1000.0)).astype(np.float32)

        self.s_rate = s_rate.astype(np.float32)
        self.s_d = s_d.astype(np.float32)
        self.s_keep = (1.0 - s_d).astype(np.float32)
        self.s_rec = (0.001 / s_tau_rec).astype(np.float32)
        self.s_tau_rec = s_tau_rec
        self.s_prob = np.zeros(Ns, dtype=np.float32)

        def base_n_for(name):
            if name in SENSORY_SPEC:
                return 6.0
            if name in _BASE_POOL_N:
                return float(_BASE_POOL_N[name])
            return 10.0

        def motor_group(name):
            if name in DECISION_MOTORS:
                return 1
            if name in EXPRESSIVE_MOTORS:
                return 2
            return 0

        out_specs = {p["name"]: [] for p in self.pools}
        d_boost = float(cfg["density_boost"])
        c_mult = float(cfg["cortical_density_mult"])
        rec_d = float(cfg["recurrent_density"])
        mot_d = float(cfg["motor_lat_density"])
        p_sens_d = float(cfg["plastic_density"])
        p_inter_d = float(cfg["inter_plastic_density"])

        for pre, post, weight, density in CONNECTIONS:
            if pre in SENSORY_SPEC:
                weight *= self.temperament.get(f"{pre}->{post}", self.temperament.get(post, 1.0))
            a = self.pool(pre)
            d_new = min(0.92, max(0.05, density + d_boost))
            mf_scale = (base_n_for(pre) * density) / (a["n"] * d_new)
            out_specs[pre].append((post, float(weight * mf_scale), float(d_new)))

        for pre, post, weight, density in CORTICAL_CONNECTIONS:
            if pre in SENSORY_SPEC:
                weight *= self.temperament.get(f"{pre}->{post}", self.temperament.get(post, 1.0))
            a = self.pool(pre)
            d_eff = min(0.92, max(0.05, density * c_mult))
            ref_n = 6.0 if pre in SENSORY_SPEC else 14.0
            mf_scale = (ref_n * 0.6) / (a["n"] * d_eff)
            out_specs[pre].append((post, float(weight * mf_scale), float(d_eff)))

        for p in self.pools:
            if p["group"] == "inter":
                w_rec = -0.012 if p["kind"] == "inh" else 0.010
                mf_rec = (12.0 * 0.3) / (p["n"] * rec_d)
                out_specs[p["name"]].append((p["name"], float(w_rec * mf_rec), float(rec_d)))

        motors = [m[0] for m in MOTOR_SPEC]
        for a_name in motors:
            ga = motor_group(a_name)
            a_pool = self.pool(a_name)
            for b_name in motors:
                if a_name != b_name and ga == motor_group(b_name):
                    w_inh = -(STARTLE_INHIBITION if a_name == "STARTLE" else LATERAL_INHIBITION)
                    mf_scale = (10.0 * 0.7) / (a_pool["n"] * mot_d)
                    out_specs[a_name].append((b_name, float(w_inh * mf_scale), float(mot_d)))

        self.plastic_posts = list(PLASTIC_POSTS)
        self.post_sign = np.array([PLASTIC_POSTS[name] for name in self.plastic_posts], dtype=np.float64)
        self.inter_plastic_pools = list(INTER_PLASTIC_POOLS)
        inter_plastic_set = set(self.inter_plastic_pools)
        sens_name_set = set(self.sensory_names)

        plastic_rng = np.random.default_rng(self.seed + 1)
        self._sens_plastic_edges = {}
        self._inter_plastic_edges = {}

        indptr = np.zeros(self.N + 1, dtype=np.int32)
        col_chunks = []
        val_chunks = []
        edge_cursor = 0
        ln_norm = np.float32(1.0 / math.exp(0.25 ** 2 / 2.0))

        for pre_pool in self.pools:
            pre_name = pre_pool["name"]
            an = pre_pool["n"]
            row_start = pre_pool["start"]
            buf = np.zeros((an, self.Nl), dtype=np.float32)
            occupied = np.zeros((an, self.Nl), dtype=bool)

            for post_name, w_eff, d_eff in out_specs[pre_name]:
                b = self.pool(post_name)
                if b["start"] < Ns:
                    continue
                bs = b["start"] - Ns
                bn = b["n"]
                mask = rng.random((an, bn)) < d_eff
                if mask.any():
                    strength = (rng.lognormal(0.0, 0.25, (an, bn)).astype(np.float32) * ln_norm)
                    buf[:, bs:bs + bn] += (np.float32(w_eff) * strength * mask)
                    occupied[:, bs:bs + bn] |= mask

            p_blocks = []
            if pre_name in sens_name_set:
                p_scale = np.float32((6.0 * 0.5) / (an * p_sens_d))
                for post_name in self.plastic_posts:
                    b = self.pool(post_name)
                    if b["start"] < Ns:
                        continue
                    bs = b["start"] - Ns
                    bn = b["n"]
                    mask = plastic_rng.random((an, bn)) < p_sens_d
                    if mask.any():
                        strength = (plastic_rng.lognormal(0.0, 0.25, (an, bn)).astype(np.float32) * ln_norm)
                        weights = (mask * strength * p_scale).astype(np.float32)
                        occupied[:, bs:bs + bn] |= mask
                        p_blocks.append(("sens", pre_name, post_name, bs, bn, mask, weights))
            elif pre_name in inter_plastic_set:
                p_scale = np.float32((14.0 * 0.5) / (an * p_inter_d))
                for post_name in self.inter_plastic_pools:
                    if post_name == pre_name:
                        continue
                    b = self.pool(post_name)
                    if b["start"] < Ns:
                        continue
                    bs = b["start"] - Ns
                    bn = b["n"]
                    mask = plastic_rng.random((an, bn)) < p_inter_d
                    if mask.any():
                        strength = (plastic_rng.lognormal(0.0, 0.25, (an, bn)).astype(np.float32) * ln_norm)
                        weights = (mask * strength * p_scale).astype(np.float32)
                        occupied[:, bs:bs + bn] |= mask
                        p_blocks.append(("inter", pre_name, post_name, bs, bn, mask, weights))

            nz_r, nz_c = np.nonzero(occupied)
            row_counts = np.bincount(nz_r, minlength=an).astype(np.int32)
            row_offsets = np.empty(an + 1, dtype=np.int32)
            row_offsets[0] = 0
            np.cumsum(row_counts, out=row_offsets[1:])
            indptr[row_start + 1:row_start + an + 1] = edge_cursor + row_offsets[1:]

            if nz_r.size:
                col_chunks.append(nz_c.astype(np.int32))
                val_chunks.append(buf[nz_r, nz_c].astype(np.float32))

                if p_blocks:
                    edge_map = np.full((an, self.Nl), -1, dtype=np.int32)
                    edge_map[nz_r, nz_c] = np.arange(edge_cursor, edge_cursor + nz_r.size, dtype=np.int32)
                    for kind_p, pn, qn, bs, bn, mask, weights in p_blocks:
                        pr, pc = np.nonzero(mask)
                        e_idx = edge_map[pr, bs + pc]
                        e_sc = weights[pr, pc]
                        if kind_p == "sens":
                            self._sens_plastic_edges[(pn, qn)] = (e_idx, e_sc)
                        else:
                            self._inter_plastic_edges[(pn, qn)] = (e_idx, e_sc)

            edge_cursor += int(nz_r.size)

        self.csr_indptr = indptr
        self.csr_indices = np.concatenate(col_chunks) if col_chunks else np.empty(0, dtype=np.int32)
        self.csr_data = np.concatenate(val_chunks) if val_chunks else np.empty(0, dtype=np.float32)

        all_p_chunks = [v[0] for v in self._sens_plastic_edges.values()] + [v[0] for v in self._inter_plastic_edges.values()]
        if all_p_chunks:
            self._plastic_edge_ids = np.unique(np.concatenate(all_p_chunks))
            self._plastic_edge_base = self.csr_data[self._plastic_edge_ids].copy()
        else:
            self._plastic_edge_ids = np.empty(0, dtype=np.int32)
            self._plastic_edge_base = np.empty(0, dtype=np.float32)

        self._row_cols = [self.csr_indices[int(indptr[u]):int(indptr[u + 1])] for u in range(self.N)]
        self._row_vals = [self.csr_data[int(indptr[u]):int(indptr[u + 1])] for u in range(self.N)]

        self.learned = np.zeros((len(self.sensory_names), len(self.plastic_posts)), dtype=np.float64)
        self.eligibility = np.zeros(len(self.sensory_names), dtype=np.float64)
        self._levels = np.zeros(len(self.sensory_names), dtype=np.float64)

        n_ip = len(self.inter_plastic_pools)
        self.inter_learned = np.zeros((n_ip, n_ip), dtype=np.float64)
        self.inter_eligibility = np.zeros(n_ip, dtype=np.float64)
        self.inter_elig_fast = np.zeros(n_ip, dtype=np.float64)
        self.inter_elig_slow = np.zeros(n_ip, dtype=np.float64)
        self._applied_learned = np.zeros_like(self.learned)
        self._applied_inter = np.zeros_like(self.inter_learned)
        self.consolidation_count = 0
        self.neurogenesis_factor = 1.0
        self.dirty = False

        self._n_synapses_cache = int(np.count_nonzero(self.csr_data))
        self._synapses_dirty = False

        self.v = np.zeros(self.Nl, dtype=np.float32)
        self.a = np.zeros(self.Nl, dtype=np.float32)
        self.ref = np.zeros(self.Nl, dtype=np.int16)
        self.spikes = np.zeros(self.N, dtype=np.float32)
        self._active_idx = np.empty(0, dtype=np.intp)

        self.pre_gain = np.ones(self.N, dtype=np.float32)
        self.p = self.pre_gain[:Ns]

        self.trace = np.zeros(self.N, dtype=np.float32)

        neuron_pool = np.empty(self.N, dtype=np.int32)
        for i, p in enumerate(self.pools):
            neuron_pool[p["start"]:p["start"] + p["n"]] = i
        self._neuron_pool = neuron_pool
        self.pool_sizes = np.array([p["n"] for p in self.pools], dtype=float)
        self.pool_counts = np.zeros(len(self.pools), dtype=float)
        self.pool_rate = np.zeros(len(self.pools), dtype=float)

        pos = np.zeros((self.N, 2))
        for p in self.pools:
            cx, cy = p["center"]
            idx = np.arange(p["start"], p["start"] + p["n"])
            if p["group"] == "sensory":
                for k, i in enumerate(idx):
                    pos[i] = (cx + (k % 6) * 0.008, cy - 0.014 + (k // 6) * 0.009)
            else:
                pos[idx, 0] = cx + rng.normal(0, 0.016, p["n"])
                pos[idx, 1] = cy + rng.normal(0, 0.018, p["n"])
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
        self._lock = threading.RLock()
        self._thresh = np.empty(self.Nl, dtype=np.float32)

    def raster_snapshot(self):
        with self._lock:
            return list(self.raster)

    @property
    def csr_ram_mb(self) -> float:
        total = (
            self.csr_indptr.nbytes
            + self.csr_indices.nbytes
            + self.csr_data.nbytes
            + self._plastic_edge_ids.nbytes
            + self._plastic_edge_base.nbytes
        )
        return total / (1024.0 * 1024.0)

    @property
    def W_lif(self) -> np.ndarray:
        dense = np.zeros((self.N, self.Nl), dtype=np.float32)
        rows = np.repeat(np.arange(self.N, dtype=np.int32), np.diff(self.csr_indptr))
        dense[rows, self.csr_indices] = self.csr_data
        return dense

    @property
    def W(self) -> np.ndarray:
        full = np.zeros((self.N, self.N), dtype=np.float32)
        rows = np.repeat(np.arange(self.N, dtype=np.int32), np.diff(self.csr_indptr))
        full[rows, self.Ns + self.csr_indices] = self.csr_data
        return full

    @property
    def n_synapses(self) -> int:
        if self._synapses_dirty:
            self._n_synapses_cache = int(np.count_nonzero(self.csr_data))
            self._synapses_dirty = False
        return self._n_synapses_cache

    def pool(self, name):
        return self.pools[self._pool_index[name]]

    def stimulate(self, intensities):
        self.s_prob.fill(0.0)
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
            if level > 0.0:
                p = self.pool(name)
                sl = slice(p["start"], p["start"] + p["n"])
                self.s_prob[sl] = self.s_rate[sl] * np.float32(level * 0.001)

    def _substep(self, noise_row=None, sens_row=None):
        rng = self.rng
        Ns = self.Ns
        Nl = self.Nl
        active = self._active_idx
        v = self.v
        v *= self.decay
        if active.size:
            row_cols = self._row_cols
            row_vals = self._row_vals
            k_sens = int(np.searchsorted(active, Ns))
            if k_sens:
                pre_gain = self.pre_gain
                for u in active[:k_sens].tolist():
                    rc = row_cols[u]
                    if rc.size:
                        g = pre_gain[u]
                        if g == 1.0:
                            v[rc] += row_vals[u]
                        else:
                            v[rc] += row_vals[u] * g
            lif_act = active[k_sens:]
            n_lif = lif_act.size
            if n_lif:
                if n_lif <= 12:
                    for u in lif_act.tolist():
                        rc = row_cols[u]
                        if rc.size:
                            v[rc] += row_vals[u]
                else:
                    indptr = self.csr_indptr
                    csr_indices = self.csr_indices
                    csr_data = self.csr_data
                    splits = np.flatnonzero(np.diff(lif_act) != 1) + 1
                    if splits.size == 0:
                        s0 = int(indptr[lif_act[0]])
                        e0 = int(indptr[lif_act[-1] + 1])
                        if e0 > s0:
                            v += np.bincount(csr_indices[s0:e0], weights=csr_data[s0:e0], minlength=Nl).astype(np.float32)
                    else:
                        starts = np.empty(splits.size + 1, dtype=np.intp)
                        ends = np.empty(splits.size + 1, dtype=np.intp)
                        starts[0] = lif_act[0]
                        starts[1:] = lif_act[splits]
                        ends[:-1] = lif_act[splits - 1] + 1
                        ends[-1] = lif_act[-1] + 1
                        p0 = indptr[starts]
                        p1 = indptr[ends]
                        cols = np.concatenate([csr_indices[a0:b0] for a0, b0 in zip(p0.tolist(), p1.tolist())])
                        if cols.size:
                            vals = np.concatenate([csr_data[a0:b0] for a0, b0 in zip(p0.tolist(), p1.tolist())])
                            v += np.bincount(cols, weights=vals, minlength=Nl).astype(np.float32)

        if noise_row is not None:
            v += noise_row
        else:
            v += np.float32(NOISE_SIGMA) * rng.standard_normal(Nl, dtype=np.float32)

        in_ref = self.ref > 0
        if in_ref.any():
            v[in_ref] = 0.0
            self.ref[in_ref] -= 1
        np.maximum(v, np.float32(-0.5), out=v)

        np.add(np.float32(1.0), self.a, out=self._thresh)
        fired = v >= self._thresh
        self.a *= self.adapt_decay
        if fired.any():
            v[fired] = 0.0
            self.ref[fired] = T_REF
            self.a[fired] += self.adapt_b[fired]

        if sens_row is not None:
            s_fired = sens_row < self.s_prob
        else:
            s_fired = rng.random(Ns, dtype=np.float32) < self.s_prob

        if s_fired.any():
            self.p[s_fired] *= self.s_keep[s_fired]
        self.p += (np.float32(1.0) - self.p) * self.s_rec

        self.spikes[:Ns] = s_fired
        self.spikes[Ns:] = fired

        self.trace *= np.float32(TRACE_DECAY)
        new_active = np.flatnonzero(self.spikes)
        self._active_idx = new_active
        if new_active.size:
            self.trace[new_active] = np.float32(1.0)
            self.pool_counts += np.bincount(self._neuron_pool[new_active], minlength=self._num_pools)

    def step(self, dt_ms):
        with self._lock:
            n = int(max(1, min(400, round(dt_ms))))
            rng = self.rng
            has_sens = bool(np.any(self.s_prob > 0.0))
            if n >= 4:
                noise_batch = rng.standard_normal((n, self.Nl), dtype=np.float32)
                noise_batch *= np.float32(NOISE_SIGMA)
                sens_batch = rng.random((n, self.Ns), dtype=np.float32) if has_sens else None
            else:
                noise_batch = None
                sens_batch = None
            no_sens_row = np.ones(self.Ns, dtype=np.float32) if not has_sens else None
            for i in range(n):
                self._substep(
                    noise_batch[i] if noise_batch is not None else None,
                    sens_batch[i] if sens_batch is not None else no_sens_row,
                )
                if self.recording:
                    self._bin |= self.spikes > 0
                    if (self.time_ms + i + 1) % RASTER_BIN_MS == 0:
                        self.raster.append(self._bin)
                        self._bin = np.zeros(self.N, dtype=bool)

            dt_s = n * 0.001
            rate = self.pool_counts / (dt_s * self.pool_sizes)
            alpha = 1.0 - math.exp(-dt_s / READ_TAU)
            self.pool_rate = self.pool_rate + alpha * (rate - self.pool_rate)
            self.pool_counts.fill(0.0)
            self.time_ms += n

    def motor_activity(self):
        return {name: float(self.pool_rate[self._pool_index[name]]) for name in self.motor_names}

    def pool_rates(self):
        return {p["name"]: float(self.pool_rate[i]) for i, p in enumerate(self.pools)}

    def neuromodulator_rates(self):
        return {name: round(self._safe_rate(name), 2) for name in NEUROMODULATORS}

    def efficacy(self):
        out = {}
        for name in self.sensory_names:
            p = self.pool(name)
            out[name] = float(self.p[p["start"]:p["start"] + p["n"]].mean())
        return out

    def reset_habituation(self):
        with self._lock:
            self.p[:] = 1.0

    def _safe_rate(self, name: str) -> float:
        idx = self._pool_index.get(name)
        if idx is None:
            return 0.0
        val = float(self.pool_rate[idx])
        return val if math.isfinite(val) and val > 0.0 else 0.0

    def learn(self, reward, dt_s, rate):
        with self._lock:
            self._learn_locked(reward, dt_s, rate)

    def _learn_locked(self, reward, dt_s, rate):
        try:
            r_val = float(reward)
            dt_val = float(dt_s)
            rt_val = float(rate)
        except (TypeError, ValueError):
            return
        if not (math.isfinite(r_val) and math.isfinite(dt_val) and math.isfinite(rt_val)) or dt_val <= 0.0:
            return
        k = 1.0 - math.exp(-dt_val / ELIGIBILITY_TAU)
        k_fast = 1.0 - math.exp(-dt_val / STDP_FAST_TAU)
        k_slow = 1.0 - math.exp(-dt_val / STDP_SLOW_TAU)
        safe_levels = np.nan_to_num(self._levels, nan=0.0, posinf=1.0, neginf=0.0)
        self.eligibility += (safe_levels - self.eligibility) * k
        np.nan_to_num(self.eligibility, copy=False, nan=0.0, posinf=1.0, neginf=0.0)

        inter_act = np.array([
            min(1.0, self._safe_rate(name) / 35.0) for name in self.inter_plastic_pools
        ], dtype=np.float64)
        prev_fast = self.inter_elig_fast.copy()
        self.inter_eligibility += (inter_act - self.inter_eligibility) * k
        self.inter_elig_fast += (inter_act - self.inter_elig_fast) * k_fast
        self.inter_elig_slow += (inter_act - self.inter_elig_slow) * k_slow
        np.nan_to_num(self.inter_eligibility, copy=False, nan=0.0, posinf=1.0, neginf=0.0)
        np.nan_to_num(self.inter_elig_fast, copy=False, nan=0.0, posinf=1.0, neginf=0.0)
        np.nan_to_num(self.inter_elig_slow, copy=False, nan=0.0, posinf=1.0, neginf=0.0)

        if r_val == 0.0:
            return

        dopa_hz = self._safe_rate("DOPAMINE")
        sero_hz = self._safe_rate("SEROTONIN")
        nora_hz = self._safe_rate("NORADREN")
        ach_hz = self._safe_rate("ACETYLCHOLINE")
        oxy_hz = self._safe_rate("OXYTOCIN")
        endo_hz = self._safe_rate("ENDORPHIN")
        cort_hz = self._safe_rate("CORTISOL")
        mela_hz = self._safe_rate("MELATONIN")
        gaba_hz = self._safe_rate("GABA_TONIC")
        glut_hz = self._safe_rate("GLUTAMATE")
        anan_hz = self._safe_rate("ANANDAMIDE")
        aden_hz = self._safe_rate("ADENOSINE")
        hist_hz = self._safe_rate("HISTAMINE")
        vaso_hz = self._safe_rate("VASOPRESSIN")

        dopa_gain = 1.0 + min(0.85, dopa_hz / 40.0)
        nora_gain = 1.0 + min(0.60, nora_hz / 45.0)
        ach_gain = 1.0 + min(0.45, ach_hz / 50.0)
        glut_gain = 1.0 + min(0.40, glut_hz / 45.0)
        anan_gain = 1.0 + min(0.32, anan_hz / 50.0)
        hist_gain = 1.0 + min(0.25, hist_hz / 55.0)
        vaso_gain = 1.0 + (min(0.28, vaso_hz / 55.0) if r_val > 0.0 else -min(0.15, vaso_hz / 80.0))
        oxy_gain = 1.0 + (min(0.35, oxy_hz / 50.0) if r_val > 0.0 else -min(0.20, oxy_hz / 70.0))
        endo_gain = 1.0 + (min(0.30, endo_hz / 50.0) if r_val > 0.0 else -min(0.20, endo_hz / 70.0))
        sero_buffer = 1.0 - min(0.35, sero_hz / 60.0) if r_val < 0.0 else (1.0 + min(0.25, sero_hz / 60.0))
        cort_mod = (1.0 - min(0.30, cort_hz / 60.0)) if r_val > 0.0 else (1.0 + min(0.25, cort_hz / 60.0))
        gaba_damp = max(0.65, 1.0 - min(0.30, gaba_hz / 70.0))
        mela_damp = max(0.75, 1.0 - min(0.20, mela_hz / 75.0))
        aden_damp = max(0.72, 1.0 - min(0.22, aden_hz / 75.0))

        ng_scale = max(0.60, min(1.15, float(getattr(self, "neurogenesis_factor", 1.0))))
        eff_rate = (
            rt_val * dopa_gain * nora_gain * ach_gain * glut_gain * anan_gain * hist_gain
            * vaso_gain * oxy_gain * endo_gain * sero_buffer * cort_mod * gaba_damp
            * mela_damp * aden_damp * ng_scale
        )
        eff_rate = min(rt_val * 4.2, max(rt_val * 0.25, eff_rate))

        delta = eff_rate * r_val * dt_val * np.outer(self.eligibility, self.post_sign)
        np.nan_to_num(delta, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
        self.learned = np.clip(self.learned + delta, LEARN_MIN, LEARN_MAX)

        ltp = np.outer(prev_fast, inter_act)
        ltd = np.outer(inter_act, self.inter_elig_slow)
        stdp_matrix = 0.65 * np.outer(self.inter_eligibility, inter_act) + 0.55 * ltp - 0.30 * ltd
        np.fill_diagonal(stdp_matrix, 0.0)
        inter_delta = eff_rate * 0.50 * r_val * dt_val * stdp_matrix
        np.nan_to_num(inter_delta, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
        self.inter_learned = np.clip(self.inter_learned + inter_delta, INTER_LEARN_MIN, INTER_LEARN_MAX)
        self.dirty = True
        self._apply_learning(full=False)

    def consolidate_synapses(self, boost=1.12, prune_thresh=0.002):
        with self._lock:
            mela_bonus = min(0.06, self._safe_rate("MELATONIN") / 300.0)
            eff_boost = float(boost) + mela_bonus
            strong = np.abs(self.learned) >= prune_thresh
            weak = ~strong
            self.learned[strong] = np.clip(self.learned[strong] * eff_boost, LEARN_MIN, LEARN_MAX)
            self.learned[weak] *= 0.65

            inter_strong = np.abs(self.inter_learned) >= (prune_thresh * 0.6)
            self.inter_learned[inter_strong] = np.clip(
                self.inter_learned[inter_strong] * (1.0 + (eff_boost - 1.0) * 0.75),
                INTER_LEARN_MIN,
                INTER_LEARN_MAX,
            )
            self.inter_learned[~inter_strong] *= 0.65
            np.fill_diagonal(self.inter_learned, 0.0)

            mean_abs = float(np.abs(self.learned).mean())
            if mean_abs > 0.032:
                self.learned *= 0.032 / mean_abs
            inter_mean_abs = float(np.abs(self.inter_learned).mean())
            if inter_mean_abs > 0.018:
                self.inter_learned *= 0.018 / inter_mean_abs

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

        data = self.csr_data
        if full:
            if self._plastic_edge_ids.size:
                data[self._plastic_edge_ids] = self._plastic_edge_base
            for i, c in enumerate(self.sensory_names):
                for j, post in enumerate(self.plastic_posts):
                    w_val = float(self.learned[i, j])
                    if w_val == 0.0:
                        continue
                    edges = self._sens_plastic_edges.get((c, post))
                    if edges is not None:
                        e_idx, e_sc = edges
                        data[e_idx] += np.float32(w_val) * e_sc
            for i, pre in enumerate(self.inter_plastic_pools):
                for j, post in enumerate(self.inter_plastic_pools):
                    if i == j:
                        continue
                    w_val = float(self.inter_learned[i, j])
                    if w_val == 0.0:
                        continue
                    edges = self._inter_plastic_edges.get((pre, post))
                    if edges is not None:
                        e_idx, e_sc = edges
                        data[e_idx] += np.float32(w_val) * e_sc
            self._applied_learned[:] = self.learned
            self._applied_inter[:] = self.inter_learned
            self._synapses_dirty = True
            return

        d_sens = self.learned - self._applied_learned
        nz_s = np.argwhere(np.abs(d_sens) > 2e-6)
        changed = False
        for i, j in nz_s:
            dw = float(d_sens[i, j])
            edges = self._sens_plastic_edges.get((self.sensory_names[i], self.plastic_posts[j]))
            if edges is not None:
                e_idx, e_sc = edges
                data[e_idx] += np.float32(dw) * e_sc
            self._applied_learned[i, j] = self.learned[i, j]
            changed = True

        d_inter = self.inter_learned - self._applied_inter
        nz_i = np.argwhere(np.abs(d_inter) > 2e-6)
        for i, j in nz_i:
            if i == j:
                continue
            dw = float(d_inter[i, j])
            edges = self._inter_plastic_edges.get((self.inter_plastic_pools[i], self.inter_plastic_pools[j]))
            if edges is not None:
                e_idx, e_sc = edges
                data[e_idx] += np.float32(dw) * e_sc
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
            "version": 7,
            "scale_profile": self.scale_profile,
            "neurons": int(self.N),
            "sensory": int(self.Ns),
            "inter": int(n_inter),
            "motor": int(n_motor),
            "pools": len(self.pools),
            "synapses": int(self.n_synapses),
            "plastic_pathways": int(len(self._sens_plastic_edges) + len(self._inter_plastic_edges)),
            "active_plastic": active_plastic,
            "consolidations": int(self.consolidation_count),
            "neurogenesis_factor": round(float(self.neurogenesis_factor), 3),
            "csr_ram_mb": round(self.csr_ram_mb, 2),
            "neuromodulators_count": len(NEUROMODULATORS),
            "dopamine_hz": round(rates.get("DOPAMINE", 0.0), 2),
            "serotonin_hz": round(rates.get("SEROTONIN", 0.0), 2),
            "noradren_hz": round(rates.get("NORADREN", 0.0), 2),
            "acetylcholine_hz": round(rates.get("ACETYLCHOLINE", 0.0), 2),
            "oxytocin_hz": round(rates.get("OXYTOCIN", 0.0), 2),
            "endorphin_hz": round(rates.get("ENDORPHIN", 0.0), 2),
            "cortisol_hz": round(rates.get("CORTISOL", 0.0), 2),
            "melatonin_hz": round(rates.get("MELATONIN", 0.0), 2),
            "gaba_hz": round(rates.get("GABA_TONIC", 0.0), 2),
            "glutamate_hz": round(rates.get("GLUTAMATE", 0.0), 2),
            "anandamide_hz": round(rates.get("ANANDAMIDE", 0.0), 2),
            "adenosine_hz": round(rates.get("ADENOSINE", 0.0), 2),
            "histamine_hz": round(rates.get("HISTAMINE", 0.0), 2),
            "vasopressin_hz": round(rates.get("VASOPRESSIN", 0.0), 2),
            "hippo_hz": round(rates.get("HIPPO", 0.0), 2),
            "wit_hz": round(rates.get("WIT", 0.0), 2),
            "assoc_hz": round(rates.get("ASSOC", 0.0), 2),
            "empathy_hz": round(rates.get("EMPATHY", 0.0), 2),
            "prefrontal_hz": round(rates.get("PREFRONTAL", 0.0), 2),
            "curiosity_net_hz": round(rates.get("CURIOSITY_NET", 0.0), 2),
            "semantic_hz": round(rates.get("SEMANTIC", 0.0), 2),
            "cerebellum_hz": round(rates.get("CEREBELLUM", 0.0), 2),
            "working_mem_hz": round(rates.get("WORKING_MEM", 0.0), 2),
            "goal_exec_hz": round(rates.get("GOAL_EXEC", 0.0), 2),
            "tom_social_hz": round(rates.get("TOM_SOCIAL", 0.0), 2),
            "metacog_hz": round(rates.get("METACOG", 0.0), 2),
            "dream_gen_hz": round(rates.get("DREAM_GEN", 0.0), 2),
            "semantic_hub_hz": round(rates.get("SEMANTIC_HUB", 0.0), 2),
            "amygdala_hz": round(rates.get("AMYGDALA", 0.0), 2),
            "insula_hz": round(rates.get("INSULA", 0.0), 2),
            "creative_cortex_hz": round(rates.get("CREATIVE_CORTEX", 0.0), 2),
            "self_identity_hz": round(rates.get("SELF_IDENTITY", 0.0), 2),
            "voice_prosody_hz": round(rates.get("VOICE_PROSODY", 0.0), 2),
            "forge_engine_hz": round(rates.get("FORGE_ENGINE", 0.0), 2),
            "motor_agency_hz": round(rates.get("MOTOR_AGENCY", 0.0), 2),
        }

    def set_neurogenesis_factor(self, value: float) -> float:
        with self._lock:
            self.neurogenesis_factor = max(0.60, min(1.00, float(value)))
            return self.neurogenesis_factor

    def export_runtime_state(self) -> dict:
        with self._lock:
            return {
                "learned": self.learned.copy(),
                "inter_learned": self.inter_learned.copy(),
                "eligibility": self.eligibility.copy(),
                "inter_eligibility": self.inter_eligibility.copy(),
                "inter_elig_fast": self.inter_elig_fast.copy(),
                "inter_elig_slow": self.inter_elig_slow.copy(),
                "p": self.p.copy(),
                "pool_rate": self.pool_rate.copy(),
                "consolidation_count": int(self.consolidation_count),
                "neurogenesis_factor": float(self.neurogenesis_factor),
                "time_ms": float(self.time_ms),
            }

    def import_runtime_state(self, state: dict) -> bool:
        if not isinstance(state, dict):
            return False
        with self._lock:
            if "learned" in state and np.shape(state["learned"]) == self.learned.shape:
                self.learned[:] = np.clip(state["learned"], LEARN_MIN, LEARN_MAX)
            if "inter_learned" in state and np.shape(state["inter_learned"]) == self.inter_learned.shape:
                self.inter_learned[:] = np.clip(state["inter_learned"], INTER_LEARN_MIN, INTER_LEARN_MAX)
            if "eligibility" in state and np.shape(state["eligibility"]) == self.eligibility.shape:
                self.eligibility[:] = state["eligibility"]
            if "inter_eligibility" in state and np.shape(state["inter_eligibility"]) == self.inter_eligibility.shape:
                self.inter_eligibility[:] = state["inter_eligibility"]
            if "inter_elig_fast" in state and np.shape(state["inter_elig_fast"]) == self.inter_elig_fast.shape:
                self.inter_elig_fast[:] = state["inter_elig_fast"]
            if "inter_elig_slow" in state and np.shape(state["inter_elig_slow"]) == self.inter_elig_slow.shape:
                self.inter_elig_slow[:] = state["inter_elig_slow"]
            if "p" in state:
                p_arr = np.asarray(state["p"], dtype=np.float32)
                if p_arr.shape == self.p.shape:
                    self.p[:] = np.clip(p_arr, 0.0, 1.0)
                elif p_arr.ndim == 1 and p_arr.size > 0:
                    self.p[:] = np.interp(np.linspace(0.0, 1.0, self.p.size), np.linspace(0.0, 1.0, p_arr.size), p_arr).astype(np.float32)
            if "pool_rate" in state and np.shape(state["pool_rate"]) == self.pool_rate.shape:
                self.pool_rate[:] = state["pool_rate"]
            if "consolidation_count" in state:
                self.consolidation_count = max(0, int(state["consolidation_count"]))
            if "neurogenesis_factor" in state:
                self.neurogenesis_factor = max(0.60, min(1.00, float(state["neurogenesis_factor"])))
            if "time_ms" in state:
                self.time_ms = max(0.0, float(state["time_ms"]))
            self._apply_learning(full=True)
            return True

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
        return (
            f"Super Cérebro LIF v7 ({self.scale_profile.upper()}) · "
            f"{n_fmt} neurônios, {s_fmt} sinapses ({len(self.pools)} núcleos, {len(NEUROMODULATORS)} neuromoduladores, STDP)"
        )

    def to_state_dict(self):
        with self._lock:
            return {
                "version": 1,
                "seed": self.seed,
                "scale_profile": self.scale_profile,
                "saved_at": time.time(),
                "efficacy": {
                    name: [
                        round(float(x), 5)
                        for x in self.p[self.pool(name)["start"]:self.pool(name)["start"] + self.pool(name)["n"]]
                    ]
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
        with self._lock:
            return self._load_locked(path)

    def _load_locked(self, path):
        data = read_json(path, default=None)
        if not isinstance(data, dict):
            return False
        try:
            if data.get("version") != 1 or data.get("seed") != self.seed:
                return False
            elapsed = max(0.0, time.time() - valor_real(data["saved_at"], 0.0, 1e13))
            lv = int(data.get("learned_version") or 1)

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
                if saved.ndim != 1 or saved.size == 0 or not np.isfinite(saved).all() or ((saved < 0) | (saved > 1)).any():
                    return False
                if saved.shape == (p["n"],):
                    expanded = saved
                elif saved.size in (6, 12, 14, 16, 20, 22, 24) or lv < 7:
                    expanded = np.interp(np.linspace(0.0, 1.0, p["n"]), np.linspace(0.0, 1.0, saved.size), saved)
                else:
                    return False
                recuperado[name] = np.clip(1.0 - (1.0 - expanded) * np.exp(-elapsed / self.s_tau_rec[sl]), 0.0, 1.0)

            self.learned[:] = learned
            self.inter_learned[:] = inter_learned
            raw_cons = data.get("consolidation_count")
            self.consolidation_count = max(0, int(raw_cons)) if raw_cons is not None else 0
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
        ("BOND_WARMTH", {"BOND_WARMTH": 1.0, "CARESS": 0.9}, 5),
        ("STRESS_LOAD", {"STRESS_LOAD": 1.0}, 5),
        ("GOAL_DRIVE", {"GOAL_DRIVE": 1.0, "CURIOSITY_PEAK": 0.9}, 5),
        ("CIRCADIAN_NIGHT", {"CIRCADIAN_NIGHT": 1.0, "DREAM_ECHO": 0.8}, 5),
    ]

    for label, stim, secs in scenarios:
        fresh = LIFBrain()
        _run(fresh, {}, 2)
        peak = _run(fresh, stim, secs)
        log(f"{label:<20} {_fmt(peak)}")


if __name__ == "__main__":
    demo()
