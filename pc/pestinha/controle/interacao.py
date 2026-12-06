from .. import config
from ..log import log
import time
from PySide6.QtWidgets import QMenu
from ..body.pet import cursor_pos
from ..ui.icons import vector_icon
from ..ajustes import (
    INSATISFACAO_NOTEBOOK,
    COOLDOWN_CUTUCADA as POKE_COOLDOWN,
    ESPERA_MEDIDA_CUTUCADA as POKE_PROBE,
    HZ_RESPOSTA_CHEIA as POKE_FULL_HZ,
    RESPOSTA_MINIMA as POKE_MIN_RESPONSE,
)


class InteracaoMixin:
    def on_poke(self):
        if self._congelado():
            return
        now = time.monotonic()
        if now - self.last_poke < POKE_COOLDOWN:
            return
        self.sad.grievance = max(0.0, self.sad.grievance - 0.25)
        self.last_poke = now
        self.conditioning.outcome(now)
        self.senses.poke()
        self.timeline.note_interaction()
        self.drives.stimulate("poke")
        self.drives.touched("poke")
        self.memory.on_interaction()
        if hasattr(self, "sound"):
            self.sound.play("poke")
        if hasattr(self, "record_plus_event"):
            self.record_plus_event("poke")
        if self.asleep:
            self.sleep.wake(startled=True)
        self.poke_probe = (now + POKE_PROBE, self.brain.motor_activity()["CHEER"])

    def poke_reflex(self, delta_hz):
        self.poke_probe = None
        response = max(0.0, min(1.0, delta_hz / POKE_FULL_HZ))
        if self.protest.stage == 3:
            response *= 0.2
        self.last_poke_response = response
        body = self.pet.body
        if response >= POKE_MIN_RESPONSE and body.grounded:
            body.jump(0.0, -(150.0 + 650.0 * response))
        else:
            self.pet_state.blink_until = time.monotonic() + 0.13
            cx, cy = cursor_pos()
            self.behavior.look_at(cx, cy, time.monotonic())
        if self.debugging():
            eff = self.brain.efficacy()["POKE"]
            log(f"[cutucada] resposta da rede {response:.2f} "
                  f"(+{delta_hz:.1f} Hz em CHEER, eficácia POKE {eff:.2f})")

    def on_drag_started(self):
        if self._congelado():
            return
        now = time.monotonic()
        if hasattr(self, "jetpack") and (self.jetpack.flying or self.jetpack.landing):
            self.jetpack.stop(now, self.pet.body, cooldown=2.0)
            self.pet.jetpack_thrust = 0.0
        if hasattr(self, "hide_ctl") and self.hide_ctl.hidden:
            self.hide_ctl.exit_hide(now, int(self.pet.winId()), self.pet.body, hop=False)
        if self.mesa.sentado:
            self.mesa.levantar(now, cooldown_s=45.0)
            self.pet_state.at_desk = False
            self.pet_state.desk_top = None
        self.sad.grievance = max(0.0, self.sad.grievance - 0.1)
        self.conditioning.outcome(now)
        self.senses.set_dragging(True)
        self.timeline.note_interaction()
        self.drives.stimulate("drag")
        self.drives.touched("drag")
        self.memory.on_interaction()
        if self.asleep:
            self.sleep.wake(startled=True)

    def on_thrown(self, speed):
        if self._congelado():
            return
        self.conditioning.outcome(time.monotonic())
        self.senses.thrown(min(1.0, speed / 2000.0))
        self.timeline.note_interaction()
        self.drives.stimulate("throw")
        self.drives.touched("throw")
        self.in_flight = True

    def on_dismissed(self, thing, elapsed):
        if self._congelado():
            return
        self.mischief_ctl.on_dismissed(thing, elapsed, self.prof, time.monotonic())

    def arrancar_notebook(self, now):
        self.mesa.levantar_arrancado(now)
        self.senses.dismissed()
        alvo = self.sad_ctl if self.reacao_notebook == "triste" else self.protest_ctl
        alvo.provoke(INSATISFACAO_NOTEBOOK)
        if self.debugging():
            log(f"[notebook] arrancado: reação {self.reacao_notebook}")

    def show_pet_menu(self, pos):
        menu = QMenu()
        perms = self.perms
        ic_color = "#22a048" if getattr(self, "plus_prefs", {}).get("theme") == "light" else "#63e56f"

        def ic(kind):
            return vector_icon(kind, 18, ic_color)

        def item(text, fn, enabled=True, icon_kind=None):
            act = menu.addAction(ic(icon_kind), text) if icon_kind else menu.addAction(text)
            act.setEnabled(enabled)
            act.triggered.connect(fn)

        item("Cutucar", self.menu_poke, perms["cutucar"], "poke")
        item("Dar carinho", self.menu_caress, perms["carinho"], "caress")
        menu.addSeparator()
        item("Jogar a bolinha perto dele", self.menu_place_ball, perms["bolinha"], "ball")
        item("Guardar a bolinha", self.menu_store_ball, perms["bolinha"] and not self.ball_stored, "ball")
        item("Jogar um Petisco", lambda: self.inventory_ctl.request_take("treat", auto=False, announce=True), True, "treat")
        menu.addSeparator()
        item("Pedir para dormir", self.menu_sleep, not self.asleep, "sleep")
        if self.mesa.sentado:
            item("Sair do notebook (Levantar)", self.menu_levantar_notebook, True, "speed")
        else:
            item("Pedir para trabalhar", self.menu_pedir_trabalho, True, "work")
        item("Abrir Notebook PetOS (Notícias, Clima, Saúde, Terminal)...", lambda: self.open_pet_os("news"), True, "terminal")
        item("Mostrar o notebook" if self.mesa.escondido else "Esconder o notebook",
             self.menu_alternar_notebook, True, "work")
        item("Fazer uma travessura agora", self.menu_mischief, perms["travessuras"], "mischief")
        menu.addSeparator()
        item("Cantinho do castigo", lambda: self.castigo.toggle(self.bounds()), True, "corner")
        item("Painel de protesto", lambda: self.floats.toggle("greve"), True, "protest")
        item("Monitor neural", lambda: self.floats.toggle("neural"), True, "neural")
        menu.addSeparator()
        item(f"Central {config.APP_NOME} v{config.APP_VERSAO}...", lambda: self.open_plus_hub(0), True, "hub")
        item("Notícias em Português (Radar PT-BR)...", lambda: self.open_plus_hub(9), True, "news")
        item("Mochila Autônoma & Loja de Pesticoins...", lambda: self.open_plus_hub(10), True, "backpack")
        item("Diversão, Comédia & Roleta...", lambda: self.open_plus_hub(6), True, "fun")
        item("Super Cérebro v4 & Evolução...", lambda: self.open_plus_hub(7), True, "brain")
        menu.addSeparator()
        jp_lbl = "✓ Tirar Jetpack Voador" if self.has_jetpack() else "Equipar Jetpack Voador"
        item(jp_lbl, lambda: self.toggle_jetpack(), True, "jetpack")
        item("Voar com Jetpack Agora!", lambda: self.trigger_jetpack_flight(auto_equip=True), True, "jetpack")
        sub_mob = menu.addMenu(ic("speed"), f"Mobilidade ({self.behavior.mobility_mode.capitalize()})")
        for mkey, mlabel in (("calmo", "Calmo"), ("ativo", "Ativo (Padrão)"), ("hiperativo", "Hiperativo")):
            mark = "✓ " if self.behavior.mobility_mode == mkey else ""
            act_m = sub_mob.addAction(f"{mark}{mlabel}")
            act_m.triggered.connect(lambda _=False, mk=mkey: self.set_mobility_mode(mk))
        menu.addSeparator()
        item("Olhar minha tela agora!", lambda: self.inspect_screen_now(), True, "vision")
        item("Comentar o que está tocando", lambda: self.comment_current_media(force=True), True, "music")
        hide_lbl = "Voltar para frente das janelas" if self.hide_ctl.hidden else "Esconder atrás da janela (Espiadinha)"
        item(hide_lbl, self.toggle_hide_behind, True, "hide")
        aud_on = bool(perms.get("ouvir_audio", True))
        aud_cnt = int(self.audio_state().get("total_devices", 0))
        aud_lbl = f"{'✓ ' if aud_on else ''}Ouvir áudio do PC ({aud_cnt} saídas)" if aud_cnt else (
            f"{'✓ ' if aud_on else ''}Ouvir áudio de todas as saídas"
        )
        item(aud_lbl, lambda: self.apply_perms({**self.perms, "ouvir_audio": not aud_on}), True, "audio")
        infos = self.monitor_infos()
        if len(infos) > 1:
            cur_idx = self.current_screen_index()
            sub = menu.addMenu(ic("monitor"), f"Monitores ({len(infos)} telas · na Tela {cur_idx + 1})")
            act_next = sub.addAction(ic("monitor"), "Ir andando para a próxima tela")
            act_next.triggered.connect(lambda: self.cycle_screen(instant=False))
            act_mouse = sub.addAction(ic("cursor"), "Chamar para a tela do mouse")
            act_mouse.triggered.connect(lambda: self.summon_to_cursor_screen(instant=False))
            sub.addSeparator()
            for info in infos:
                idx = info["index"]
                mark = "✓ " if idx == cur_idx else ""
                a_walk = sub.addAction(ic("speed"), f"{mark}Andar → {info['label']}")
                a_walk.triggered.connect(lambda _=False, i=idx: self.send_to_screen(i, instant=False))
                a_port = sub.addAction(ic("portal"), f"{mark}Portal → {info['label']}")
                a_port.triggered.connect(lambda _=False, i=idx: self.send_to_screen(i, instant=True))
        menu.addSeparator()
        item("Show de Dança & Karaokê", self.trigger_dance, True, "dance")
        item("Modo Ninja / Espiar Borda", self.trigger_ninja, True, "ninja")
        item("Fingir de Morto (Drama)", self.trigger_drama, True, "drama")
        item("Perseguir Cursor", self.trigger_cursor_chase, True, "cursor")
        item("Girar Roleta da Zueira", self.trigger_roulette, True, "roulette")
        menu.addSeparator()
        item("Jogar Caça-Bugs Transparente", self.open_bughunt, True, "bughunt")
        item("Jogar Estilingue Transparente", self.open_slingshot, True, "slingshot")
        item("Jogar Quebra-blocos Transparente", self.open_brick_game, True, "arcade")
        item("Modo Descanso / Tela Bloqueada", self.open_standby, True, "lock")
        duo_label = f"Desligar Modo Duo ({self.duo.buddy_name})" if self.duo.active else "Ativar Modo Duo (2 Pets)"
        item(duo_label, lambda: self.toggle_duo(), True, "duo")
        item("Conversar no Chat IA...", lambda: self.open_plus_hub(4), True, "chat")
        item("Pet Studio (Criar personagem)...", lambda: self.open_plus_hub(2), True, "studio")
        item("Teletransporte Wi-Fi / Backup v2...", lambda: self.open_plus_hub(5), True, "portal")
        item("Configurações...", self.open_settings, True, "settings")
        menu.addSeparator()
        item("Esconder (volta pela bandeja)", self.toggle_hidden, True, "hide")
        item("Fechar", self.menu_close, True, "close")
        menu.exec(pos)
        if hasattr(self, "ensure_overlays_on_top"):
            self.ensure_overlays_on_top(force=True)

    def menu_poke(self):
        self.last_poke = 0.0
        self.on_poke()

    def menu_caress(self):
        if self._congelado():
            return
        self.pet_state.mark_caress()
        self.drives.touched("caress")
        self.memory.on_interaction()
        self.timeline.note_interaction()
        self.pet.emit_particles("hearts", 6)
        if hasattr(self, "sound"):
            self.sound.play("caress")
        if hasattr(self, "record_plus_event"):
            self.record_plus_event("caress")

    def menu_place_ball(self):
        self.ball_stored = False
        if self.mesa.sentado:
            self.menu_levantar_notebook(cooldown_s=35.0)
        l, _t, r, b = self.current_screen_bounds()
        tx = self.pet.body.x + 130
        if tx > r - 40:
            tx = self.pet.body.x - 130
        self.ball.body.x = min(r - 40, max(l + 40, tx))
        self.ball.body.y = b - 40
        self.ball.body.vx = self.ball.body.vy = 0.0
        if hasattr(self, "inventory"):
            self.inventory.set_out("ball", True, auto=False)
        if hasattr(self, "inventory_ctl"):
            self.inventory_ctl.note_ball_activity()
        self.update_visibility()

    def menu_store_ball(self):
        self.ball_stored = True
        if hasattr(self, "inventory"):
            self.inventory.set_out("ball", False, auto=False)
        self.update_visibility()

    def menu_sleep(self):
        if self._congelado():
            return
        self.drives.energy = min(self.drives.energy, 0.1)

    def menu_mischief(self):
        self.mischief_ctl.pedir(time.monotonic())

    def menu_alternar_notebook(self):
        self.mesa.alternar_notebook()
        if hasattr(self, "inventory"):
            self.inventory.set_out("notebook", not self.mesa.escondido, auto=False)
        self.pet_state.at_desk = self.mesa.sentado
        if not self.mesa.sentado:
            self.pet_state.desk_top = None

    def menu_pedir_trabalho(self):
        self.mesa.pedir(time.monotonic())

    def menu_levantar_notebook(self, cooldown_s: float = 60.0):
        now = time.monotonic()
        estava = self.mesa.levantar(now, cooldown_s=cooldown_s)
        self.pet_state.at_desk = False
        self.pet_state.desk_top = None
        if estava:
            self.pet.body.jump(-140.0 if self.pet.body.x > self.current_screen_bounds()[0] + 200 else 140.0, -280.0)
            self.behavior.next_roam = now + 0.4
