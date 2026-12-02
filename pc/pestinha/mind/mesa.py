from ..ajustes import (
    ALCANCE_NOTEBOOK,
    FOCO_MAXIMO_HZ,
    LIMIAR_LEVANTAR_HZ,
    JANELA_PEDIDOS_S,
    LIMIAR_SENTAR_HZ,
    PEDIDO_VALIDADE_S,
    FRACAO_ESCONDIDA_NOTEBOOK,
)
from ..log import log
from ..mathutil import clamp
from ..world.notebook import Notebook

INTERVALO_TOPO = 0.25


def focus_level(pool_rates):
    return clamp(pool_rates.get("FOCUS", 0.0) / FOCO_MAXIMO_HZ)


def distraction_level(pool_rates):
    return clamp(max(pool_rates.get("PLAYFUL", 0.0), pool_rates.get("CURIOUS", 0.0)) / FOCO_MAXIMO_HZ)


def pull(pool_rates):
    return clamp(distraction_level(pool_rates) - focus_level(pool_rates))


class DeskController:

    def __init__(self):
        self.at_desk = False
        self.left_at = 0.0

    def tick(self, now, sentar_hz, pode):
        before = self.at_desk
        if self.at_desk:
            if not pode or sentar_hz < LIMIAR_LEVANTAR_HZ:
                self.at_desk = False
                self.left_at = now
        elif pode and sentar_hz >= LIMIAR_SENTAR_HZ:
            self.at_desk = True
        return (before, self.at_desk) if before != self.at_desk else None


class MesaController:

    def __init__(self, debug, app):
        self.decisao = DeskController()
        self.caderno = Notebook(app)
        self.debug = debug
        self.ancora = None
        self.ultimo_topo = -1e9
        self.pedido_ate = 0.0
        self.em_pedido = False
        self.pode_no_pedido = False
        self.pedidos = []
        self.recusou = False
        self.visivel = False
        self.escondido = False

    @property
    def sentado(self):
        return self.decisao.at_desk


    def pedir(self, now):
        self.pedido_ate = now + PEDIDO_VALIDADE_S
        self.em_pedido = True
        self.pode_no_pedido = False
        self.pedidos = [t for t in self.pedidos if now - t < JANELA_PEDIDOS_S] + [now]

    def deslocar(self, segundos):
        if self.em_pedido:
            self.pedido_ate += segundos

    def pedidos_recentes(self):
        return len(self.pedidos)

    def intensidade_pedido(self, now):
        restante = self.pedido_ate - now
        return clamp(restante / PEDIDO_VALIDADE_S) if restante > 0 else 0.0

    def pop_recusa(self):
        recusou, self.recusou = self.recusou, False
        return recusou


    def tick(self, now, rates, sentar_hz, pode_sentar, brincadeira):
        pode = pode_sentar and not self.escondido
        mudanca = self.decisao.tick(now, sentar_hz, pode)
        if self.em_pedido:
            self.pode_no_pedido = self.pode_no_pedido or pode
            if self.sentado:
                self.em_pedido = False
            elif now >= self.pedido_ate:
                self.em_pedido = False
                self.recusou = self.pode_no_pedido
        self.caderno.set_working(self.sentado)
        if mudanca and mudanca[1]:
            self.ancora = (self.caderno.x(), self.caderno.y())
            self.caderno.raise_()
        if mudanca and mudanca[1] is False:
            self.ancora = None
            brincadeira.next_at = 0.0
        if mudanca and self.debug():
            log(f"[notebook] {'sentou' if mudanca[1] else 'levantou'} "
                f"(SENTAR {sentar_hz:.1f} Hz, foco {focus_level(rates):.2f}, "
                f"distração {distraction_level(rates):.2f})")
        return mudanca

    def pin(self, body, now):
        if not self.sentado or self.ancora is None:
            return None
        dx = self.caderno.x() - self.ancora[0]
        dy = self.caderno.y() - self.ancora[1]
        if (dx * dx + dy * dy) ** 0.5 > ALCANCE_NOTEBOOK:
            return "arrancado"
        _ex, ey = body.extents()
        body.x = self.caderno.x() + self.caderno.width() / 2
        body.y = self.caderno.y() + (2 * FRACAO_ESCONDIDA_NOTEBOOK - 1) * ey
        body.vx = body.vy = 0.0
        body.grounded = True
        if now - self.ultimo_topo >= INTERVALO_TOPO:
            self.caderno.raise_()
            self.ultimo_topo = now
        return None

    def levantar_arrancado(self, now):
        self.decisao.at_desk = False
        self.decisao.left_at = now
        self.ancora = None


    def set_visible(self, visivel):
        self.visivel = visivel
        self._aplicar_visibilidade()

    def alternar_notebook(self):
        self.escondido = not self.escondido
        if self.escondido and self.sentado:
            self.decisao.at_desk = False
            self.ancora = None
            self.caderno.set_working(False)
        self._aplicar_visibilidade()

    def _aplicar_visibilidade(self):
        self.caderno.setVisible(self.visivel and not self.escondido)

    def fechar(self):
        self.caderno.close()
