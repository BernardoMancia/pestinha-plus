from __future__ import annotations

import math
import random

from .physics import CLOSE_BUTTONS, wrap_angle
from .screens import (
    normalize_screens,
    pick_other_screen_target,
    screen_index_for_point,
    union_bounds,
)

MOBILITY_MODES = ("calmo", "ativo", "hiperativo")
DEFAULT_MOBILITY_MODE = "ativo"

MOBILITY_LABELS = {
    "calmo": "Calmo",
    "ativo": "Ativo (Recomendado)",
    "hiperativo": "Hiperativo",
}

MOBILITY_PRESETS = {
    "calmo": {
        "speed_mult": 0.92,
        "min_speed": 48.0,
        "roam_interval": (2.6, 5.8),
        "cancel_observe": 0.35,
        "reach_mult": 1.0,
        "hop_mult": 0.65,
        "climb_mult": 0.70,
        "max_hop": 0.14,
        "max_climb": 0.18,
        "hesitation_mult": 0.50,
        "cross_screen_prob": 0.16,
        "screen_stay": (28.0, 46.0),
        "jetpack_rate": 0.028,
        "flight_dur": (3.0, 5.5),
        "flight_speed": 310.0,
    },
    "ativo": {
        "speed_mult": 1.38,
        "min_speed": 115.0,
        "roam_interval": (0.8, 2.2),
        "cancel_observe": 0.08,
        "reach_mult": 1.65,
        "hop_mult": 0.90,
        "climb_mult": 1.05,
        "max_hop": 0.20,
        "max_climb": 0.26,
        "hesitation_mult": 0.12,
        "cross_screen_prob": 0.22,
        "screen_stay": (20.0, 36.0),
        "jetpack_rate": 0.085,
        "flight_dur": (4.0, 7.5),
        "flight_speed": 380.0,
    },
    "hiperativo": {
        "speed_mult": 1.78,
        "min_speed": 165.0,
        "roam_interval": (0.3, 1.0),
        "cancel_observe": 0.02,
        "reach_mult": 2.15,
        "hop_mult": 1.15,
        "climb_mult": 1.25,
        "max_hop": 0.26,
        "max_climb": 0.34,
        "hesitation_mult": 0.0,
        "cross_screen_prob": 0.28,
        "screen_stay": (14.0, 26.0),
        "jetpack_rate": 0.15,
        "flight_dur": (5.0, 9.0),
        "flight_speed": 450.0,
    },
}

JETPACK_LINES = (
    "Decolando com o Jetpack! Segura essa turbina!",
    "Modo avião ativado! Dando uma volta lá no alto!",
    "Vrum! Voando livre pela tela!",
    "Propulsores em 100%! Olha essa vista daqui de cima!",
)

JETPACK_CROSS_LINES = (
    "Cruzando para a outra tela pelo ar!",
    "Voo direto pro monitor vizinho!",
)


def normalize_mobility_mode(mode: str | None) -> str:
    key = str(mode or "").strip().lower()
    return key if key in MOBILITY_PRESETS else DEFAULT_MOBILITY_MODE


class JetpackFlight:
    def __init__(self):
        self.flying = False
        self.landing = False
        self.fuel = 1.0
        self.thrust = 0.0
        self.mode = "cruise"
        self.target: tuple[float, float] | None = None
        self.flight_until = 0.0
        self.cooldown_until = -1e9
        self.flights_completed = 0
        self._phase = 0.0
        self._waypoint_count = 0
        self._manual_flight = False

    def _pick_aerial_target(self, body, bounds, screens, platforms, cursor, mode: str) -> tuple[float, float, str]:
        screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else [bounds]
        multi = len(screen_list) > 1
        cur_idx = screen_index_for_point(body.x, body.y, screen_list) if multi else 0
        sl, st, sr, sb = screen_list[cur_idx]

        if mode == "screen_cross" and multi:
            alt = pick_other_screen_target(cur_idx, screen_list, margin=120.0)
            if alt is not None:
                dl, dt_s, dr, db = screen_list[alt[0]]
                tx = min(dr - 95.0, max(dl + 95.0, alt[1]))
                ty = dt_s + (db - dt_s) * random.uniform(0.22, 0.58)
                return tx, ty, "screen_cross"

        if mode == "window_hop" and platforms:
            cands = []
            for _hwnd, pl, pr, pt in platforms:
                lo = pl + 55.0
                hi = pr - CLOSE_BUTTONS - 55.0
                if hi > lo + 20.0:
                    cands.append((random.uniform(lo, hi), max(st + 75.0, pt - 54.0)))
            if cands:
                tx, ty = random.choice(cands)
                return tx, ty, "window_hop"

        if mode == "cursor_escort" and cursor is not None:
            ul, ut, ur, ub = union_bounds(screen_list) if multi else (sl, st, sr, sb)
            side = -1.0 if cursor[0] > body.x else 1.0
            tx = min(ur - 95.0, max(ul + 95.0, cursor[0] + side * random.uniform(110.0, 190.0)))
            ty = min(ub - 140.0, max(ut + 90.0, cursor[1] - random.uniform(45.0, 115.0)))
            return tx, ty, "cursor_escort"

        tx = sl + (sr - sl) * random.uniform(0.08, 0.92)
        if abs(tx - body.x) < (sr - sl) * 0.28:
            tx = sr - 105.0 if body.x < (sl + sr) * 0.5 else sl + 105.0
        ty = st + (sb - st) * random.uniform(0.16, 0.56)
        return tx, ty, "cruise"

    def trigger_flight(
        self,
        now: float,
        body,
        bounds,
        screens=None,
        platforms=(),
        cursor=None,
        mobility_mode: str = DEFAULT_MOBILITY_MODE,
        manual: bool = False,
        preferred_mode: str | None = None,
    ) -> dict:
        preset = MOBILITY_PRESETS[normalize_mobility_mode(mobility_mode)]
        if manual:
            self.fuel = max(self.fuel, 0.78)
        dur_lo, dur_hi = preset["flight_dur"]
        duration = random.uniform(dur_lo, dur_hi)
        if manual:
            duration = max(duration, 5.0)

        screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else [bounds]
        multi = len(screen_list) > 1
        if preferred_mode:
            chosen = preferred_mode
        else:
            r = random.random()
            if multi and r < 0.24:
                chosen = "screen_cross"
            elif platforms and r < 0.48:
                chosen = "window_hop"
            elif cursor is not None and r < 0.70:
                chosen = "cursor_escort"
            else:
                chosen = "cruise"

        tx, ty, final_mode = self._pick_aerial_target(body, bounds, screen_list, platforms, cursor, chosen)
        self.flying = True
        self.landing = False
        self.mode = final_mode
        self.target = (tx, ty)
        self.flight_until = now + duration
        self.thrust = 1.0
        self._waypoint_count = 0
        self._manual_flight = bool(manual)

        body.grounded = False
        body.platform = None
        body.flying = True
        body.vy = min(body.vy, -240.0)
        dx = tx - body.x
        body.vx = max(-220.0, min(220.0, dx * 0.6))

        comment = random.choice(JETPACK_CROSS_LINES if final_mode == "screen_cross" else JETPACK_LINES)
        return {"action": "takeoff", "mode": final_mode, "comment": comment, "duration": round(duration, 1)}

    def stop(self, now: float, body, cooldown: float = 4.0):
        was_flying = self.flying or self.landing
        self.flying = False
        self.landing = False
        self.thrust = 0.0
        self.target = None
        self._manual_flight = False
        body.flying = False
        if was_flying:
            self.flights_completed += 1
            self.cooldown_until = max(self.cooldown_until, now + max(1.5, float(cooldown)))

    def tick(
        self,
        dt: float,
        now: float,
        body,
        bounds,
        screens=None,
        platforms=(),
        cursor=None,
        *,
        equipped: bool,
        mobility_mode: str = DEFAULT_MOBILITY_MODE,
        emotion: str = "observando",
        drive: float = 0.4,
        wander_hz: float = 2.0,
        cheer_hz: float = 2.0,
        asleep: bool = False,
        blocked: bool = False,
    ) -> dict | None:
        step_dt = max(0.001, min(0.1, float(dt)))
        self._phase += step_dt * 14.0
        preset = MOBILITY_PRESETS[normalize_mobility_mode(mobility_mode)]

        if not equipped or asleep or (blocked and not self._manual_flight) or body.held:
            if self.flying or self.landing or body.flying:
                self.stop(now, body, cooldown=3.0)
            if equipped and not asleep:
                self.fuel = min(1.0, self.fuel + step_dt * 0.30)
            return None

        if self.flying:
            burn = 0.13 if mobility_mode != "hiperativo" else 0.105
            self.fuel = max(0.0, self.fuel - burn * step_dt)

            if self.fuel <= 0.08 or now >= self.flight_until:
                self.flying = False
                self.landing = True
                self.thrust = 0.45
            else:
                if self.target is None:
                    tx, ty, m = self._pick_aerial_target(body, bounds, screens, platforms, cursor, "cruise")
                    self.target = (tx, ty)
                    self.mode = m
                tx, ty = self.target
                dx = tx - body.x
                dy = (ty + math.sin(self._phase * 0.45) * 18.0) - body.y
                dist = math.hypot(dx, dy)
                if dist < 56.0:
                    if self.mode == "window_hop" and self._waypoint_count >= 1:
                        self.flying = False
                        self.landing = True
                    else:
                        self._waypoint_count += 1
                        nxt_mode = "cursor_escort" if (cursor is not None and random.random() < 0.35) else "cruise"
                        ntx, nty, nm = self._pick_aerial_target(body, bounds, screens, platforms, cursor, nxt_mode)
                        self.target = (ntx, nty)
                        self.mode = nm
                        dx = ntx - body.x
                        dy = nty - body.y
                        dist = max(1.0, math.hypot(dx, dy))

                max_spd = preset["flight_speed"]
                des_vx = max(-max_spd, min(max_spd, dx * 2.1))
                des_vy = max(-max_spd * 0.85, min(max_spd * 0.85, dy * 2.4))
                steer = min(1.0, step_dt * 4.5)
                body.vx += (des_vx - body.vx) * steer
                body.vy += (des_vy - body.vy) * steer
                body.grounded = False
                body.platform = None
                body.flying = True

                bank_target = max(-16.0, min(16.0, body.vx * 0.04))
                body.angle = wrap_angle(body.angle + wrap_angle(bank_target - body.angle) * min(1.0, step_dt * 7.0))
                body.omega *= max(0.0, 1.0 - step_dt * 6.0)
                self.thrust = min(1.0, 0.55 + min(0.45, math.hypot(body.vx, body.vy) / max(1.0, max_spd) * 0.45))
                return {"action": "flying", "thrust": self.thrust, "fuel": self.fuel}

        if self.landing:
            body.flying = True
            body.vx *= max(0.0, 1.0 - step_dt * 2.6)
            body.vy = min(210.0, body.vy + 420.0 * step_dt)
            body.angle = wrap_angle(body.angle + wrap_angle(0.0 - body.angle) * min(1.0, step_dt * 8.0))
            body.omega *= max(0.0, 1.0 - step_dt * 8.0)
            self.thrust = max(0.2, 0.48 - max(0.0, body.vy) / 600.0)

            screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else [bounds]
            cur_idx = screen_index_for_point(body.x, body.y, screen_list)
            cur = screen_list[cur_idx]
            _ex, ey = body.extents()
            near_floor = (body.y + ey) >= (cur[3] - 18.0)
            near_plat = any(
                pl <= body.x <= pr - CLOSE_BUTTONS and 0.0 <= (pt - (body.y + ey)) <= 16.0
                for _h, pl, pr, pt in (platforms or ())
            )
            if body.grounded or near_floor or near_plat:
                self.stop(now, body, cooldown=random.uniform(4.0, 7.5))
                return {"action": "landed", "fuel": self.fuel}
            return {"action": "landing", "thrust": self.thrust, "fuel": self.fuel}

        body.flying = False
        self.thrust = max(0.0, self.thrust - step_dt * 4.0)
        self.fuel = min(1.0, self.fuel + step_dt * 0.30)

        if (
            body.grounded
            and self.fuel >= 0.40
            and now >= self.cooldown_until
            and emotion not in ("dormindo", "triste", "assustado", "dramatico")
        ):
            playful_jp = (
                "feliz", "curioso", "contente", "empolgado",
                "inspirado", "travesso", "orgulhoso", "apaixonado",
            )
            mood_boost = 1.45 if emotion in playful_jp else 0.95
            neural_boost = 1.0 + min(0.8, (max(0.0, wander_hz) + max(0.0, cheer_hz)) / 12.0) + max(0.0, drive) * 0.4
            prob = preset["jetpack_rate"] * mood_boost * neural_boost * step_dt
            if random.random() < min(0.35, prob):
                return self.trigger_flight(
                    now,
                    body,
                    bounds,
                    screens=screens,
                    platforms=platforms,
                    cursor=cursor,
                    mobility_mode=mobility_mode,
                    manual=False,
                )
        return None
