import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen

from ..core.protesto import load_signs
from ..core.screens import screen_for_point
from ..ajustes import CARGA_FUGA_HZ_S, GANHO_CARTAZ, LIMIAR_FUGA_HZ
from ..log import log
from ..mathutil import valor_real
from ..plataforma.monitors import active_screen_rects
from ..store import read_json, write_json
from ..world.arrastavel import FloatingWidget
from ..world.cartazes import SignThing

TEXTO_PLAQUINHA = "CANTINHO\nDO CASTIGO"
PLAQUINHA_W, PLAQUINHA_H = 190, 150
CONTORNO = QColor("#222222")
TEMPO_FUGA = 30.0
ALTURA_CANTO = 240
FOLGA_BASE = 40
MARGEM_FUGA = 40
INTERVALO_TOPO = 0.25
OLHAR_HZ = 3.0
COSTAS_HZ = 3.0
ESPERA_POUSO = 3.0
LIMIAR_PERDAO_HZ = 12.0
RANCOR_SOBE_S = 120.0
RANCOR_DESCE_S = 600.0
RECEIO_POR_FALHA = 0.3
RECEIO_DESCE_S = 1800.0
JANELA_RECAPTURA = 60.0
JANELA_CASTIGO_ENSINA = 20.0
DURACAO_PUNICAO = 1.0
PUNICAO = -1.0
RAIO_VISITA = 160.0
TAU_VISITA = 1.0
DISTANCIA_PLACA = 260.0
DISTANCIA_AVISO = 500.0
CARTAZ_MIN_S = 8.0
MEMORIA_POR_FUGA = 0.2


class PlaquinhaCanto(FloatingWidget):

    def __init__(self, app):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        padrao = (screen.x() + 10, screen.bottom() - PLAQUINHA_H + 1)
        super().__init__(app, "castigo", "Cantinho do castigo", (PLAQUINHA_W, PLAQUINHA_H),
                         (PLAQUINHA_W, PLAQUINHA_H), padrao)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        placa = QRectF(8, 8, w - 16, 100)
        p.setPen(QPen(CONTORNO, 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(45, 104), QPointF(34, h - 4))
        p.drawLine(QPointF(w - 45, 104), QPointF(w - 34, h - 4))
        p.setPen(QPen(CONTORNO, 4))
        p.setBrush(QColor("#ffd84d"))
        p.drawRoundedRect(placa.translated(4, 5), 12, 12)
        p.drawRoundedRect(placa, 12, 12)
        p.setPen(QColor("#c0392b"))
        area = placa.adjusted(8, 6, -8, -6)
        tamanho = 16
        while tamanho > 7 and QFontMetrics(QFont("Arial Black", tamanho)).boundingRect(
                area.toRect(), Qt.AlignCenter | Qt.TextWordWrap, TEXTO_PLAQUINHA).height() > area.height():
            tamanho -= 1
        p.setFont(QFont("Arial Black", tamanho))
        p.drawText(area, Qt.AlignCenter | Qt.TextWordWrap, TEXTO_PLAQUINHA)
        p.end()


class CastigoController:
    def __init__(self, app, debug):
        self.app = app
        self.path = app.pet_paths.castigo
        self.behavior = app.behavior
        self.debug = debug
        data = read_json(self.path, default={})
        vitorias = data.get("vitorias", {}) if isinstance(data, dict) else {}
        try:
            fugas = valor_real(vitorias.get("fugir", 0.0), 0.0, 1e9)
        except (TypeError, ValueError, AttributeError):
            fugas = 0.0
        self.vitorias = {"fugir": fugas}
        self.rancor = self._fracao(data, "rancor")
        self.receio = self._fracao(data, "receio")
        self.visita = 0.0
        self.punicao_ate = 0.0
        self.ultima_fuga_em = None
        self.ultimo = None
        self.ativo = False
        self.plaquinha = None
        self.cartaz = None
        self.dentro = False
        self.entrou = 0.0
        self.proxima = 0.0
        self.modo = "quieto"
        self.zona_fuga = None
        self.fuga_para_direita = True
        self.fuga = None
        self.estado = None
        self.segurado = False
        self.vontade_fuga = 0.0
        self.cartaz_desde = 0.0
        self.visivel = True
        self.entrada_pendente = None
        self.ultimo_topo = -1e9

    @staticmethod
    def _fracao(data, chave):
        try:
            return valor_real(data.get(chave, 0.0), 0.0, 1.0) if isinstance(data, dict) else 0.0
        except (TypeError, ValueError):
            return 0.0

    @property
    def fuga(self):
        return self._fuga

    @fuga.setter
    def fuga(self, inicio):
        self._fuga = inicio
        if inicio is None:
            self.zona_fuga = None
        elif self.plaquinha is not None:
            x0 = self.plaquinha.x()
            self.zona_fuga = (x0, x0 + self.plaquinha.width())
            cx = x0 + self.plaquinha.width() / 2.0
            cy = self.plaquinha.y() + self.plaquinha.height() / 2.0
            sc = screen_for_point(cx, cy, active_screen_rects(True))
            centro_tela = (sc[0] + sc[2]) / 2.0
            self.fuga_para_direita = cx < centro_tela


    def toggle(self, bounds):
        self.ativo = not self.ativo
        if self.ativo:
            self._mostrar_plaquinha()
        else:
            self._soltar(self.estado)
            self._cancelar_fuga()
            if self.plaquinha is not None:
                self.plaquinha.hide()
        if self.debug():
            log(f"[castigo] {'ligado' if self.ativo else 'desligado'}")

    def set_visible(self, visible):
        self.visivel = visible
        if self.plaquinha is not None:
            self.plaquinha.setVisible(visible and self.ativo)

    def pausar(self, state):
        if self.dentro:
            self._soltar(state)
        self._cancelar_fuga()

    def _mostrar_plaquinha(self):
        if self.plaquinha is None:
            self.plaquinha = PlaquinhaCanto(self.app)
        self.plaquinha.setVisible(self.visivel)

    def _zona(self, bounds):
        _left, _top, _right, bottom = bounds
        x0 = self.plaquinha.x()
        base = min(bottom, self.plaquinha.y() + self.plaquinha.height() + FOLGA_BASE)
        return x0, x0 + self.plaquinha.width(), base - ALTURA_CANTO, base

    def _no_canto(self, body, bounds):
        if self.plaquinha is None:
            return False
        x0, x1, y0, y1 = self._zona(bounds)
        return x0 <= body.x <= x1 and y0 <= body.y <= y1


    def sinais(self, body=None):
        placa = 0.0
        if self.ativo and self.plaquinha is not None and self.plaquinha.isVisible():
            if self.dentro or body is None:
                placa = 1.0
            else:
                c = self.plaquinha.geometry().center()
                placa = max(0.0, 1.0 - math.hypot(body.x - c.x(), body.y - c.y()) / DISTANCIA_AVISO)
        return {
            "PRESO": 1.0 if self.dentro else 0.0,
            "LEMBRA_FUGA": self.memoria_fuga(),
            "PLACA": placa,
            "VISITA": self.visita if self.dentro else 0.0,
            "RECEIO": self.receio,
            "RANCOR": self.rancor,
        }

    def perto_da_placa(self, body):
        if not self.ativo or self.plaquinha is None or not body.held:
            return False
        g = self.plaquinha.geometry()
        return math.hypot(body.x - g.center().x(), body.y - g.center().y()) < DISTANCIA_PLACA

    def punicao(self, now):
        return PUNICAO if now < self.punicao_ate else 0.0

    def tick_lento(self, dt):
        if self.dentro:
            self.rancor = min(1.0, self.rancor + dt / RANCOR_SOBE_S)
        else:
            self.rancor = max(0.0, self.rancor - dt / RANCOR_DESCE_S)
        self.receio = max(0.0, self.receio - dt / RECEIO_DESCE_S)

    def deslocar(self, segundos):
        if self._fuga is not None:
            self._fuga += segundos
        for nome in ("entrada_pendente", "ultima_fuga_em"):
            if getattr(self, nome) is not None:
                setattr(self, nome, getattr(self, nome) + segundos)
        self.punicao_ate += segundos
        self.cartaz_desde += segundos
        self.entrou += segundos
        if self.ultimo is not None:
            self.ultimo += segundos

    def memoria_fuga(self):
        return min(1.0, MEMORIA_POR_FUGA * self.vitorias["fugir"])

    def act(self, now, body, bounds, cursor, state, motores, asleep=False):
        dt = min(0.5, now - self.ultimo) if self.ultimo is not None else 0.0
        self.ultimo = now
        self.estado = state
        solto = self.segurado and not body.held
        self.segurado = body.held
        if not self.ativo:
            return
        self._checar_fuga(now, body)
        if solto:
            self.entrada_pendente = now + ESPERA_POUSO
        if body.held:
            self.entrada_pendente = None
        no_canto = self._no_canto(body, bounds) and body.grounded
        if not self.dentro:
            if self.entrada_pendente is not None and body.grounded:
                if no_canto and now <= self.entrada_pendente:
                    self._entrar(now, state)
                self.entrada_pendente = None
            elif self.entrada_pendente is not None and now > self.entrada_pendente:
                self.entrada_pendente = None
            return
        if not no_canto or body.held:
            self._soltar(state)
            return
        state.castigo = True
        perto = math.hypot(cursor[0] - body.x, cursor[1] - body.y) < RAIO_VISITA
        self.visita += ((1.0 if perto else 0.0) - self.visita) * min(1.0, dt / TAU_VISITA)
        if now - self.ultimo_topo >= INTERVALO_TOPO:
            self.app.pet.raise_()
            self.ultimo_topo = now
        self._posicionar_cartaz(body)
        if not asleep:
            self._decidir(now, dt, body, bounds, motores)
        if self.dentro:
            self._aplicar(body, cursor, state, bounds, motores)

    def _entrar(self, now, state):
        self.estado = state
        self.dentro = True
        self.vontade_fuga = 0.0
        self.entrou = now
        self.visita = 0.0
        state.castigo = True
        self.punicao_ate = now + DURACAO_PUNICAO
        if self.fuga is not None:
            self._cancelar_fuga()
            self.receio = min(1.0, self.receio + RECEIO_POR_FALHA)
        if self.ultima_fuga_em is not None and now - self.ultima_fuga_em < JANELA_RECAPTURA:
            self.vitorias["fugir"] = max(0.0, self.vitorias["fugir"] - 1.0)
            self.receio = min(1.0, self.receio + RECEIO_POR_FALHA)
            self.ultima_fuga_em = None
            self.salvar()
            if self.debug():
                log(f"[castigo] fuga desfeita: receio {self.receio:.2f}")
        memoria = getattr(self.app, "memory", None)
        if memoria is not None:
            memoria.punir(now, JANELA_CASTIGO_ENSINA)
        condicionamento = getattr(self.app, "conditioning", None)
        if condicionamento is not None:
            condicionamento.outcome(now, cues=("PLACA",))
        if self.debug():
            log("[castigo] entrou no canto")

    def _decidir(self, now, dt, body, bounds, motores):
        if motores.get("ACEITAR", 0.0) >= LIMIAR_PERDAO_HZ:
            self.rancor *= 0.5
            self._soltar(self.estado)
            if self.debug():
                log(f"[castigo] aceitou e saiu (ACEITAR {motores['ACEITAR']:.1f} Hz)")
            return
        cartaz_novo = self.cartaz is None or now - self.cartaz_desde >= CARTAZ_MIN_S
        if cartaz_novo and random.random() < motores.get("CARTAZ", 0.0) * GANHO_CARTAZ * dt:
            self._soltar_cartaz()
            bravo = motores.get("ANGRY", 0.0) >= COSTAS_HZ
            textos = self.xingamentos if bravo and random.random() < 0.7 else self.cartazes + self.xingamentos[:2]
            self.cartaz = SignThing(random.choice(textos), "castigo")
            self._posicionar_cartaz(body)
            self.cartaz_desde = now
            self.cartaz.show()
            if self.debug():
                log("[castigo] colou um cartaz")
        fugir = motores.get("FUGIR", 0.0)
        self.vontade_fuga = max(0.0, self.vontade_fuga + dt * (fugir - LIMIAR_FUGA_HZ) / CARGA_FUGA_HZ_S)
        if self.vontade_fuga >= 1.0:
            if self.debug():
                log(f"[castigo] tentou fugir (FUGIR {fugir:.1f} Hz, vontade cheia)")
            self._iniciar_fuga(now, bounds)

    def _iniciar_fuga(self, now, bounds):
        x0, x1, _y0, _y1 = self._zona(bounds)
        left, _top, right, _bottom = bounds
        para_direita = (x0 + x1) / 2 < (left + right) / 2
        destino = max(left + 60, min(right - 60, x1 + 300 if para_direita else x0 - 300))
        self.fuga = now
        self.fuga_para_direita = para_direita
        self._soltar(self.estado)
        self.behavior.fuga_alvo = destino
        self.behavior.walk_to(destino, 160.0)

    def _cancelar_fuga(self):
        self.fuga = None
        self.behavior.fuga_alvo = None

    def _checar_fuga(self, now, body):
        if self.fuga is None:
            return
        if now - self.fuga > TEMPO_FUGA or body.held:
            self._cancelar_fuga()
            return
        if self.zona_fuga is None:
            self._cancelar_fuga()
            return
        x0, x1 = self.zona_fuga
        saiu = body.x > x1 + MARGEM_FUGA if self.fuga_para_direita else body.x < x0 - MARGEM_FUGA
        if saiu:
            self.vitorias["fugir"] += 1.0
            self.ultima_fuga_em = now
            self._cancelar_fuga()
            self.salvar()
            if self.debug():
                log(f"[castigo] fugiu! vitórias de fuga: {self.vitorias['fugir']:.0f}")

    def recarregar(self):
        self.path = self.app.pet_paths.castigo
        data = read_json(self.path, default={})
        vitorias = data.get("vitorias", {}) if isinstance(data, dict) else {}
        try:
            fugas = valor_real(vitorias.get("fugir", 0.0), 0.0, 1e9)
        except (TypeError, ValueError, AttributeError):
            fugas = 0.0
        self.vitorias = {"fugir": fugas}
        self.rancor = self._fracao(data, "rancor")
        self.receio = self._fracao(data, "receio")

    def salvar(self):
        try:
            write_json(self.path, {"vitorias": self.vitorias, "rancor": self.rancor, "receio": self.receio})
        except OSError as error:
            log(f"[castigo] não gravou as vitórias: {error}")

    def _aplicar(self, body, cursor, state, bounds, motores):
        if motores.get("ANGRY", 0.0) >= COSTAS_HZ:
            left, _top, right, _bottom = bounds
            state.gaze = (-1.0 if body.x - left < right - body.x else 1.0, 0.0)
        elif motores.get("WATCH", 0.0) >= OLHAR_HZ:
            dx, dy = cursor[0] - body.x, cursor[1] - body.y
            dist = math.hypot(dx, dy) or 1.0
            state.gaze = (dx / dist, dy / dist)
        else:
            state.gaze = (0.0, 0.9)

    @property
    def cartazes(self):
        return tuple(load_signs(self.app.conteudo.signs)["castigo"])

    @property
    def xingamentos(self):
        return tuple(load_signs(self.app.conteudo.signs)["xingamento"])

    def _posicionar_cartaz(self, body):
        if self.cartaz is None:
            return
        _ex, ey = body.extents()
        self.cartaz.place(body.x, body.y - ey - self.cartaz.height() / 2 + 8)
        self.cartaz.update()

    def _soltar_cartaz(self):
        if self.cartaz is not None:
            self.cartaz.close()
            self.cartaz.deleteLater()
            self.cartaz = None

    def _soltar(self, state=None):
        self.dentro = False
        self.vontade_fuga = 0.0
        self.entrada_pendente = None
        self.punicao_ate = 0.0
        if state is not None:
            state.castigo = False
        self._soltar_cartaz()
