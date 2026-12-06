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
from ..plataforma.zorder import ensure_always_on_top
from ..world.notebook import Notebook

INTERVALO_TOPO = 0.25
DESK_MAX_SIT_S = 35.0
DESK_BREAK_COOLDOWN_S = 50.0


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
        self._app = app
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
        self.sentado_desde = 0.0
        self.pausa_ate = 0.0
        self.max_sit_s = DESK_MAX_SIT_S
        self.break_cooldown_s = DESK_BREAK_COOLDOWN_S

    @property
    def sentado(self):
        return self.decisao.at_desk

    def pedir(self, now, duracao=None, max_sit_s=None):
        val = PEDIDO_VALIDADE_S if duracao is None else max(3.0, float(duracao))
        self.pausa_ate = 0.0
        self.max_sit_s = DESK_MAX_SIT_S if max_sit_s is None else max(8.0, float(max_sit_s))
        self.pedido_ate = now + val
        self.em_pedido = True
        self.pode_no_pedido = False
        self.pedidos = [t for t in self.pedidos if now - t < JANELA_PEDIDOS_S] + [now]

    def levantar(self, now, cooldown_s=None):
        cd = self.break_cooldown_s if cooldown_s is None else max(0.0, float(cooldown_s))
        estava = self.decisao.at_desk
        self.decisao.at_desk = False
        self.decisao.left_at = now
        self.ancora = None
        self.em_pedido = False
        self.pedido_ate = 0.0
        self.sentado_desde = 0.0
        self.pausa_ate = now + cd
        self.max_sit_s = DESK_MAX_SIT_S
        self.caderno.set_working(False)
        self.caderno.set_active_app("")
        return estava

    def deslocar(self, segundos):
        if self.em_pedido:
            self.pedido_ate += segundos
        if self.sentado_desde > 0.0:
            self.sentado_desde += segundos
        if self.pausa_ate > 0.0:
            self.pausa_ate += segundos

    def pedidos_recentes(self):
        return len(self.pedidos)

    def intensidade_pedido(self, now):
        restante = self.pedido_ate - now
        return clamp(restante / PEDIDO_VALIDADE_S) if restante > 0 else 0.0

    def pop_recusa(self):
        recusou, self.recusou = self.recusou, False
        return recusou


    def tick(self, now, rates, sentar_hz, pode_sentar, brincadeira, focus_active=False):
        em_pausa = (not self.sentado) and (not self.em_pedido) and (not focus_active) and (now < self.pausa_ate)
        expirou_sessao = (
            self.sentado
            and (not focus_active)
            and self.sentado_desde > 0.0
            and (now - self.sentado_desde) >= self.max_sit_s
        )
        pode = pode_sentar and (not self.escondido) and (not em_pausa) and (not expirou_sessao)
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
            self.sentado_desde = now
            self.ancora = (self.caderno.x(), self.caderno.y())
            self.caderno.raise_()
            excl = self._app.window_reg.exclude_hwnds() if hasattr(self._app, "window_reg") else None
            ensure_always_on_top(int(self.caderno.winId()), force=True, exclude_hwnds=excl)
        if mudanca and mudanca[1] is False:
            self.ancora = None
            self.sentado_desde = 0.0
            if expirou_sessao:
                self.pausa_ate = now + self.break_cooldown_s
                self.max_sit_s = DESK_MAX_SIT_S
                self.caderno.set_active_app("")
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
            excl = self._app.window_reg.exclude_hwnds() if hasattr(self._app, "window_reg") else None
            ensure_always_on_top(int(self.caderno.winId()), force=False, exclude_hwnds=excl)
            self.ultimo_topo = now
        return None

    def levantar_arrancado(self, now):
        self.levantar(now, cooldown_s=self.break_cooldown_s)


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
