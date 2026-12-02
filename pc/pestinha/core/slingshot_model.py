from __future__ import annotations

import math
from dataclasses import dataclass

FIELD_W = 640.0
FIELD_H = 400.0
ANCHOR_X = 125.0
ANCHOR_Y = 275.0
MAX_PULL = 95.0
LAUNCH_SCALE = 7.4
GRAVITY = 680.0
PET_RADIUS = 20.0


@dataclass
class TargetBlock:
    x: float
    y: float
    w: float
    h: float
    hp: int = 1
    kind: str = "target"
    vy: float = 0.0
    alive: bool = True


class SlingshotModel:

    def __init__(self, on_event=None):
        self.on_event = on_event
        self.level = 1
        self.score = 0
        self.shots_left = 5
        self.state = "READY"
        self.pet_x = ANCHOR_X
        self.pet_y = ANCHOR_Y
        self.vx = 0.0
        self.vy = 0.0
        self.flight_time = 0.0
        self.blocks: list[TargetBlock] = []
        self._load_level(1)

    def _emit(self, kind: str, x: float, y: float):
        if self.on_event is not None:
            self.on_event(kind, x, y)

    def _load_level(self, level: int):
        self.level = max(1, int(level))
        self.shots_left = 5 + (1 if self.level >= 4 else 0)
        self.blocks = []
        base_x = 430.0
        rows = min(4, 2 + (self.level - 1) // 2)
        cols = min(3, 1 + (self.level + 1) // 2)
        for c in range(cols):
            for r in range(rows):
                bx = base_x + c * 56.0
                by = FIELD_H - 42.0 - r * 44.0
                is_moving = self.level >= 3 and c == cols - 1 and r == rows - 1
                kind = "moving" if is_moving else ("wood" if r == 0 and self.level >= 2 else "target")
                hp = 2 if kind == "wood" else 1
                self.blocks.append(TargetBlock(bx, by, 40.0, 36.0, hp=hp, kind=kind, vy=(55.0 if is_moving else 0.0)))
        self._reset_pet()

    def _reset_pet(self):
        self.pet_x = ANCHOR_X
        self.pet_y = ANCHOR_Y
        self.vx = 0.0
        self.vy = 0.0
        self.flight_time = 0.0
        if self.state not in ("WON", "OVER"):
            self.state = "READY"

    def remaining_targets(self) -> int:
        return sum(1 for b in self.blocks if b.alive)

    def pull(self, x: float, y: float):
        if self.state not in ("READY", "AIMING"):
            return
        dx = x - ANCHOR_X
        dy = y - ANCHOR_Y
        dist = math.hypot(dx, dy)
        if dist > MAX_PULL and dist > 0:
            dx = dx / dist * MAX_PULL
            dy = dy / dist * MAX_PULL
        self.pet_x = ANCHOR_X + dx
        self.pet_y = ANCHOR_Y + dy
        self.state = "AIMING"

    def preview_trajectory(self, steps: int = 14) -> list[tuple[float, float]]:
        if self.state != "AIMING":
            return []
        vx = (ANCHOR_X - self.pet_x) * LAUNCH_SCALE
        vy = (ANCHOR_Y - self.pet_y) * LAUNCH_SCALE
        pts = []
        for i in range(1, steps + 1):
            t = i * 0.055
            px = self.pet_x + vx * t
            py = self.pet_y + vy * t + 0.5 * GRAVITY * t * t
            if px > FIELD_W or py > FIELD_H:
                break
            pts.append((px, py))
        return pts

    def release(self) -> bool:
        if self.state != "AIMING":
            return False
        dx = ANCHOR_X - self.pet_x
        dy = ANCHOR_Y - self.pet_y
        if math.hypot(dx, dy) < 12.0:
            self._reset_pet()
            return False
        self.vx = dx * LAUNCH_SCALE
        self.vy = dy * LAUNCH_SCALE
        self.shots_left = max(0, self.shots_left - 1)
        self.flight_time = 0.0
        self.state = "FLYING"
        self._emit("launch", self.pet_x, self.pet_y)
        return True

    def next_level(self):
        if self.state == "WON":
            self.state = "READY"
            self._load_level(self.level + 1)

    def restart(self):
        self.score = 0
        self.state = "READY"
        self._load_level(1)

    def tick(self, seconds: float):
        if not math.isfinite(seconds) or seconds <= 0:
            return
        left = min(0.05, seconds)
        while left > 0:
            dt = min(1.0 / 180.0, left)
            self._step(dt)
            left -= dt

    def _step(self, dt: float):
        for b in self.blocks:
            if b.alive and b.vy != 0.0:
                b.y += b.vy * dt
                if b.y < 60.0:
                    b.y = 60.0
                    b.vy = abs(b.vy)
                elif b.y + b.h > FIELD_H - 30.0:
                    b.y = FIELD_H - 30.0 - b.h
                    b.vy = -abs(b.vy)

        if self.state != "FLYING":
            return

        self.flight_time += dt
        self.vy += GRAVITY * dt
        self.pet_x += self.vx * dt
        self.pet_y += self.vy * dt

        if self.pet_y + PET_RADIUS >= FIELD_H - 12.0:
            self.pet_y = FIELD_H - 12.0 - PET_RADIUS
            self.vy = -abs(self.vy) * 0.45
            self.vx *= 0.72

        for b in self.blocks:
            if not b.alive:
                continue
            nx = max(b.x, min(b.x + b.w, self.pet_x))
            ny = max(b.y, min(b.y + b.h, self.pet_y))
            if (self.pet_x - nx) ** 2 + (self.pet_y - ny) ** 2 <= PET_RADIUS ** 2:
                b.hp -= 1
                self.vx *= 0.72
                self.vy = -abs(self.vy) * 0.45
                if b.hp <= 0:
                    b.alive = False
                    self.score += 50 if b.kind == "moving" else (30 if b.kind == "wood" else 20)
                    self._emit("hit", b.x + b.w / 2, b.y + b.h / 2)
                else:
                    self.score += 10
                    self._emit("chip", b.x + b.w / 2, b.y + b.h / 2)
                if self.remaining_targets() == 0:
                    self.score += self.shots_left * 25
                    self.state = "WON"
                    self._emit("win", FIELD_W / 2, FIELD_H / 2)
                    return
                break

        stopped = (
            self.pet_x > FIELD_W + 40
            or self.pet_x < -40
            or self.flight_time > 5.0
            or (self.pet_y >= FIELD_H - 14.0 - PET_RADIUS and abs(self.vx) < 25.0 and abs(self.vy) < 25.0)
        )
        if stopped:
            if self.remaining_targets() == 0:
                self.state = "WON"
                self._emit("win", FIELD_W / 2, FIELD_H / 2)
            elif self.shots_left <= 0:
                self.state = "OVER"
                self._emit("over", self.pet_x, self.pet_y)
            else:
                self._reset_pet()
