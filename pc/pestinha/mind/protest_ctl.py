from ..log import log
import math
import time

from ..ajustes import TEMPO_CARTAZ_FIM as END_SIGN_SECONDS
from ..ajustes import INSATISFACAO_MAXIMA
from ..core.protesto import STAGE_NAMES
from ..core.screens import clamp_point_to_screen, screen_for_point
from ..world.cartazes import FlagThing, criar_cartaz


class ProtestController:
    def __init__(self, protest, body, behavior, senses, drives, state, debug):
        self.protest = protest
        self.body = body
        self.behavior = behavior
        self.senses = senses
        self.drives = drives
        self.state = state
        self.debug = debug
        self.visivel = True

    @property
    def stage(self):
        return self.protest.stage

    def sign_windows(self):
        return [self.protest.sign] if self.protest.sign is not None else []


    def tick(self, dt, tone, prof, caressing, now, lonely=0.0):
        if self.protest.kind == "tristeza":
            lonely_excess = max(0.0, float(lonely) - 0.35) / 0.65
            rate = tone.r["SAD"] + 0.25 * lonely_excess
            prof = dict(prof, grievance_up=prof["sad_up"], grievance_down=prof["sad_down"],
                        stage_up=prof["sad_stage_up"])
        else:
            rate = tone.r["ANGRY"] + 0.5 * tone.r["SAD"]
        return self.protest.update(dt, rate, prof, caressing, now)

    def provoke(self, amount):
        self.protest.grievance = min(INSATISFACAO_MAXIMA, self.protest.grievance + amount)

    def on_stage(self, old, new):
        self.drop_sign()
        now = time.monotonic()
        if new == 0:
            by_caress = now - self.protest.last_caress < 5.0
            self.protest.end_until = now + END_SIGN_SECONDS
            self.show(criar_cartaz(self.protest.escolher_cartaz(fim_por_carinho=by_caress)))
        else:
            self.protest.respawn_at = now
            self.behavior.drop_carried()
        if self.debug():
            extra = f" (revolução nº {self.protest.revolutions})" if new == 4 else ""
            log(f"[protesto] {STAGE_NAMES[old]} -> {STAGE_NAMES[new]}{extra}  "
                  f"insatisfação {self.protest.grievance:.2f}")

    def on_sign_clicked(self, sign):
        if sign is not self.protest.sign:
            return
        self.drop_sign()
        if self.protest.stage == 0 or self.protest.kind == "tristeza":
            return
        self.protest.repressed()
        self.senses.dismissed()
        self.drives.touched("dismiss")
        self.protest.respawn_at = time.monotonic() + 3.0
        if self.debug():
            log(f"[protesto] cartaz arrancado! insatisfação {self.protest.grievance:.2f}")


    def show(self, sign):
        sign.clicked.connect(self.on_sign_clicked)
        self.protest.sign = sign
        self.carry(time.monotonic(), asleep=False)
        sign.setVisible(self.visivel)

    def drop_sign(self):
        sign = self.protest.sign
        self.protest.sign = None
        if sign is not None:
            sign.close()
            sign.deleteLater()

    def carry(self, now, asleep, screens=None):
        pr = self.protest
        if pr.sign is None and pr.stage and pr.respawn_at and now >= pr.respawn_at and not asleep:
            pr.respawn_at = None
            self.show(criar_cartaz(pr.escolher_cartaz()))
        if pr.stage == 0 and pr.sign is not None and now > pr.end_until:
            self.drop_sign()
            return
        sign = pr.sign
        if sign is None:
            return
        if asleep:
            self.drop_sign()
            pr.respawn_at = now
            return
        body = self.body
        _ex, ey = body.extents()
        top = body.y - ey
        if isinstance(sign, FlagThing):
            sx, sy = body.x + 30 - 10 + sign.width() / 2, top + 24 - sign.height() / 2
        else:
            sign.tilt = 7.0 * math.sin(now * 6.0) if pr.stage == 2 else 0.0
            sx, sy = body.x, top + 8 - sign.height() / 2
        if screens:
            rect = screen_for_point(body.x, body.y, screens)
            sx, sy = clamp_point_to_screen(sx, sy, sign.width() / 2.0 + 6.0, sign.height() / 2.0 + 6.0, rect)
        sign.place(sx, sy)
        sign.update()

    def set_visible(self, visible, asleep):
        self.visivel = visible and not asleep
        if self.protest.sign is not None:
            self.protest.sign.setVisible(self.visivel)

    def save(self):
        self.protest.save()
