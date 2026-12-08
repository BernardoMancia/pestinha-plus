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
from .screens import (
    SEAM_GAP,
    STEP_JUMP_MAX,
    STEP_SMOOTH_MAX,
    clamp_point_to_screen,
    find_neighbor,
    normalize_screens,
    screen_index_for_point,
    step_jump_velocity,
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
        self.drop_through = False
        self.flying = False

    def pop_impacts(self):
        out, self.impacts = self.impacts, []
        return out

    def extents(self):
        a = math.radians(self.angle)
        c, s = abs(math.cos(a)), abs(math.sin(a))
        return self.half_w * c + self.half_h * s, self.half_w * s + self.half_h * c

    def resting_angle(self):
        return round(self.angle / 360.0) * 360.0

    def upright(self):
        return abs(wrap_angle(self.angle)) < 30.0

    def _sanitize_state(self, fallback_x: float, fallback_y: float):
        if not (math.isfinite(self.x) and math.isfinite(self.y)):
            self.x, self.y = fallback_x, fallback_y
            self.vx = self.vy = 0.0
            self.grounded = False
            self.platform = None
        if not math.isfinite(self.vx):
            self.vx = 0.0
        if not math.isfinite(self.vy):
            self.vy = 0.0
        if not math.isfinite(self.angle):
            self.angle = 0.0
        if not math.isfinite(self.omega):
            self.omega = 0.0

    def _integrate(self, dt: float):
        if self.flying:
            self.grounded = False
            self.platform = None
            damp = math.exp(-max(0.0, AIR_DRAG * 0.5) * dt)
            self.vx *= damp
            self.vy *= damp
            self.omega *= math.exp(-max(0.0, ANGULAR_DRAG) * dt)
        elif not self.grounded:
            self.vy += GRAVITY * dt
            self.vx *= math.exp(-max(0.0, AIR_DRAG) * dt)
            self.omega *= math.exp(-max(0.0, ANGULAR_DRAG) * dt)
        else:
            self.vx *= math.exp(-max(0.0, GROUND_FRICTION) * dt)
            target = self.resting_angle()
            err = target - self.angle
            k_mul = 1.6 if abs(self.vx) > 5.0 else 1.25
            self.omega += (err * (RIGHTING_K * k_mul) - self.omega * (RIGHTING_DAMP * 1.15)) * dt
            if not math.isfinite(self.omega):
                self.omega = 0.0

        self.omega = max(-MAX_SPIN, min(MAX_SPIN, self.omega))
        self.angle += self.omega * dt
        if self.grounded:
            target = self.resting_angle()
            if abs(target - self.angle) < 0.8 and abs(self.omega) < 6.0:
                self.angle = wrap_angle(self.angle)
                if abs(self.angle) < 0.8:
                    self.angle = 0.0
                    self.omega = 0.0
        if abs(self.angle) > 3600:
            self.angle = wrap_angle(self.angle)

    def _try_land_platform(self, platforms, prev_bottom: float, new_bottom: float, ey: float) -> bool:
        if self.vy <= 0.0:
            return False
        cruzadas = [
            (p_top, hwnd)
            for hwnd, p_left, p_right, p_top in platforms
            if p_left <= self.x <= p_right - CLOSE_BUTTONS
            and prev_bottom <= p_top + 2 <= new_bottom + 2
            and new_bottom >= p_top
        ]
        if not cruzadas:
            return False
        p_top, hwnd = min(cruzadas)
        self._land(p_top, ey, hwnd)
        return True

    def step(self, dt, bounds, platforms, screens=None, allow_step_jump=False):
        if self.held:
            return
        if not math.isfinite(dt) or dt <= 0.0:
            return
        total_dt = min(0.25, float(dt))
        steps = max(1, int(math.ceil(total_dt / 0.02)))
        sub_dt = total_dt / steps
        screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else []
        for _ in range(steps):
            if len(screen_list) > 1:
                self._step_multi(sub_dt, screen_list, platforms, allow_step_jump=allow_step_jump)
            else:
                self._step_single(sub_dt, screen_list[0] if screen_list else bounds, platforms)

    def _step_single(self, dt, bounds, platforms):
        left, top, right, bottom = bounds
        self._sanitize_state((left + right) * 0.5, (top + bottom) * 0.5)
        self._integrate(dt)

        ex, ey = self.extents()
        prev_bottom = self.y + ey
        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.x - ex < left:
            self.x = left + ex
            self.impacts.append(abs(self.vx))
            self.vx = abs(self.vx) * RESTITUTION
            self.omega += max(-90.0, min(90.0, self.vy * 0.06))
        elif self.x + ex > right:
            self.x = right - ex
            self.impacts.append(abs(self.vx))
            self.vx = -abs(self.vx) * RESTITUTION
            self.omega -= max(-90.0, min(90.0, self.vy * 0.06))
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

        if self.flying:
            if self.y + ey > bottom:
                self.y = bottom - ey
                if self.vy > 0.0:
                    self.vy = 0.0
            return

        new_bottom = self.y + ey
        if self._try_land_platform(platforms, prev_bottom, new_bottom, ey):
            return

        if self.y + ey >= bottom and self.vy >= 0.0:
            self._land(bottom, ey, None)

    def _step_multi(self, dt, screens, platforms, allow_step_jump=False):
        s0 = screens[0]
        self._sanitize_state((s0[0] + s0[2]) * 0.5, (s0[1] + s0[3]) * 0.5)
        ex, ey = self.extents()
        cur_idx = screen_index_for_point(self.x, self.y, screens)
        cur = screens[cur_idx]

        cx_clamped = min(cur[2], max(cur[0], self.x))
        cy_clamped = min(cur[3], max(cur[1], self.y))
        if math.hypot(self.x - cx_clamped, self.y - cy_clamped) > SEAM_GAP + max(ex, ey):
            self.x, self.y = clamp_point_to_screen(self.x, self.y, ex, ey, cur)
            self.vx = self.vy = 0.0
            self.grounded = False
            self.platform = None

        if allow_step_jump and self.grounded and self.platform is None:
            if self.vx < -15.0 and self.x - ex <= cur[0] + 90.0:
                nb_idx = find_neighbor(cur_idx, "left", self.y, screens, include_step_up=True)
                if nb_idx is not None:
                    diff = cur[3] - screens[nb_idx][3]
                    if STEP_SMOOTH_MAX < diff <= STEP_JUMP_MAX:
                        self.jump(min(self.vx, -280.0), step_jump_velocity(diff, GRAVITY, 85.0))
            elif self.vx > 15.0 and self.x + ex >= cur[2] - 90.0:
                nb_idx = find_neighbor(cur_idx, "right", self.y, screens, include_step_up=True)
                if nb_idx is not None:
                    diff = cur[3] - screens[nb_idx][3]
                    if STEP_SMOOTH_MAX < diff <= STEP_JUMP_MAX:
                        self.jump(max(self.vx, 280.0), step_jump_velocity(diff, GRAVITY, 85.0))

        self._integrate(dt)

        ex, ey = self.extents()
        prev_bottom = self.y + ey
        self.x += self.vx * dt
        self.y += self.vy * dt

        left, top, right, bottom = cur

        if self.x - ex < left:
            nb_idx = find_neighbor(cur_idx, "left", self.y, screens, include_step_up=True)
            can_pass = False
            rising_step = False
            if nb_idx is not None:
                nb = screens[nb_idx]
                if self.flying:
                    can_pass = True
                    if self.y + ey > nb[3]:
                        self.y = nb[3] - ey - 4.0
                    elif self.y - ey < nb[1]:
                        self.y = nb[1] + ey + 4.0
                elif nb[1] - 12.0 <= self.y <= nb[3] + 12.0 and (self.y + ey) <= nb[3] + STEP_SMOOTH_MAX:
                    can_pass = True
                elif (not self.grounded and self.vy < 0.0 and 0.0 < (self.y + ey) - nb[3] <= STEP_JUMP_MAX):
                    rising_step = True
            if rising_step:
                self.x = left + ex
                self.vx = min(self.vx, -200.0)
            elif not can_pass:
                self.x = left + ex
                if self.vx < 0.0:
                    self.impacts.append(abs(self.vx))
                    self.vx = abs(self.vx) * RESTITUTION
                    self.omega += max(-90.0, min(90.0, self.vy * 0.06))
        elif self.x + ex > right:
            nb_idx = find_neighbor(cur_idx, "right", self.y, screens, include_step_up=True)
            can_pass = False
            rising_step = False
            if nb_idx is not None:
                nb = screens[nb_idx]
                if self.flying:
                    can_pass = True
                    if self.y + ey > nb[3]:
                        self.y = nb[3] - ey - 4.0
                    elif self.y - ey < nb[1]:
                        self.y = nb[1] + ey + 4.0
                elif nb[1] - 12.0 <= self.y <= nb[3] + 12.0 and (self.y + ey) <= nb[3] + STEP_SMOOTH_MAX:
                    can_pass = True
                elif (not self.grounded and self.vy < 0.0 and 0.0 < (self.y + ey) - nb[3] <= STEP_JUMP_MAX):
                    rising_step = True
            if rising_step:
                self.x = right - ex
                self.vx = max(self.vx, 200.0)
            elif not can_pass:
                self.x = right - ex
                if self.vx > 0.0:
                    self.impacts.append(abs(self.vx))
                    self.vx = -abs(self.vx) * RESTITUTION
                    self.omega -= max(-90.0, min(90.0, self.vy * 0.06))

        if self.y - ey < top:
            nb_up = find_neighbor(cur_idx, "up", self.x, screens)
            if nb_up is not None and self.vy < 0.0:
                if self.y < top and screens[nb_up][3] < top:
                    self.y = min(self.y, screens[nb_up][3] - ey - 2.0)
            else:
                self.y = top + ey
                if self.vy < 0.0:
                    self.impacts.append(abs(self.vy))
                    self.vy = abs(self.vy) * RESTITUTION

        new_idx = screen_index_for_point(self.x, self.y, screens)
        new_cur = screens[new_idx]
        new_top, new_bottom = new_cur[1], new_cur[3]

        if self.y - ey < new_top and find_neighbor(new_idx, "up", self.x, screens) is None:
            self.y = new_top + ey
            if self.vy < 0.0:
                self.vy = abs(self.vy) * RESTITUTION

        if self.grounded:
            surface = new_bottom
            if self.platform is not None:
                plat = next((p for p in platforms if p[0] == self.platform), None)
                if plat is None or not (plat[1] <= self.x <= plat[2] - CLOSE_BUTTONS) or abs(plat[3] - self.surface) > 4:
                    self.grounded = False
                    self.platform = None
                else:
                    surface = plat[3]
            elif new_bottom > self.surface + 4.0:
                self.grounded = False
            if self.grounded:
                self.surface = surface
                self.y = surface - ey
                self.vy = 0.0
                return

        if self.flying:
            if self.y + ey > new_bottom:
                nb_down = find_neighbor(new_idx, "down", self.x, screens)
                if nb_down is not None and self.vy > 0.0:
                    self.y = max(self.y, screens[nb_down][1] + ey + 2.0)
                else:
                    self.y = new_bottom - ey
                    if self.vy > 0.0:
                        self.vy = 0.0
            return

        new_bottom_body = self.y + ey
        if self._try_land_platform(platforms, prev_bottom, new_bottom_body, ey):
            return

        if self.y + ey >= new_bottom and self.vy >= 0.0:
            nb_down = find_neighbor(new_idx, "down", self.x, screens)
            if nb_down is not None and (self.drop_through or self.vy > 1900.0):
                self.drop_through = False
                self.y = max(self.y, screens[nb_down][1] + ey + 2.0)
                return
            self.drop_through = False
            self._land(new_bottom, ey, None)

    def _land(self, surface, ey, platform):
        self.y = surface - ey
        self.surface = surface
        self.impacts.append(abs(self.vy))
        if self.vy > 260:
            self.vy = -self.vy * RESTITUTION
            self.omega += max(-120.0, min(120.0, self.vx * 0.12))
            return
        self.vy = 0.0
        self.grounded = True
        self.platform = platform

    def jump(self, vx, vy, spin=0.0):
        self.grounded = False
        self.platform = None
        self.vx, self.vy = vx, vy
        self.omega += spin
