from ..ajustes import ATIVIDADE_MINIMA_VOO, ESPERA_FOGOS, EUFORIA_MAXIMA
from ..log import log
from ..world.fireworks import Fireworks

RITMO_EUFORIA = 0.1
DESCANSO_EUFORIA = 0.08
ALEGRIA_PARA_CHEIO = 6.0


class FestaController:
    def __init__(self, debug):
        self.fogos = Fireworks()
        self.euforia = 0.0
        self.pronto_em = 0.0
        self.debug = debug

    def tick(self, now, motor, emocao, corpo, pode_soltar, dt=0.1):
        alegria = max(0.0, motor["CHEER"] - ATIVIDADE_MINIMA_VOO)
        passos = dt / 0.1
        self.euforia += passos * (RITMO_EUFORIA * alegria / ALEGRIA_PARA_CHEIO - RITMO_EUFORIA * DESCANSO_EUFORIA)
        self.euforia = max(0.0, min(EUFORIA_MAXIMA, self.euforia))
        if self.euforia >= 1.0 and emocao == "feliz" and now >= self.pronto_em and pode_soltar:
            self.fogos.launch(corpo.x, corpo.y - 30)
            self.euforia = 0.0
            self.pronto_em = now + ESPERA_FOGOS
            if self.debug():
                log("[fogos] soltou um fogo (alegria da rede)")
            return True
        return False

    def fechar(self):
        self.fogos.close()
