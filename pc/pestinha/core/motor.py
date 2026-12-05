import math

REFERENCE_HZ = {
    "WANDER": 4.0, "WATCH": 6.0, "CHEER": 6.0, "STARTLE": 6.0,
    "DROWSE": 2.0, "ANGRY": 8.0, "SAD": 6.0, "SETTLE": 3.0,
}
SMOOTH_TAU = 0.3


class MotorTone:
    def __init__(self):
        self.r = {m: 0.0 for m in REFERENCE_HZ}

    def update(self, motor_activity, dt):
        k = 1.0 - math.exp(-dt / SMOOTH_TAU)
        for m, ref in REFERENCE_HZ.items():
            target = 1.0 - math.exp(-max(0.0, motor_activity.get(m, 0.0)) / ref)
            self.r[m] += (target - self.r[m]) * k


    def vigor(self):
        return (1.0 - 0.7 * self.r["DROWSE"]) * (1.0 - 0.6 * self.r["SAD"])

    def drive(self):
        r = self.r
        return min(1.0, r["WANDER"] + 0.5 * r["CHEER"] + 0.35 * r["SETTLE"])

    def speed(self):
        r = self.r
        return (20.0 + 260.0 * r["WANDER"] + 140.0 * r["CHEER"] + 60.0 * r["SETTLE"]) * self.vigor()

    def mobility_speed(self, speed_mult=1.28, min_speed=95.0):
        base = self.speed() * float(speed_mult)
        floor = float(min_speed) * max(0.35, self.vigor())
        return max(floor, base)

    def roam_scale(self):
        return 1.6 - 1.0 * self.drive()

    def hop_chance(self):
        return (0.03 + 0.6 * self.r["CHEER"] + 0.3 * self.r["ANGRY"]) * self.vigor()

    def hop_power(self):
        return 250.0 + 550.0 * self.r["CHEER"] + 200.0 * self.r["ANGRY"]

    def spin_chance(self):
        return 0.4 * self.r["CHEER"]

    def climb_chance(self):
        return (0.03 + 0.5 * self.r["WANDER"]) * (1.0 - self.r["SAD"])

    def startle_power(self):
        return 300.0 + 800.0 * self.r["STARTLE"]

    def shake(self):
        return 3.0 * self.r["ANGRY"]

    def sway(self):
        return 6.0 * self.r["SETTLE"]

    def lid_droop(self):
        return 0.45 * self.r["DROWSE"]

    def watch(self):
        return 0.25 + 0.75 * self.r["WATCH"]

    def hesitation(self):
        return 1.5 * self.r["DROWSE"] * self.r["WANDER"]
