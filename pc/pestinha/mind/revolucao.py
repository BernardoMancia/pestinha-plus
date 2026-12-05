import random

from ..body.bolinha import Ball
from ..ajustes import GANHO_PAPEL
from ..body.toy import bounce_off, push_from_cursor

MAXIMO_PAPEIS = 40
VIDA_PAPEL = 10.0


class RevolucaoController:
    def __init__(self, play, debug, sprite=None):
        self.play = play
        self.sprite = sprite
        self.papeis = []
        self.debug = debug

    def tick(self, now, dt, limites, cursor, vel_cursor, corpo, visivel, revoltado, obstaculos, papel_hz, screens=None):
        if revoltado and len(self.papeis) < MAXIMO_PAPEIS and random.random() < papel_hz * GANHO_PAPEL * dt:
            self._atirar(now, cursor, corpo, visivel)
        self._mover(now, dt, limites, cursor, vel_cursor, obstaculos, screens=screens)

    def _atirar(self, now, cursor, corpo, visivel):
        papel = Ball(corpo.x, corpo.y - 40, kind="papel", sprite=self.sprite)
        self.play.throw_at(papel, cursor, 0.8, corpo.x, corpo.y - 40)
        papel.setVisible(visivel)
        self.papeis.append({"bola": papel, "nascimento": now, "ultimo_empurrao": -1e9})

    def _mover(self, now, dt, limites, cursor, vel_cursor, obstaculos, screens=None):
        vivos = []
        for papel in self.papeis:
            bola = papel["bola"]
            if now - papel["nascimento"] > VIDA_PAPEL:
                bola.close()
                bola.deleteLater()
                continue
            bola.step(dt, limites, screens=screens)
            bounce_off(bola, obstaculos)
            papel["ultimo_empurrao"] = push_from_cursor(bola, cursor, vel_cursor, now, papel["ultimo_empurrao"])
            vivos.append(papel)
        self.papeis = vivos

    def janelas(self):
        return [p["bola"] for p in self.papeis]

    def esconder(self):
        for papel in self.papeis:
            papel["bola"].setVisible(False)

    def fechar(self):
        for papel in self.papeis:
            papel["bola"].close()
            papel["bola"].deleteLater()
        self.papeis = []
