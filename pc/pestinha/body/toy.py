import math

from ..ajustes import (
    INTERVALO_CURSOR as CURSOR_COOLDOWN,
    LONGE_BOLINHA as FAR,
    PERTO_BOLINHA as NEAR,
    RAIO_BOLINHA as RADIUS,
    REPOUSO_BATIDA as REST,
)


class ToyTracker:

    def __init__(self):
        self.away = False

    def update(self, ball_xy, pet_xy, user_handled):
        d = math.hypot(ball_xy[0] - pet_xy[0], ball_xy[1] - pet_xy[1])
        taken = False
        if d > FAR and user_handled and not self.away:
            self.away = True
            taken = True
        if d < NEAR:
            self.away = False
        near = max(0.0, min(1.0, (NEAR * 1.5 - d) / (NEAR * 1.5 - NEAR * 0.3)))
        return taken, near


def bounce_off(ball, rects):
    b = ball.body
    for rx, ry, rw, rh in rects:
        nx = max(rx, min(b.x, rx + rw))
        ny = max(ry, min(b.y, ry + rh))
        dx, dy = b.x - nx, b.y - ny
        d2 = dx * dx + dy * dy
        if d2 >= RADIUS * RADIUS:
            continue
        if d2 < 1e-12:
            options = [(b.x - rx, -1, 0), (rx + rw - b.x, 1, 0), (b.y - ry, 0, -1), (ry + rh - b.y, 0, 1)]
            dist, ux, uy = min(options)
            b.x += ux * (dist + RADIUS)
            b.y += uy * (dist + RADIUS)
        else:
            d = math.sqrt(d2)
            ux, uy = dx / d, dy / d
            push = RADIUS - d
            b.x += ux * push
            b.y += uy * push
        vn = b.vx * ux + b.vy * uy
        if vn < 0:
            b.vx -= (1 + REST) * vn * ux
            b.vy -= (1 + REST) * vn * uy
            if abs(b.vy) < 40 and uy < -0.5:
                b.vy = 0.0
    ball.place()


def kick(ball, vx, vy):
    ball.body.vx = vx
    ball.body.vy = vy
    ball.body.grounded = False
    ball.body.platform = None


def push_from_cursor(ball, cursor, cursor_vel, now, last_push):
    if ball.dragging or not ball.isVisible() or now - last_push < CURSOR_COOLDOWN:
        return last_push
    b = ball.body
    dx, dy = b.x - cursor[0], b.y - cursor[1]
    d = math.hypot(dx, dy)
    if d >= RADIUS + 6:
        return last_push
    nx, ny = (dx / d, dy / d) if d > 1e-6 else (0.0, -1.0)
    b.x = cursor[0] + nx * (RADIUS + 6)
    b.y = cursor[1] + ny * (RADIUS + 6)
    speed_in = math.hypot(cursor_vel[0], cursor_vel[1])
    if speed_in > 50:
        ux, uy = cursor_vel[0] / speed_in, cursor_vel[1] / speed_in
    else:
        ux, uy = nx, ny
    speed = max(260.0, min(1200.0, speed_in * 0.8))
    ball.kick(ux * speed, uy * speed - 120.0)
    return now
