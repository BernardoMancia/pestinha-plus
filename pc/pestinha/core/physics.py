import math
from ..ajustes import (
    GRAVIDADE as GRAVITY,
    QUICA as RESTITUTION,
    ATRITO_CHAO as GROUND_FRICTION,
    ARRASTO_AR as AIR_DRAG,
    ARRASTO_GIRO_AR as ANGULAR_DRAG,
    MOLA_ENDIREITAR as RIGHTING_K,
    AMORTECIMENTO_ENDIREITAR as RIGHTING_DAMP,
    GIRO_MAXIMO as MAX_SPIN,
    BOTOES_JANELA as CLOSE_BUTTONS,
)


def wrap_angle(deg):
    return (deg + 180.0) % 360.0 - 180.0


class Body:
    def __init__(self, x, y, half_w, half_h):
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.angle = 0.0
        self.omega = 0.0
        self.half_w, self.half_h = half_w, half_h
        self.grounded = False
        self.platform = None
        self.surface = 0.0
        self.impacts = []
        self.held = False

    def pop_impacts(self):
        out, self.impacts = self.impacts, []
        return out

    def extents(self):
        a = math.radians(self.angle)
        c, s = abs(math.cos(a)), abs(math.sin(a))
        return self.half_w * c + self.half_h * s, self.half_w * s + self.half_h * c

    def resting_angle(self):
        return round(self.angle / 90.0) * 90.0

    def upright(self):
        return abs(wrap_angle(self.angle)) < 30.0

    def step(self, dt, bounds, platforms):
        if self.held:
            return
        left, top, right, bottom = bounds

        if not self.grounded:
            self.vy += GRAVITY * dt
            self.vx -= self.vx * AIR_DRAG * dt
            self.omega -= self.omega * ANGULAR_DRAG * dt
        else:
            self.vx -= self.vx * GROUND_FRICTION * dt
            target = self.resting_angle()
            self.omega += ((target - self.angle) * RIGHTING_K - self.omega * RIGHTING_DAMP) * dt

        self.omega = max(-MAX_SPIN, min(MAX_SPIN, self.omega))
        self.angle += self.omega * dt
        if abs(self.angle) > 3600:
            self.angle = wrap_angle(self.angle)

        ex, ey = self.extents()
        prev_bottom = self.y + ey
        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.x - ex < left:
            self.x = left + ex
            self.impacts.append(abs(self.vx))
            self.vx = abs(self.vx) * RESTITUTION
            self.omega += self.vy * 0.15
        elif self.x + ex > right:
            self.x = right - ex
            self.impacts.append(abs(self.vx))
            self.vx = -abs(self.vx) * RESTITUTION
            self.omega -= self.vy * 0.15
        if self.y - ey < top:
            self.y = top + ey
            self.impacts.append(abs(self.vy))
            self.vy = abs(self.vy) * RESTITUTION

        if self.grounded:
            surface = bottom
            if self.platform is not None:
                plat = next((p for p in platforms if p[0] == self.platform), None)
                if plat is None or not (plat[1] <= self.x <= plat[2] - CLOSE_BUTTONS) or abs(plat[3] - self.surface) > 4:
                    self.grounded = False
                    self.platform = None
                else:
                    surface = plat[3]
            if self.grounded:
                self.surface = surface
                self.y = surface - ey
                self.vy = 0.0
                return

        new_bottom = self.y + ey
        if self.vy > 0:
            cruzadas = [(p_top, hwnd) for hwnd, p_left, p_right, p_top in platforms
                        if p_left <= self.x <= p_right - CLOSE_BUTTONS and prev_bottom <= p_top + 2 <= new_bottom + 2
                        and new_bottom >= p_top]
            if cruzadas:
                p_top, hwnd = min(cruzadas)
                self._land(p_top, ey, hwnd)
                return

        if self.y + ey >= bottom:
            self._land(bottom, ey, None)

    def _land(self, surface, ey, platform):
        self.y = surface - ey
        self.surface = surface
        self.impacts.append(abs(self.vy))
        if self.vy > 260:
            self.vy = -self.vy * RESTITUTION
            self.omega += self.vx * 0.4
            return
        self.vy = 0.0
        self.grounded = True
        self.platform = platform

    def jump(self, vx, vy, spin=0.0):
        self.grounded = False
        self.platform = None
        self.vx, self.vy = vx, vy
        self.omega += spin
