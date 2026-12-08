import math
import random

from ..core.jetpack import DEFAULT_MOBILITY_MODE, MOBILITY_PRESETS, normalize_mobility_mode
from ..core.physics import CLOSE_BUTTONS, GRAVITY, wrap_angle
from ..core.screens import (
    find_neighbor,
    has_horizontal_path,
    normalize_screens,
    pick_other_screen_target,
    screen_index_for_point,
)

STILL = ("assustado", "dramatico", "dormindo")
GLANCE_EVERY = 1.2

LOOK_SECONDS = 2.5
MAX_CLIMB = 800

CURIOUS_DISTANCE = 170
DELIVER_TIMEOUT = 14.0
CARRY_GAP = 14


class Behavior:
    def __init__(self, body, state, mischief):
        self.body = body
        self.state = state
        self.mischief = mischief
        self.target_x = None
        self.next_roam = 0.0
        self.emotion = "observando"
        self.tipped_since = None
        self.mission = None
        self.look = None
        self.tone = state.tone
        self.glance = None
        self.state.protest_stage = 0
        self.toy = None
        self.ball = None
        self.play = None
        self.play_pull = 0.0
        self.canto = False
        self.fuga_alvo = None
        self.march_dir = 1
        self.next_glance = 0.0
        self.travel_target_screen = None
        self.pending_portal_target = None
        self.mobility_mode = DEFAULT_MOBILITY_MODE
        self._walk_deadline = 0.0
        self._last_screen_idx = None
        self._screen_stay_until = 0.0
        self._local_walks_done = 0

    def look_at(self, x, y, now):
        self.look = (x, y, now + LOOK_SECONDS)

    def on_emotion(self, emotion, now):
        if emotion == self.emotion:
            return
        self.emotion = emotion
        if emotion in STILL:
            self.target_x = None
            self.travel_target_screen = None
            self.next_roam = now
        elif self.target_x is None:
            self.next_roam = min(self.next_roam, now + 0.35)
        if emotion == "assustado" and self.body.grounded:
            power = self.tone.startle_power()
            self.body.jump(random.uniform(-150, 150), -power, random.uniform(-200, 200))
        elif emotion == "dramatico" and self.body.grounded:
            self.body.jump(0.0, -460.0, random.choice((-1, 1)) * 360.0)

    def start_mission(self, plan, bounds, cursor, now, screens=None):
        kind, thing = plan
        screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else []
        left, _top, right, _bottom = bounds
        margin = 140
        if len(screen_list) > 1:
            cur_idx = screen_index_for_point(self.body.x, self.body.y, screen_list)
            cursor_idx = screen_index_for_point(cursor[0], cursor[1], screen_list)
            if kind == "deliver" and has_horizontal_path(cur_idx, cursor_idx, screen_list):
                left, _top, right, _bottom = screen_list[cursor_idx]
            elif kind == "cross":
                alt = pick_other_screen_target(cur_idx, screen_list, margin=margin)
                if alt is not None and has_horizontal_path(cur_idx, alt[0], screen_list):
                    self.mission = ("cross", alt[1], now + DELIVER_TIMEOUT + 4.0)
                    self.travel_target_screen = alt[0]
                    return
                left, _top, right, _bottom = screen_list[cur_idx]
        far_x = right - margin if self.body.x < (left + right) / 2 else left + margin
        if kind == "cross":
            self.mission = ("cross", far_x, now + DELIVER_TIMEOUT)
        elif kind == "deliver":
            ex, ey = self.body.extents()
            safe_margin = max(float(margin), thing.width() + ex + CARRY_GAP + 24.0)
            lo = left + safe_margin
            hi = right - safe_margin
            if hi <= lo:
                x = (left + right) / 2.0
            else:
                options = [random.uniform(lo, hi) for _ in range(6)]
                x = max(options, key=lambda ox: abs(ox - cursor[0]))
            direction = 1 if x > self.body.x else -1
            thing.carried = True
            start_bounds = screen_list[screen_index_for_point(self.body.x, self.body.y, screen_list)] if screen_list else bounds
            self.mischief.attach(
                thing,
                self.body.x - direction * (ex + thing.width() / 2 + CARRY_GAP),
                self.body.y + ey - thing.height() / 2,
                bounds=start_bounds,
            )
            self.mission = ("deliver", thing, x, now + DELIVER_TIMEOUT)

    def start_screen_walk(self, target_x, dst_idx, now, timeout=18.0):
        self.drop_carried()
        self.travel_target_screen = dst_idx
        self.target_x = float(target_x)
        self._walk_deadline = now + float(timeout)
        self.mission = ("cross", float(target_x), now + float(timeout))
        self.next_roam = now + float(timeout)

    def drop_carried(self, bounds=None, screens=None):
        if self.mission and self.mission[0] == "deliver":
            thing = self.mission[1]
            if thing in self.mischief.things:
                self.mischief.release(thing, bounds=bounds, screens=screens)
        self.mission = None

    def tick(self, dt, now, cursor, bounds, prof, platforms=(), screens=None):
        body = self.body
        st = self.state
        screen_list = normalize_screens(screens, fallback=bounds) if screens is not None else []
        multi = len(screen_list) > 1
        cur_idx = screen_index_for_point(body.x, body.y, screen_list) if multi else 0
        cur_bounds = screen_list[cur_idx] if multi else bounds
        preset = MOBILITY_PRESETS[normalize_mobility_mode(self.mobility_mode)]
        if multi:
            if self._last_screen_idx is None:
                self._last_screen_idx = cur_idx
            elif cur_idx != self._last_screen_idx:
                self._last_screen_idx = cur_idx
                stay_lo, stay_hi = preset["screen_stay"]
                self._screen_stay_until = now + random.uniform(stay_lo, stay_hi)
                self._local_walks_done = 0
            if self.travel_target_screen == cur_idx:
                self.travel_target_screen = None

        if self.look and now > self.look[2]:
            self.look = None
        dizzy = st.dizzy(now)
        if dizzy:
            gaze = (math.cos(now * 14.0), math.sin(now * 14.0))
        elif body.upright() and self.state.protest_stage == 3 and self.emotion == "triste":
            gaze = (0.0, 0.9)
        elif body.upright() and self.state.protest_stage == 3:
            side = 1 if cursor[0] < body.x else -1
            gaze = (side * 0.9, 0.4)
        elif body.upright() and self.state.protest_stage in (1, 4):
            dx, dy = cursor[0] - body.x, cursor[1] - body.y
            dist = math.hypot(dx, dy) or 1.0
            gaze = (dx / dist, dy / dist)
        elif body.upright():
            if now >= self.next_glance:
                self.next_glance = now + GLANCE_EVERY
                self.glance = None if random.random() < self.tone.watch() else (
                    body.x + random.uniform(-600, 600), body.y + random.uniform(-400, 150))
            point = self.look[:2] if self.look else (self.glance or cursor)
            dx, dy = point[0] - body.x, point[1] - body.y
            dist = math.hypot(dx, dy) or 1.0
            gaze = (dx / dist, dy / dist)
            if self.emotion == "triste":
                gaze = (gaze[0] * 0.3, 0.8)
        else:
            a = math.radians(body.angle)
            gaze = (-math.sin(a), -math.cos(a))
        st.gaze = gaze
        st.shake = self.tone.shake()

        if body.held:
            self.drop_carried(bounds=cur_bounds, screens=screen_list if multi else [bounds])
            self.target_x = None
            self._walk_deadline = 0.0
            self.travel_target_screen = None
            self.tipped_since = None
            return

        if self.mission and self.mission[0] == "deliver":
            thing = self.mission[1]
            if thing not in self.mischief.things:
                self.mission = None
            elif not body.grounded and abs(body.vy) > 600:
                self.drop_carried(bounds=cur_bounds, screens=screen_list if multi else [bounds])
            else:
                direction = 1 if self.mission[2] > body.x else -1
                ex, ey = body.extents()
                self.mischief.follow(
                    thing,
                    body.x - direction * (ex + thing.width() / 2 + CARRY_GAP),
                    body.y + ey - thing.height() / 2,
                    dt,
                    bounds=cur_bounds,
                    screens=screen_list if multi else [bounds],
                )

        if not body.grounded or getattr(body, "flying", False):
            return

        if self.fuga_alvo is not None:
            if not body.upright():
                turn = -wrap_angle(body.angle)
                body.jump(0.0, -480.0, turn * 2.0)
                return
            if abs(body.x - self.fuga_alvo) < 20:
                self.fuga_alvo = None
            else:
                self._slide_to(self.fuga_alvo, 160.0)
                return

        if st.castigo:
            self.drop_carried(bounds=cur_bounds, screens=screen_list if multi else [bounds])
            body.vx = 0.0
            self.next_roam = now + 1.0
            return

        if st.at_desk:
            body.vx = 0.0
            st.gaze = (0.0, 0.9)
            self.next_roam = now + 1.0
            return
        if dizzy or self.emotion == "dormindo" or (st.caressing(now) and not self.mission):
            body.vx = 0.0
            self.next_roam = now + 1.0
            return

        if not body.upright():
            if self.tipped_since is None:
                self.tipped_since = now
            righting_delay = min(1.2, float(prof.get("righting_after", 1.2)))
            if now - self.tipped_since >= righting_delay:
                turn = -wrap_angle(body.angle)
                body.jump(0.0, -520.0, turn * 2.0)
                self.tipped_since = None
            return
        self.tipped_since = None

        left, _top, right, _bottom = cur_bounds

        if self.canto:
            corner = left + 90 if body.x - left < right - body.x else right - 90
            if abs(body.x - corner) > 12:
                self._slide_to(corner, 110.0)
            else:
                body.vx = 0.0
            return

        if self.mission:
            if self.mission[0] == "deliver":
                target, deadline = self.mission[2], self.mission[3]
                if abs(body.x - target) < 20 or now > deadline:
                    self.drop_carried(bounds=cur_bounds, screens=screen_list if multi else [bounds])
                    self.next_roam = now + 2.0
                else:
                    self._slide_to(target, 190.0 * max(0.5, self.tone.vigor()))
                    return
            elif self.mission[0] == "cross":
                target, deadline = self.mission[1], self.mission[2]
                if abs(body.x - target) < 24 or now > deadline:
                    self.mission = None
                    self.travel_target_screen = None
                    self.next_roam = now + 2.0
                else:
                    self._slide_to(target, 280.0 if multi else 260.0)
                    return

        if self.state.protest_stage:
            self._protest_move(dt, now, left, right)
            return

        if self.play is not None and self.ball is not None and self.emotion not in STILL and not st.at_desk:
            if self.play.tick(now, body, self.ball, cursor, self.emotion, self.play_pull):
                body.jump(0.0, -180.0)

        tone = self.tone
        if self.emotion in STILL:
            return
        if self.target_x is not None and self._walk_deadline > 0.0 and now >= self._walk_deadline:
            self.target_x = None
            self.travel_target_screen = None
            self._walk_deadline = 0.0
            self.next_roam = now

        if self.target_x is None and now >= self.next_roam:
            self.target_x = self._pick_target(
                cursor,
                left,
                right,
                screens=screen_list if multi else None,
                cur_idx=cur_idx,
                now=now,
            )
            if self.target_x is None:
                self.next_roam = self._pause_after_walk(now, prof, preset)
            else:
                base_spd = max(90.0, tone.mobility_speed(preset["speed_mult"], preset["min_speed"]))
                est_time = abs(self.target_x - body.x) / base_spd
                self._walk_deadline = now + max(8.0, min(22.0, est_time * 1.9 + 4.5))
                climb_p = min(
                    preset["max_climb"],
                    max(0.05 if self.mobility_mode != "calmo" else 0.02, tone.climb_chance() * preset["climb_mult"]),
                )
                if platforms and self.travel_target_screen is None and random.random() < climb_p and self._jump_to_window(platforms):
                    self.target_x = None
                    self._walk_deadline = 0.0
                    self.next_roam = self._pause_after_walk(now, prof, preset)
                    return
                hop_p = min(
                    preset["max_hop"],
                    max(0.04 if self.mobility_mode != "calmo" else 0.02, tone.hop_chance() * preset["hop_mult"]),
                )
                if self.travel_target_screen is None and abs(self.target_x - body.x) > 160.0 and random.random() < hop_p:
                    direction = 1.0 if self.target_x > body.x else -1.0
                    spin = random.choice((-1, 1)) * 360.0 if random.random() < tone.spin_chance() * 0.3 else 0.0
                    body.jump(direction * min(210.0, base_spd), -min(360.0, tone.hop_power() * random.uniform(0.75, 0.95)), spin)
                    return

        if self.target_x is not None:
            hes_rate = tone.hesitation() * preset["hesitation_mult"]
            hesitate = self.travel_target_screen is None and hes_rate > 0.0 and random.random() < hes_rate * dt
            if abs(body.x - self.target_x) < 18 or hesitate:
                self.target_x = None
                self.travel_target_screen = None
                self._walk_deadline = 0.0
                self._local_walks_done += 1
                self.next_roam = self._pause_after_walk(now, prof, preset)
            else:
                base_spd = tone.mobility_speed(preset["speed_mult"], preset["min_speed"])
                spd = max(base_spd, 200.0) if self.travel_target_screen is not None else base_spd
                self._slide_to(self.target_x, spd)

    def walk_to(self, x, speed):
        self._slide_to(x, speed)

    def _protest_move(self, dt, now, left, right):
        body = self.body
        stage = self.state.protest_stage
        if stage == 1:
            body.vx = 0.0
            return
        if stage == 3:
            corner = left + 90 if body.x - left < right - body.x else right - 90
            if abs(body.x - corner) > 12:
                self._slide_to(corner, 130.0)
            else:
                body.vx = 0.0
            return
        edge = right - 120 if self.march_dir > 0 else left + 120
        if (self.march_dir > 0 and body.x >= edge) or (self.march_dir < 0 and body.x <= edge):
            self.march_dir *= -1
        self._slide_to(right if self.march_dir > 0 else left, 150.0 if stage == 2 else 105.0)
        if random.random() < dt * (1.4 if stage == 2 else 0.6):
            body.jump(body.vx, -330.0 if stage == 2 else -220.0)

    def _pause_after_walk(self, now, prof, preset):
        prof_lo, prof_hi = prof["roam_interval"]
        if prof_hi <= 4.0:
            iv_lo, iv_hi = prof_lo * 0.5, prof_hi * 0.5
        else:
            iv_lo, iv_hi = preset["roam_interval"]
        scale = max(0.55, self.tone.roam_scale() * (0.82 if self.mobility_mode != "calmo" else 1.0))
        return now + random.uniform(iv_lo, iv_hi) * scale

    def _local_roam_bounds(self, left, right, screens, cur_idx):
        lo = left + 65.0
        hi = right - 65.0
        if screens and len(screens) > 1 and 0 <= cur_idx < len(screens):
            cur = screens[cur_idx]
            mid_y = (cur[1] + cur[3]) * 0.5
            if find_neighbor(cur_idx, "left", mid_y, screens, include_step_up=True) is not None:
                lo = max(lo, left + 140.0)
            if find_neighbor(cur_idx, "right", mid_y, screens, include_step_up=True) is not None:
                hi = min(hi, right - 140.0)
        if hi <= lo + 40.0:
            return left + 50.0, right - 50.0
        return lo, hi

    def _pick_target(self, cursor, left, right, screens=None, cur_idx=0, now=None):
        x = self.body.x
        multi = bool(screens and len(screens) > 1)
        preset = MOBILITY_PRESETS[normalize_mobility_mode(self.mobility_mode)]
        can_cross = multi and (
            now is None or (now >= self._screen_stay_until and self._local_walks_done >= 2)
        )
        lo, hi = self._local_roam_bounds(left, right, screens, cur_idx)

        if self.toy and self.emotion in ("feliz", "curioso", "contente") and random.random() < 0.28:
            if abs(self.toy[0] - x) > 90:
                if multi:
                    toy_idx = screen_index_for_point(self.toy[0], self.toy[1], screens)
                    if toy_idx == cur_idx:
                        self.travel_target_screen = None
                        return min(hi, max(lo, self.toy[0]))
                    if can_cross and has_horizontal_path(cur_idx, toy_idx, screens):
                        self.travel_target_screen = toy_idx
                        sl, _, sr, _ = screens[toy_idx]
                        return min(sr - 80, max(sl + 80, self.toy[0]))
                else:
                    return min(hi, max(lo, self.toy[0]))

        if self.emotion == "curioso":
            side = 1 if x > cursor[0] else -1
            want_cursor = abs(cursor[0] - x) > (CURIOUS_DISTANCE + 45.0) and (now is None or random.random() < 0.55)
            if want_cursor:
                if multi:
                    c_idx = screen_index_for_point(cursor[0], cursor[1], screens)
                    if c_idx == cur_idx:
                        self.travel_target_screen = None
                        return min(hi, max(lo, cursor[0] + side * CURIOUS_DISTANCE))
                    if can_cross and has_horizontal_path(cur_idx, c_idx, screens):
                        self.travel_target_screen = c_idx
                        sl, _, sr, _ = screens[c_idx]
                        return min(sr - 80, max(sl + 80, cursor[0] + side * CURIOUS_DISTANCE))
                else:
                    return min(hi, max(lo, cursor[0] + side * CURIOUS_DISTANCE))

        if self.canto:
            self.travel_target_screen = None
            return lo if x - left < right - x else hi

        if self.emotion == "observando" and random.random() < preset["cancel_observe"] * (1.0 - self.tone.drive()):
            self.travel_target_screen = None
            return None

        if can_cross and random.random() < preset["cross_screen_prob"]:
            alt = pick_other_screen_target(cur_idx, screens, margin=100.0)
            if alt is not None:
                dst_idx, tx, ty = alt
                if has_horizontal_path(cur_idx, dst_idx, screens):
                    self.travel_target_screen = dst_idx
                    return tx
                self.pending_portal_target = (dst_idx, tx, ty)
                return None

        self.travel_target_screen = None
        span = max(1.0, hi - lo)
        if span > 320.0 and random.random() < 0.72:
            rel = (x - lo) / span
            if rel < 0.35:
                zone_lo, zone_hi = lo + span * 0.45, hi
            elif rel > 0.65:
                zone_lo, zone_hi = lo, lo + span * 0.55
            else:
                if random.random() < 0.5:
                    zone_lo, zone_hi = lo, lo + span * 0.30
                else:
                    zone_lo, zone_hi = lo + span * 0.70, hi
            return random.uniform(zone_lo, zone_hi)

        reach = (200 + 540 * self.tone.drive()) * preset["reach_mult"]
        candidate = x + random.uniform(-reach, reach)
        if abs(candidate - x) < 160.0 and span > 320.0:
            candidate = x + (1 if x < (lo + hi) * 0.5 else -1) * random.uniform(220.0, max(280.0, span * 0.55))
        return min(hi, max(lo, candidate))

    def _jump_to_window(self, platforms):
        body = self.body
        ex, ey = body.extents()
        bottom = body.y + ey
        options = []
        for hwnd, p_left, p_right, p_top in platforms:
            if hwnd == body.platform:
                continue
            lo, hi = p_left + ex, p_right - CLOSE_BUTTONS - ex
            if hi - lo < 20 or not (-MAX_CLIMB < bottom - p_top < MAX_CLIMB):
                continue
            tx = min(hi, max(lo, body.x + random.uniform(-200, 200)))
            if abs(tx - body.x) < 1400:
                options.append((tx, p_top))
        if not options:
            return False
        tx, p_top = random.choice(options)
        apex = min(bottom, p_top) - 70
        t_up = math.sqrt(2 * (bottom - apex) / GRAVITY)
        t_down = math.sqrt(2 * (p_top - apex) / GRAVITY)
        body.jump((tx - body.x) / (t_up + t_down), -GRAVITY * t_up, random.uniform(-90, 90))
        return True

    def _slide_to(self, target, speed):
        direction = 1 if target > self.body.x else -1
        self.body.vx = direction * speed
