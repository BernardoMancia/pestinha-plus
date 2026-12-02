import time

from ..core.emotion import EYE_SHAPES
from ..core.motor import MotorTone
from ..ajustes import DURACAO_CARINHO as CARESS_HOLD, FELIZ_APOS_CARINHO


class PetState:
    def __init__(self):
        self.emotion = "observando"
        self.shape = dict(EYE_SHAPES["observando"])
        self.gaze = (0.0, 0.0)
        self.shake = 0.0
        self.tone = MotorTone()
        self.protest_stage = 0
        self.show_label = False
        self.allow_drag = True
        self.allow_poke = True
        self.blink_until = 0.0
        self.caress_until = 0.0
        self.feliz_ate = 0.0
        self.dizzy_until = 0.0
        self.pressing = False
        self.at_desk = False
        self.desk_top = None
        self.castigo = False

    def mark_caress(self, now=None):
        now = time.monotonic() if now is None else now
        self.caress_until = now + CARESS_HOLD
        self.feliz_ate = now + FELIZ_APOS_CARINHO

    def feliz_fechado(self, now=None):
        return (time.monotonic() if now is None else now) < self.feliz_ate

    def caressing(self, now=None):
        return (time.monotonic() if now is None else now) < self.caress_until

    def dizzy(self, now=None):
        return (time.monotonic() if now is None else now) < self.dizzy_until
