from __future__ import annotations

import math
import random

from ..plataforma.zorder import (
    get_active_normal_window,
    is_window_still_valid,
    place_behind_window,
    set_always_on_top,
)

SHY_EMOTIONS = {"assustado", "triste"}
HAPPY_EMOTIONS = {"feliz", "contente", "curioso"}


class HideBehindController:
    def __init__(
        self,
        get_window_fn=None,
        valid_window_fn=None,
        behind_fn=None,
        topmost_fn=None,
    ):
        self._get_window = get_window_fn or get_active_normal_window
        self._valid_window = valid_window_fn or is_window_still_valid
        self._place_behind = behind_fn or place_behind_window
        self._set_topmost = topmost_fn or set_always_on_top

        self.hidden = False
        self.manual = False
        self.target_hwnd: int | None = None
        self.target_app = ""
        self.peek_side = "right"
        self.entered_at = 0.0
        self.last_exit_at = -1e9
        self._last_z_sync = -1e9
        self.cooldown = 24.0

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

    def enter_hide(self, now: float, pet_hwnd: int, body, screen_rect, exclude_hwnds: set[int], infos=None, manual: bool = False) -> dict | None:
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
        self._last_z_sync = now
        body.x = px
        body.y = py
        body.vx = 0.0
        body.vy = 0.0
        body.grounded = True
        body.platform = None
        self._place_behind(pet_hwnd, self.target_hwnd)
        return {"action": "entered", "app": self.target_app, "side": side}

    def exit_hide(self, now: float, pet_hwnd: int, body, hop: bool = True) -> dict | None:
        if not self.hidden:
            return None
        self.hidden = False
        self.manual = False
        self.target_hwnd = None
        self.last_exit_at = now
        self._set_topmost(pet_hwnd)
        if hop and not body.held:
            push = 90.0 if self.peek_side == "right" else (-90.0 if self.peek_side == "left" else 0.0)
            body.jump(push, -230.0)
        return {"action": "exited"}

    def toggle_manual(self, now: float, pet_hwnd: int, body, screen_rect, exclude_hwnds: set[int], infos=None) -> dict | None:
        if self.hidden:
            return self.exit_hide(now, pet_hwnd, body, hop=True)
        return self.enter_hide(now, pet_hwnd, body, screen_rect, exclude_hwnds, infos=infos, manual=True)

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
        infos=None,
    ) -> dict | None:
        if body.held or blocked or not allow_hide:
            if self.hidden:
                return self.exit_hide(now, pet_hwnd, body, hop=False)
            return None

        if self.hidden:
            win_rect = self._valid_window(self.target_hwnd, infos) if self.target_hwnd else None
            if win_rect is None:
                return self.exit_hide(now, pet_hwnd, body, hop=True)
            dwell = now - self.entered_at
            dist_cursor = math.hypot(cursor[0] - body.x, cursor[1] - body.y)
            if not self.manual:
                if dwell >= 2.0 and dist_cursor < 90.0:
                    return self.exit_hide(now, pet_hwnd, body, hop=True)
                if dwell >= 4.5 and emotion in HAPPY_EMOTIONS and not ninja_active and protest_stage < 3:
                    return self.exit_hide(now, pet_hwnd, body, hop=True)
                if dwell >= 30.0:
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

        if asleep or (now - self.last_exit_at) < self.cooldown:
            return None

        wants_hide = (
            emotion in SHY_EMOTIONS
            or protest_stage == 3
            or ninja_active
            or (hide_motor_hz >= 9.5 and random.random() < 0.06)
        )
        if wants_hide and body.grounded:
            return self.enter_hide(now, pet_hwnd, body, screen_rect, exclude_hwnds, infos=infos, manual=False)
        return None
