from ..log import log
import random
from collections import deque

VALIDADE_PEDIDO_S = 10.0

from ..core.emotion import PRIORITY
from ..core.screens import screen_for_point
from ..ajustes import (DISPENSA_RAPIDA as QUICK_DISMISS, PENALIDADE_DISPENSA as PENALTY_SECONDS,
                       GANHO_TRAVESSURA)


class MischiefController:
    def __init__(self, engine, memory, drives, senses, behavior, emotion, debug):
        self.engine = engine
        self.memory = memory
        self.drives = drives
        self.senses = senses
        self.behavior = behavior
        self.emotion = emotion
        self.debug = debug
        self.dismiss_times = deque()
        self.postit_weight = 0.5
        self.penalty_until = 0.0
        self.pedido_forcado = False
        self.forcado_ate = 0.0

    def pedir(self, now):
        self.pedido_forcado = True
        self.forcado_ate = now + VALIDADE_PEDIDO_S

    def penalty_active(self, now):
        return now < self.penalty_until

    def maybe_act(self, now, dt, bounds, cursor, body, *, motores, activity, emotion, perms, prof,
                  fullscreen, asleep, protest_stage, working=False, screens=None):
        if self.pedido_forcado and now > self.forcado_ate:
            self.pedido_forcado = False
        if not self.pedido_forcado and random.random() >= motores.get("TRAVESSURA", 0.0) * GANHO_TRAVESSURA * dt:
            return None
        if body.held or not body.grounded or self.behavior.mission:
            return None
        if asleep or protest_stage == 3 or not self.engine.allowed(perms, prof, fullscreen):
            return None

        ctx = self.memory.context(activity, emotion)
        options = self.engine.available(emotion, perms, working=working)
        if self.postit_weight <= 0:
            options = [o for o in options if not o.startswith("bilhete")]
        if protest_stage == 4:
            if "meme" not in options:
                return None
            action = "meme"
        else:
            action = self.memory.choose(ctx, options, prof["explore"])
        if action is None or action not in options:
            return None
        self.pedido_forcado = False
        boost = 1.8 if emotion == "feliz" else 1.0
        if self.postit_weight > 0 and random.random() < 0.5 * self.postit_weight * boost:
            for cand in (("bilhete_canto", "bilhete") if emotion == "bravo" else ("bilhete",)):
                if cand in options:
                    action = cand
                    break
        if self.debug() and self.memory.last_choice:
            log(f"[escolha] {ctx} -> {action} ({self.memory.last_choice[2]})")

        plan = self.engine.plan(action, emotion)
        thing = plan[1] if plan else None
        if plan and plan[0] == "corner":
            corner_bounds = screen_for_point(cursor[0], cursor[1], screens) if (screens and len(screens) > 1) else bounds
            if not self.engine.show_in_corner(thing, corner_bounds, cursor):
                return None
        elif plan:
            self.behavior.start_mission(plan, bounds, cursor, now, screens=screens)
        elif action != "nada":
            return None
        self.memory.start(ctx, action, thing)
        if action != "nada":
            self.drives.stimulate("mischief")
        return action

    def on_dismissed(self, thing, elapsed, prof, now):
        self.senses.dismissed()
        self.drives.touched("dismiss")
        self.memory.on_dismiss(thing, elapsed, prof["dismiss_patience"])
        self.penalty_until = now + PENALTY_SECONDS
        self.dismiss_times.append(now)
        while self.dismiss_times and now - self.dismiss_times[0] > prof["drama_window"]:
            self.dismiss_times.popleft()
        quick = elapsed < QUICK_DISMISS
        if len(self.dismiss_times) >= prof["drama_count"] or (quick and len(self.dismiss_times) >= 2):
            self.emotion.force("dramatico", 4.0, now, PRIORITY["dramatico"], reason="Várias travessuras dispensadas seguidas")
            self.dismiss_times.clear()

    def clear(self):
        self.behavior.drop_carried()
        self.memory.drop_open_things()
        self.engine.clear()
