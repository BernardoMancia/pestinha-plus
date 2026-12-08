from __future__ import annotations

import math
import random
import time

from ..core.inventory import ITEM_CATALOG, LASER_MAX_SESSION_S
from ..core.pet_computer import compose_melody
from ..core.physics import wrap_angle


class InventoryController:
    def __init__(self, app_ref):
        self.app = app_ref
        self.mission: dict | None = None
        self._last_ball_touch = time.monotonic()
        self._last_notebook_touch = time.monotonic()
        self._last_decide = time.monotonic()
        self._last_laser_reward = 0.0
        self._laser_active_since = 0.0
        self._laser_catches = 0
        self._laser_pause_until = 0.0
        self._treat_spawned_at = 0.0
        self._recent_auto_take: tuple[float, str] | None = None

    def sync_initial_visibility(self):
        app = self.app
        inv = app.inventory
        app.ball_stored = not inv.is_out("ball")
        if inv.is_out("notebook"):
            app.mesa.escondido = False
        else:
            app.mesa.escondido = True
        if inv.is_out("jetpack") and not app.has_jetpack():
            app.toggle_jetpack(True)
        if inv.is_out("laser") and not inv.is_locked("laser"):
            inv.set_out("laser", False, auto=True)
            app.laser_toy.hide()
            inv.save()
        elif not inv.is_out("laser"):
            app.laser_toy.hide()
        if not inv.is_out("music_box"):
            app.music_box_toy.hide()
        app.treat_toy.hide()

    def note_ball_activity(self, now: float | None = None):
        self._last_ball_touch = time.monotonic() if now is None else now

    def note_notebook_activity(self, now: float | None = None):
        self._last_notebook_touch = time.monotonic() if now is None else now

    def request_take(self, item_id: str, *, auto: bool = False, announce: bool = True) -> tuple[bool, str]:
        app = self.app
        inv = app.inventory
        if item_id not in ITEM_CATALOG:
            return False, f"Item desconhecido: {item_id}"
        if not inv.is_owned(item_id):
            return False, f"'{ITEM_CATALOG[item_id]['nome']}' ainda não foi desbloqueado na Loja."
        if auto and inv.is_locked(item_id):
            return False, f"'{ITEM_CATALOG[item_id]['nome']}' está travado pelo usuário."
        now = time.monotonic()
        l, _t, r, b = app.current_screen_bounds()
        px, py = app.pet.body.x, app.pet.body.y
        nx = min(r - 60.0, max(l + 60.0, px + (110.0 if px < (l + r) * 0.5 else -110.0)))

        if item_id == "ball":
            app.ball_stored = False
            app.ball.body.x = nx
            app.ball.body.y = b - 44.0
            app.ball.body.vx = random.uniform(-90.0, 90.0)
            app.ball.body.vy = -180.0
            app.ball.body.grounded = False
            inv.set_out("ball", True, auto=auto)
            self._last_ball_touch = now
            app.update_visibility()
            msg = "Peguei minha bolinha da mochila! Bora brincar!"
        elif item_id == "notebook":
            if app.mesa.escondido:
                app.mesa.alternar_notebook()
            inv.set_out("notebook", True, auto=auto)
            self._last_notebook_touch = now
            app.update_visibility()
            msg = "Tirei meu notebook PetOS da mochila!"
        elif item_id == "jetpack":
            if not app.has_jetpack():
                app.toggle_jetpack(True)
            inv.set_out("jetpack", True, auto=auto)
            msg = "Jetpack tirado da mochila e pronto pra voar!"
        elif item_id == "laser":
            if app.mesa.sentado:
                app.menu_levantar_notebook(cooldown_s=35.0)
            app.laser_toy.spawn_at(nx, max(b - 130.0, py - 20.0))
            self._laser_active_since = now
            self._laser_catches = 0
            self._laser_pause_until = 0.0
            inv.set_out("laser", True, auto=auto)
            msg = "Liguei o Ponteiro Laser! Vou caçar esse pontinho!"
        elif item_id == "music_box":
            app.music_box_toy.spawn_at(nx, b - 34.0)
            inv.set_out("music_box", True, auto=auto)
            self.play_music_box()
            msg = "Tirei minha Caixa de Música chiptune da mochila!"
        elif item_id == "treat":
            if not app.shop.consume_treat():
                return False, "Sem petiscos no estoque! Compre mais na Loja de Pesticoins."
            if app.mesa.sentado:
                app.menu_levantar_notebook(cooldown_s=35.0)
            app.treat_toy.throw_near(nx, max(b - 150.0, py - 40.0), vx=(nx - px) * 0.8, vy=-220.0)
            self._treat_spawned_at = now
            inv.set_out("treat", True, auto=auto)
            msg = "Oba, petisco! Vou correndo pegar!"
        else:
            return False, "Item não suportado."

        if auto and item_id in ITEM_CATALOG:
            self._recent_auto_take = (now, item_id)
        app.sound.play("pickup")
        app.pet.emit_particles("stars" if app.pet.star_fx_enabled else "hearts", 6)
        app.record_plus_event("item_managed", detail=f"Pegou {ITEM_CATALOG[item_id]['nome']}")
        app.save_plus_state()
        if announce:
            app.say(msg, icon="🎒", duration=4.0)
        return True, msg

    def request_stow(self, item_id: str, *, auto: bool = False, walk_first: bool = True, announce: bool = True) -> tuple[bool, str]:
        app = self.app
        inv = app.inventory
        if item_id == "notes":
            if not app.mischief.things:
                return False, "Não há bilhetes ou memes soltos para recolher."
            if walk_first:
                t = app.mischief.things[0]
                self.mission = {
                    "action": "tidy_notes",
                    "item": "notes",
                    "target_x": float(t.x),
                    "target_y": float(t.y),
                    "auto": auto,
                    "announce": announce,
                    "deadline": time.monotonic() + 7.0,
                }
                return True, "Indo recolher meus bilhetes soltos..."
            app.clear_things()
            app.sound.play("stow")
            app.record_plus_event("item_managed", detail="Recolheu bilhetes e memes")
            if announce:
                app.say("Recolhi minha bagunça! Tudo organizadinho!", icon="🧹", duration=3.8)
            return True, "Bagunça recolhida!"

        if item_id not in ITEM_CATALOG:
            return False, f"Item desconhecido: {item_id}"
        if auto and inv.is_locked(item_id):
            return False, f"'{ITEM_CATALOG[item_id]['nome']}' está travado pelo usuário."
        if not auto and self._recent_auto_take is not None:
            t_take, taken_id = self._recent_auto_take
            if taken_id == item_id and (time.monotonic() - t_take) <= 45.0:
                if hasattr(app, "cognitive") and hasattr(app.cognitive, "record_contextual_feedback"):
                    app.cognitive.record_contextual_feedback("backpack_item", item_id, -0.75)
                self._recent_auto_take = None
        if item_id == "jetpack":
            if app.has_jetpack():
                app.toggle_jetpack(False)
            inv.set_out("jetpack", False, auto=auto)
            app.sound.play("stow")
            app.record_plus_event("item_managed", detail="Guardou Jetpack")
            app.save_plus_state()
            return True, "Jetpack guardado na mochila!"

        target = self._item_coords(item_id)
        if walk_first and target is not None and not app.asleep and not app.castigo.dentro:
            self.mission = {
                "action": "stow",
                "item": item_id,
                "target_x": target[0],
                "target_y": target[1],
                "auto": auto,
                "announce": announce,
                "deadline": time.monotonic() + 7.0,
            }
            return True, f"Indo buscar {ITEM_CATALOG[item_id]['nome']} para guardar na mochila..."
        return self._finish_stow(item_id, auto=auto, announce=announce)

    def _item_coords(self, item_id: str) -> tuple[float, float] | None:
        app = self.app
        if item_id == "ball" and app.ball.isVisible():
            return (float(app.ball.body.x), float(app.ball.body.y))
        if item_id == "notebook" and app.mesa.caderno.isVisible():
            c = app.mesa.caderno
            return (float(c.x() + c.width() / 2.0), float(c.y() + c.height() / 2.0))
        if item_id == "laser" and app.laser_toy.isVisible():
            return (float(app.laser_toy.x_pos), float(app.laser_toy.y_pos))
        if item_id == "music_box" and app.music_box_toy.isVisible():
            return (float(app.music_box_toy.x_pos), float(app.music_box_toy.y_pos))
        if item_id == "treat" and app.treat_toy.isVisible():
            return (float(app.treat_toy.body.x), float(app.treat_toy.body.y))
        return None

    def _finish_stow(self, item_id: str, *, auto: bool, announce: bool) -> tuple[bool, str]:
        app = self.app
        inv = app.inventory
        if item_id == "ball":
            app.ball_stored = True
            inv.set_out("ball", False, auto=auto)
            app.update_visibility()
            msg = "Guardei minha bolinha na mochila!"
        elif item_id == "notebook":
            if not app.mesa.escondido:
                app.mesa.alternar_notebook()
                app.pet_state.at_desk = False
                app.pet_state.desk_top = None
            inv.set_out("notebook", False, auto=auto)
            app.update_visibility()
            msg = "Guardei meu notebook PetOS na mochila!"
        elif item_id == "laser":
            app.laser_toy.hide()
            self._laser_active_since = 0.0
            self._laser_catches = 0
            self._laser_pause_until = 0.0
            inv.set_out("laser", False, auto=auto)
            msg = "Ufa, já cacei bastante! Desliguei e guardei o Ponteiro Laser!" if auto else "Desliguei e guardei o Ponteiro Laser!"
        elif item_id == "music_box":
            app.music_box_toy.hide()
            inv.set_out("music_box", False, auto=auto)
            msg = "Guardei a Caixa de Música na mochila!"
        elif item_id == "treat":
            app.treat_toy.hide()
            inv.set_out("treat", False, auto=auto)
            msg = "Guardei o petisco!"
        else:
            return False, "Item não suportado."
        app.sound.play("stow")
        app.pet.emit_particles("stars" if app.pet.star_fx_enabled else "smoke", 7)
        app.record_plus_event("item_managed", detail=f"Guardou {ITEM_CATALOG[item_id]['nome']}")
        app.save_plus_state()
        if announce:
            app.say(msg, icon="🎒", duration=3.8)
        return True, msg

    def play_music_box(self) -> dict:
        app = self.app
        mel = compose_melody(mood=app.pet_state.emotion)
        app.music_box_toy.mark_playing(2.8)
        app.sound.play_notes(mel["notes"])
        app.pet.emit_particles("notes", 6)
        app.pet.start_dance(2.8)
        return mel

    def tick_frame(self, dt: float, now: float, bounds: tuple[float, float, float, float], screens: list):
        app = self.app
        body = app.pet.body
        if app.ball.isVisible() and (app.ball.dragging or abs(app.ball.body.vx) > 20.0 or abs(app.ball.body.vy) > 20.0):
            self._last_ball_touch = now
        if app.mesa.sentado:
            self._last_notebook_touch = now

        if app.laser_toy.isVisible():
            if self._laser_active_since <= 0.0:
                self._laser_active_since = now
            if app.laser_toy._dragging:
                self._laser_active_since = now
            caught = app.laser_toy.step(dt, now, bounds, (body.x, body.y))
            laser_elapsed = now - max(self._laser_active_since, app.laser_toy.last_interaction)
            if not app.laser_toy._dragging and not app.inventory.is_locked("laser") and (
                laser_elapsed >= LASER_MAX_SESSION_S or self._laser_catches >= 5
            ):
                self._finish_stow("laser", auto=True, announce=True)
            elif not body.held and not app.asleep and not app.castigo.dentro and not app.mesa.sentado and self.mission is None:
                if caught and now - self._last_laser_reward >= 1.8:
                    self._last_laser_reward = now
                    self._laser_catches += 1
                    self._laser_pause_until = now + 0.85
                    app.record_plus_event("laser_chase", detail="Caçou o ponto laser")
                    app.drives.stimulate("play", 0.5)
                    app.drives.touched("play", 0.4)
                    app.pet.emit_particles("stars", 4)
                    if not app.laser_toy._dragging and not app.inventory.is_locked("laser") and self._laser_catches >= 5:
                        self._finish_stow("laser", auto=True, announce=True)
                elif now >= self._laser_pause_until:
                    locked_rest = app.inventory.is_locked("laser") and not app.laser_toy._dragging and ((now - self._laser_active_since) % 26.0) >= 18.0
                    if not locked_rest:
                        if body.grounded and not body.upright():
                            body.jump(0.0, -480.0, -wrap_angle(body.angle) * 2.0)
                        else:
                            dx = app.laser_toy.x_pos - body.x
                            dy = app.laser_toy.y_pos - body.y
                            dist = math.hypot(dx, dy)
                            if dist > 28.0:
                                body.vx += (dx / dist) * 760.0 * dt
                                body.vx = max(-390.0, min(390.0, body.vx))
                                if dy < -55.0 and body.grounded:
                                    body.jump(0.0, -320.0)

        if app.music_box_toy.isVisible():
            app.music_box_toy.step(now)

        if app.treat_toy.isVisible():
            app.treat_toy.step(dt, bounds, screens=screens)
            if self._treat_spawned_at > 0.0 and (now - self._treat_spawned_at) > 12.0:
                app.treat_toy.hide()
                app.inventory.set_out("treat", False, auto=True)
                app.care.act("snack")
                app.drives.touched("snack")
                app.drives.stimulate("snack")
                if hasattr(app, "sad"):
                    app.sad.relieve(0.20)
                app.sound.play("care")
                app.pet.emit_particles("hearts", 8)
                app.record_plus_event("treat_caught", detail="Comeu petisco")
                app.say("Nhac! Consegui pegar o petisco! +5 Pesticoins!", icon="🍪", duration=4.0)
            elif not body.held and not app.asleep and not app.castigo.dentro:
                if body.grounded and not body.upright():
                    body.jump(0.0, -480.0, -wrap_angle(body.angle) * 2.0)
                else:
                    dx = app.treat_toy.body.x - body.x
                    dy = app.treat_toy.body.y - body.y
                    dist = math.hypot(dx, dy)
                    if dist < 56.0:
                        app.treat_toy.hide()
                        app.inventory.set_out("treat", False, auto=True)
                        app.care.act("snack")
                        app.drives.touched("snack")
                        app.drives.stimulate("snack")
                        if hasattr(app, "sad"):
                            app.sad.relieve(0.25)
                        if hasattr(app, "emotion"):
                            app.emotion.force("feliz", 2.4, now, priority=22, reason="Pegou e comeu um petisco delicioso")
                        app.sound.play("care")
                        app.pet.emit_particles("hearts", 10)
                        if hasattr(app.pet, "trigger_anim"):
                            app.pet.trigger_anim("joy_bounce", 1.2)
                        app.record_plus_event("treat_caught", detail="Pegou petisco arremessado")
                        app.say("Nhac! Que petisco delicioso! +5 Pesticoins!", icon="🍪", duration=4.0)
                    else:
                        body.vx += (dx / max(1.0, dist)) * 820.0 * dt
                        body.vx = max(-420.0, min(420.0, body.vx))
                        if dy < -48.0 and body.grounded:
                            body.jump(0.0, -330.0)

        if self.mission is not None:
            m = self.mission
            item_id = m["item"]
            live = self._item_coords(item_id) if m["action"] == "stow" else (
                (float(app.mischief.things[0].x), float(app.mischief.things[0].y)) if app.mischief.things else None
            )
            if live is not None:
                m["target_x"], m["target_y"] = live
            dx = m["target_x"] - body.x
            dy = m["target_y"] - body.y
            dist = math.hypot(dx, dy)
            if dist <= 88.0 or now >= m["deadline"]:
                self.mission = None
                if m["action"] == "tidy_notes":
                    app.clear_things()
                    app.sound.play("stow")
                    app.pet.emit_particles("stars", 6)
                    app.record_plus_event("item_managed", detail="Recolheu bilhetes soltos")
                    if m.get("announce", True):
                        app.say("Recolhi meus bilhetes e deixei a tela limpinha!", icon="🧹", duration=3.8)
                else:
                    self._finish_stow(item_id, auto=bool(m.get("auto")), announce=bool(m.get("announce", True)))
            elif not body.held and not app.castigo.dentro:
                if body.grounded and not body.upright():
                    body.jump(0.0, -480.0, -wrap_angle(body.angle) * 2.0)
                else:
                    step_dir = 1.0 if dx >= 0 else -1.0
                    body.vx += step_dir * 720.0 * dt
                    body.vx = max(-360.0, min(360.0, body.vx))
                    if dy < -60.0 and body.grounded:
                        body.jump(step_dir * 120.0, -340.0)
            return

        if now - self._last_decide >= 6.0:
            self._last_decide = now
            self._maybe_autonomy(now)

    def _maybe_autonomy(self, now: float):
        app = self.app
        autonomy_lvl = str(app.plus_prefs.get("autonomy_level", "full"))
        if not app.perms.get("mochila_autonoma", True) or autonomy_lvl == "manual" or app.castigo.dentro or app.fullscreen:
            return
        act = app.inventory.decide_action(
            now,
            emotion=app.pet_state.emotion,
            energy=app.drives.energy,
            hunger=app.care.hunger,
            treats_stock=app.shop.treats_stock,
            audio_groove=float(app._audio_state.get("groove", 0.0)),
            asleep=app.asleep,
            at_desk=app.mesa.sentado,
            focus_active=bool(getattr(app, "focus_timer", None) and app.focus_timer.running),
            ball_idle_s=max(0.0, now - self._last_ball_touch) if app.ball.isVisible() else 0.0,
            notebook_idle_s=max(0.0, now - self._last_notebook_touch) if app.mesa.caderno.isVisible() else 0.0,
            music_box_idle_s=max(0.0, now - app.music_box_toy.last_interaction) if app.music_box_toy.isVisible() else 0.0,
            laser_idle_s=max(0.0, now - app.laser_toy.last_interaction) if app.laser_toy.isVisible() else 0.0,
            mischief_count=len(app.mischief.things),
            notebook_task_pending=bool(getattr(app, "pet_computer_svc", None) and app.pet_computer_svc.pending_notebook_task),
            jetpack_equipped=app.has_jetpack(),
            autonomy_level=autonomy_lvl,
            cognitive=app.cognitive,
            allow_autonomy=True,
        )
        if not act:
            return
        if act["action"] == "take":
            ok, _msg = self.request_take(act["item"], auto=True, announce=True)
            if ok and act["item"] == "jetpack" and hasattr(app, "trigger_jetpack_flight"):
                app.trigger_jetpack_flight(auto_equip=True)
        elif act["action"] == "stow":
            self.request_stow(act["item"], auto=True, walk_first=True, announce=True)
        elif act["action"] == "tidy_notes":
            self.request_stow("notes", auto=True, walk_first=True, announce=True)
