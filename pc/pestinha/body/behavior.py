import math
import random

from ..core.physics import CLOSE_BUTTONS, GRAVITY, wrap_angle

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

    def look_at(self, x, y, now):
        self.look = (x, y, now + LOOK_SECONDS)

    def on_emotion(self, emotion, now):
        if emotion == self.emotion:
            return
        self.emotion = emotion
        self.next_roam = now
        if emotion == "assustado" and self.body.grounded:
            power = self.tone.startle_power()
            self.body.jump(random.uniform(-150, 150), -power, random.uniform(-200, 200))
        elif emotion == "dramatico" and self.body.grounded:
            self.body.jump(0.0, -500.0, random.choice((-1, 1)) * 540.0)

    def start_mission(self, plan, bounds, cursor, now):
        kind, thing = plan
        left, _top, right, _bottom = bounds
        margin = 140
        far_x = right - margin if self.body.x < (left + right) / 2 else left + margin
        if kind == "cross":
            self.mission = ("cross", far_x, now + DELIVER_TIMEOUT)
        elif kind == "deliver":
            options = [random.uniform(left + margin, right - margin) for _ in range(6)]
            x = max(options, key=lambda ox: abs(ox - cursor[0]))
            direction = 1 if x > self.body.x else -1
            ex, ey = self.body.extents()
            thing.carried = True
            self.mischief.attach(
                thing,
                self.body.x - direction * (ex + thing.width() / 2 + CARRY_GAP),
                self.body.y + ey - thing.height() / 2,
            )
            self.mission = ("deliver", thing, x, now + DELIVER_TIMEOUT)

    def drop_carried(self):
        if self.mission and self.mission[0] == "deliver":
            thing = self.mission[1]
            if thing in self.mischief.things:
                self.mischief.release(thing)
        self.mission = None

    def tick(self, dt, now, cursor, bounds, prof, platforms=()):
        body = self.body
        st = self.state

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
            self.drop_carried()
            self.tipped_since = None
            return

        if self.mission and self.mission[0] == "deliver":
            thing = self.mission[1]
            if thing not in self.mischief.things:
                self.mission = None
            elif not body.grounded and abs(body.vy) > 600:
                self.drop_carried()
            else:
                direction = 1 if self.mission[2] > body.x else -1
                ex, ey = body.extents()
                self.mischief.follow(
                    thing,
                    body.x - direction * (ex + thing.width() / 2 + CARRY_GAP),
                    body.y + ey - thing.height() / 2,
                    dt,
                )

        if not body.grounded:
            return

        if self.fuga_alvo is not None:
            if abs(body.x - self.fuga_alvo) < 20:
                self.fuga_alvo = None
            else:
                self._slide_to(self.fuga_alvo, 160.0)
                return

        if st.castigo:
            self.drop_carried()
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
            if self.emotion != "triste" and now - self.tipped_since > prof["righting_after"]:
                turn = -wrap_angle(body.angle)
                body.jump(0.0, -650.0, turn * 1.6)
                self.tipped_since = None
            return
        self.tipped_since = None

        left, _top, right, _bottom = bounds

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
                    self.drop_carried()
                    self.next_roam = now + 2.0
                else:
                    self._slide_to(target, 190.0 * max(0.5, self.tone.vigor()))
                    return
            elif self.mission[0] == "cross":
                target, deadline = self.mission[1], self.mission[2]
                if abs(body.x - target) < 20 or now > deadline:
                    self.mission = None
                    self.next_roam = now + 2.0
                else:
                    self._slide_to(target, 260.0)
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
        if now >= self.next_roam:
            self.next_roam = now + random.uniform(*prof["roam_interval"]) * tone.roam_scale()
            self.target_x = self._pick_target(cursor, left, right)
            if platforms and random.random() < tone.climb_chance() and self._jump_to_window(platforms):
                return
            if random.random() < tone.hop_chance():
                spin = random.choice((-1, 1)) * 720.0 if random.random() < tone.spin_chance() else 0.0
                body.jump(body.vx, -tone.hop_power() * random.uniform(0.85, 1.15), spin)
                return

        if self.target_x is not None:
            if abs(body.x - self.target_x) < 12 or random.random() < tone.hesitation() * dt:
                self.target_x = None
            else:
                self._slide_to(self.target_x, tone.speed())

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

    def _pick_target(self, cursor, left, right):
        x = self.body.x
        if self.toy and self.emotion in ("feliz", "curioso", "contente") and random.random() < 0.75:
            if abs(self.toy[0] - x) > 40:
                return min(right - 80, max(left + 80, self.toy[0]))
        if self.emotion == "curioso":
            side = 1 if x > cursor[0] else -1
            return min(right - 80, max(left + 80, cursor[0] + side * CURIOUS_DISTANCE))
        if self.canto:
            return left + 80 if x - left < right - x else right - 80
        if self.emotion == "observando" and random.random() < 1.0 - self.tone.drive():
            return None
        reach = 120 + 450 * self.tone.drive()
        return min(right - 80, max(left + 80, x + random.uniform(-reach, reach)))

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
