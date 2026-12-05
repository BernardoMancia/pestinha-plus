from __future__ import annotations

import math
import random

from ..plataforma.zorder import (
    ensure_always_on_top,
    get_active_normal_window,
    is_window_still_valid,
    place_behind_window,
    set_always_on_top,
)

SHY_EMOTIONS = {"assustado", "triste"}
HAPPY_EMOTIONS = {"feliz", "contente", "curioso"}
MIN_HIDE_SECONDS = 8.0
MAX_HIDE_SECONDS = 15.0
MIN_COOLDOWN_SECONDS = 90.0
MAX_COOLDOWN_SECONDS = 120.0


class HideBehindController:
    def __init__(
        self,
        get_window_fn=None,
        valid_window_fn=None,
        behind_fn=None,
        topmost_fn=None,
        ensure_topmost_fn=None,
    ):
        self._get_window = get_window_fn or get_active_normal_window
        self._valid_window = valid_window_fn or is_window_still_valid
        self._place_behind = behind_fn or place_behind_window
        self._set_topmost = topmost_fn or set_always_on_top
        self._ensure_topmost = ensure_topmost_fn or (
            ensure_always_on_top if topmost_fn is None else (lambda hwnd, force=False: self._set_topmost(hwnd))
        )

        self.hidden = False
        self.manual = False
        self.target_hwnd: int | None = None
        self.target_app = ""
        self.peek_side = "right"
        self.entered_at = 0.0
        self.max_dwell = 12.0
        self.last_exit_at = -1e9
        self.cooldown_until = -1e9
        self._last_z_sync = -1e9
        self._last_top_guard = -1e9
        self.cooldown = 100.0

    def _compute_peek_pos(self, body, win_rect, screen_rect) -> tuple[float, float, str]:
        wl, wt, wr, wb = win_rect
        sl, st, sr, sb = screen_rect
        ex, ey = body.extents()

        space_left = wl - sl
        space_right = sr - wr
        if space_right >= ex * 1.1 and (abs(body.x - wr) <= abs(body.x - wl) or space_left < ex * 1.1):
            side = "right"
            px = min(sr - ex, wr + ex * 0.28)
        elif space_left >= ex * 1.1:
            side = "left"
            px = max(sl + ex, wl - ex * 0.28)
        else:
            side = "top"
            px = min(wr - ex, max(wl + ex, body.x))
            py = max(st + ey, wt - ey * 0.25)
            return px, py, side

        py = min(sb - ey, max(wt + ey + 30.0, min(wb - ey - 10.0, body.y)))
        return px, py, side

    def enter_hide(
        self,
        now: float,
        pet_hwnd: int,
        body,
        screen_rect,
        exclude_hwnds: set[int],
        infos=None,
        manual: bool = False,
        duration: float | None = None,
    ) -> dict | None:
        win = self._get_window(exclude_hwnds, infos)
        if win is None:
            return None
        wl, wt, wr, wb = win["rect"]
        sl, st, sr, sb = screen_rect
        if wr <= sl or wl >= sr or wb <= st or wt >= sb:
            return None
        px, py, side = self._compute_peek_pos(body, win["rect"], screen_rect)
        self.hidden = True
        self.manual = bool(manual)
        self.target_hwnd = int(win["hwnd"])
        self.target_app = str(win.get("process", "")).replace(".exe", "")
        self.peek_side = side
        self.entered_at = now
        self.max_dwell = (
            max(MIN_HIDE_SECONDS, min(MAX_HIDE_SECONDS, float(duration)))
            if duration is not None
            else random.uniform(MIN_HIDE_SECONDS, MAX_HIDE_SECONDS)
        )
        self._last_z_sync = now
        body.x = px
        body.y = py
        body.vx = 0.0
        body.vy = 0.0
        body.grounded = True
        body.platform = None
        self._place_behind(pet_hwnd, self.target_hwnd)
        return {"action": "entered", "app": self.target_app, "side": side, "max_dwell": round(self.max_dwell, 1)}

    def exit_hide(self, now: float, pet_hwnd: int, body, hop: bool = True) -> dict | None:
        if not self.hidden:
            return None
        self.hidden = False
        self.manual = False
        self.target_hwnd = None
        self.last_exit_at = now
        self.cooldown = random.uniform(MIN_COOLDOWN_SECONDS, MAX_COOLDOWN_SECONDS)
        self.cooldown_until = now + self.cooldown
        self._last_top_guard = now
        self._set_topmost(pet_hwnd)
        if hop and not body.held:
            push = 90.0 if self.peek_side == "right" else (-90.0 if self.peek_side == "left" else 0.0)
            body.jump(push, -230.0)
        return {"action": "exited"}

    def toggle_manual(self, now: float, pet_hwnd: int, body, screen_rect, exclude_hwnds: set[int], infos=None) -> dict | None:
        if self.hidden:
            return self.exit_hide(now, pet_hwnd, body, hop=True)
        return self.enter_hide(now, pet_hwnd, body, screen_rect, exclude_hwnds, infos=infos, manual=True)

    def ensure_front(self, now: float, pet_hwnd: int, force: bool = False):
        if self.hidden or not pet_hwnd:
            return
        if force or (now - self._last_top_guard) >= 0.65:
            self._last_top_guard = now
            self._ensure_topmost(pet_hwnd, force=force)

    def tick(
        self,
        now: float,
        pet_hwnd: int,
        body,
        cursor: tuple[float, float],
        screen_rect,
        exclude_hwnds: set[int],
        *,
        emotion: str,
        protest_stage: int,
        ninja_active: bool,
        hide_motor_hz: float,
        allow_hide: bool,
        asleep: bool,
        blocked: bool,
        flying: bool = False,
        dt: float = 0.016,
        infos=None,
    ) -> dict | None:
        if body.held or blocked or flying or not allow_hide:
            if self.hidden:
                return self.exit_hide(now, pet_hwnd, body, hop=False)
            if not blocked:
                self.ensure_front(now, pet_hwnd, force=False)
            return None

        if self.hidden:
            win_rect = self._valid_window(self.target_hwnd, infos) if self.target_hwnd else None
            if win_rect is None:
                return self.exit_hide(now, pet_hwnd, body, hop=True)
            dwell = now - self.entered_at
            dist_cursor = math.hypot(cursor[0] - body.x, cursor[1] - body.y)
            if dwell >= self.max_dwell:
                return self.exit_hide(now, pet_hwnd, body, hop=True)
            if dwell >= 1.5 and dist_cursor < 95.0:
                return self.exit_hide(now, pet_hwnd, body, hop=True)
            if not self.manual and dwell >= 4.0 and emotion in HAPPY_EMOTIONS and not ninja_active and protest_stage < 3:
                return self.exit_hide(now, pet_hwnd, body, hop=True)
            px, py, side = self._compute_peek_pos(body, win_rect, screen_rect)
            self.peek_side = side
            body.x += (px - body.x) * 0.25
            body.y += (py - body.y) * 0.25
            body.vx = 0.0
            body.vy = 0.0
            body.grounded = True
            if (now - self._last_z_sync) >= 0.35 and self.target_hwnd:
                self._last_z_sync = now
                self._place_behind(pet_hwnd, self.target_hwnd)
            return None

        self.ensure_front(now, pet_hwnd, force=False)

        if asleep or now < self.cooldown_until or not body.grounded:
            return None

        step_dt = max(0.005, min(0.25, float(dt)))
        wants_hide = False
        if ninja_active:
            wants_hide = random.random() < min(1.0, step_dt * 1.4)
        elif emotion in SHY_EMOTIONS or protest_stage == 3:
            wants_hide = random.random() < min(0.5, step_dt * 0.09)
        elif hide_motor_hz >= 10.5:
            wants_hide = random.random() < min(0.25, step_dt * 0.025)

        if wants_hide:
            return self.enter_hide(now, pet_hwnd, body, screen_rect, exclude_hwnds, infos=infos, manual=False)
        return None
