from ..log import log
import time
from PySide6.QtWidgets import QInputDialog, QMenu
from ..core.autonomy import AUTONOMY_LABELS, AUTONOMY_LEVELS, normalize_autonomy_level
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

        def add(target_menu, text, fn, enabled=True, icon_kind=None):
            act = target_menu.addAction(ic(icon_kind), text) if icon_kind else target_menu.addAction(text)
            act.setEnabled(enabled)
            act.triggered.connect(fn)

        add(menu, "Dar carinho", self.menu_caress, perms["carinho"], "caress")
        add(menu, "Dar Petisco", lambda: self.inventory_ctl.request_take("treat", auto=False, announce=True), True, "treat")
        if hasattr(self, "laser_toy") and self.laser_toy.isVisible():
            add(menu, "Desligar / Guardar Ponteiro Laser", lambda: self.inventory_ctl.request_stow("laser", auto=False, walk_first=False, announce=True), True, "laser")
        add(menu, "Conversar (Chat IA)...", lambda: self.open_plus_hub(4), True, "chat")
        add(menu, "Abrir Notebook PetOS...", lambda: self.open_pet_os("news"), True, "terminal")
        menu.addSeparator()

        sub_play = menu.addMenu(ic("fun"), "Brincar, Enquetes & Animações")
        add(sub_play, "Criar Enquete / Desafio na Tela!", lambda: self.show_interactive_card(), True, "chat")
        sub_play.addSeparator()
        add(sub_play, "Jogar bolinha perto dele", self.menu_place_ball, perms["bolinha"], "ball")
        add(sub_play, "Guardar bolinha", self.menu_store_ball, perms["bolinha"] and not self.ball_stored, "ball")
        add(sub_play, "Cutucar", self.menu_poke, perms["cutucar"], "poke")
        jp_lbl = "✓ Tirar Jetpack Voador" if self.has_jetpack() else "Equipar Jetpack Voador"
        add(sub_play, jp_lbl, lambda: self.toggle_jetpack(launch=True), True, "jetpack")
        add(sub_play, "Voar com Jetpack Agora!", lambda: self.trigger_jetpack_flight(auto_equip=True), True, "jetpack")
        sub_play.addSeparator()
        add(sub_play, "Comemorar (Backflip 360°)", lambda: self.trigger_living_anim("celebrate", 1.6), True, "fun")
        add(sub_play, "Acenar Oi", lambda: self.trigger_living_anim("wave_hello", 2.0), True, "caress")
        add(sub_play, "Espreguiçar & Bocejar", lambda: self.trigger_living_anim("stretch_yawn", 2.2), True, "sleep")
        add(sub_play, "Cabecinha Curiosa", lambda: self.trigger_living_anim("curious_tilt", 2.0), True, "vision")
        add(sub_play, "Show de Dança & Karaokê", self.trigger_dance, True, "dance")
        add(sub_play, "Modo Ninja", self.trigger_ninja, True, "ninja")
        add(sub_play, "Fingir de Morto (Drama)", self.trigger_drama, True, "drama")
        add(sub_play, "Perseguir Cursor", self.trigger_cursor_chase, True, "cursor")
        add(sub_play, "Girar Roleta da Zueira", self.trigger_roulette, True, "roulette")
        sub_games = sub_play.addMenu(ic("arcade"), "Mini-Games Transparentes")
        add(sub_games, "Caça-Bugs", self.open_bughunt, True, "bughunt")
        add(sub_games, "Estilingue", self.open_slingshot, True, "slingshot")
        add(sub_games, "Quebra-blocos", self.open_brick_game, True, "arcade")

        sub_auto = menu.addMenu(ic("brain"), "Autonomia & Rotina")
        cur_lvl = normalize_autonomy_level(self.plus_prefs.get("autonomy_level", "full"))
        for lvl in AUTONOMY_LEVELS:
            mark = "✓ " if cur_lvl == lvl else ""
            add(sub_auto, f"{mark}{AUTONOMY_LABELS[lvl]}", lambda _=False, lv=lvl: self.set_autonomy_level(lv), True)
        sub_auto.addSeparator()
        if self.mesa.sentado:
            add(sub_auto, "Sair do notebook (Levantar)", self.menu_levantar_notebook, True, "speed")
        else:
            add(sub_auto, "Pedir para trabalhar", self.menu_pedir_trabalho, True, "work")
        add(sub_auto, "Mostrar notebook" if self.mesa.escondido else "Esconder notebook", self.menu_alternar_notebook, True, "work")
        add(sub_auto, "Pedir para dormir", self.menu_sleep, not self.asleep, "sleep")
        add(sub_auto, "Olhar minha tela agora!", lambda: self.inspect_screen_now(), True, "vision")
        add(sub_auto, "Comentar o que está tocando", lambda: self.comment_current_media(force=True), True, "music")
        add(sub_auto, "Fazer uma travessura agora", self.menu_mischief, perms["travessuras"], "mischief")
        add(sub_auto, "Cantinho do castigo", lambda: self.castigo.toggle(self.bounds()), True, "corner")

        sub_pos = menu.addMenu(ic("monitor"), "Tela, Posição & Duo")
        add(sub_pos, "Trazer para frente das telas", self.bring_to_front, True, "shield")
        hide_lbl = "Voltar para frente das janelas" if self.hide_ctl.hidden else "Esconder atrás da janela (Espiadinha)"
        add(sub_pos, hide_lbl, self.toggle_hide_behind, True, "hide")
        sub_mob = sub_pos.addMenu(ic("speed"), f"Mobilidade ({self.behavior.mobility_mode.capitalize()})")
        for mkey, mlabel in (("calmo", "Calmo"), ("ativo", "Ativo (Padrão)"), ("hiperativo", "Hiperativo")):
            mark = "✓ " if self.behavior.mobility_mode == mkey else ""
            add(sub_mob, f"{mark}{mlabel}", lambda _=False, mk=mkey: self.set_mobility_mode(mk), True)
        infos = self.monitor_infos()
        if len(infos) > 1:
            cur_idx = self.current_screen_index()
            sub_m = sub_pos.addMenu(ic("monitor"), f"Monitores ({len(infos)} telas · Tela {cur_idx + 1})")
            add(sub_m, "Ir andando para a próxima tela", lambda: self.cycle_screen(instant=False), True, "monitor")
            add(sub_m, "Chamar para a tela do mouse", lambda: self.summon_to_cursor_screen(instant=False), True, "cursor")
            sub_m.addSeparator()
            for info in infos:
                idx = info["index"]
                mark = "✓ " if idx == cur_idx else ""
                add(sub_m, f"{mark}Andar → {info['label']}", lambda _=False, i=idx: self.send_to_screen(i, instant=False), True, "speed")
                add(sub_m, f"{mark}Portal → {info['label']}", lambda _=False, i=idx: self.send_to_screen(i, instant=True), True, "portal")
        duo_label = f"Desligar Modo Duo ({self.duo.buddy_name})" if self.duo.active else "Ativar Modo Duo (2 Pets)"
        add(sub_pos, duo_label, lambda: self.toggle_duo(), True, "duo")
        add(sub_pos, "Modo Descanso / Tela Bloqueada", self.open_standby, True, "lock")

        menu.addSeparator()
        add(menu, f"Central de {self.nome}...", lambda: self.open_plus_hub(0), True, "hub")
        add(menu, "Modo Debug: Sentimentos...", self.open_emotion_debug, True, "debug")
        add(menu, "Renomear Pet...", self.menu_rename_pet, True, "studio")

        sub_more = menu.addMenu(ic("settings"), "Mais Opções")
        add(sub_more, "Mochila & Loja de Pesticoins...", lambda: self.open_plus_hub(10), True, "backpack")
        add(sub_more, "Radar de Notícias PT-BR...", lambda: self.open_plus_hub(9), True, "news")
        add(sub_more, "Super Cérebro v5 & Evolução...", lambda: self.open_plus_hub(7), True, "brain")
        add(sub_more, "Pet Studio (Criar personagem)...", lambda: self.open_plus_hub(2), True, "studio")
        add(sub_more, "Teletransporte Wi-Fi / Backup v2...", lambda: self.open_plus_hub(5), True, "portal")
        aud_on = bool(perms.get("ouvir_audio", True))
        add(sub_more, f"{'✓ ' if aud_on else ''}Ouvir áudio do PC", lambda: self.apply_perms({**self.perms, "ouvir_audio": not aud_on}), True, "audio")
        add(sub_more, "Monitor neural", lambda: self.floats.toggle("neural"), True, "neural")
        add(sub_more, "Painel de protesto", lambda: self.floats.toggle("greve"), True, "protest")
        add(sub_more, "Configurações...", self.open_settings, True, "settings")
        sub_more.addSeparator()
        add(sub_more, "Esconder (volta pela bandeja)", self.toggle_hidden, True, "hide")
        add(sub_more, "Fechar", self.menu_close, True, "close")

        menu.exec(pos)
        if hasattr(self, "ensure_overlays_on_top"):
            self.ensure_overlays_on_top(force=True)

    def menu_rename_pet(self):
        val, ok = QInputDialog.getText(
            None,
            "Renomear Pet",
            "Novo nome para o pet (vazio restaura o padrão):",
            text=self.nome,
        )
        if ok:
            self.rename_pet(val)

    def menu_poke(self):
        self.last_poke = 0.0
        self.on_poke()

    def menu_caress(self):
        if self._congelado():
            return
        self.pet_state.mark_caress()
        self.drives.touched("caress")
        self.drives.stimulate("caress")
        if hasattr(self, "sad"):
            self.sad.relieve(0.30)
        if hasattr(self, "protest"):
            self.protest.relieve(0.20)
        self.memory.on_interaction()
        self.timeline.note_interaction()
        self.pet.clear_drama()
        self.pet.emit_particles("hearts", 6)
        if hasattr(self.pet, "trigger_anim"):
            self.pet.trigger_anim("purr_glow", 1.6)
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
