import os
from .. import log as log_module
from ..log import log
import time
from PySide6.QtWidgets import QApplication, QSystemTrayIcon
from .. import config
from ..plataforma.autostart import set_autostart
from ..ui.ui import SettingsDialog


class SessaoMixin:
    def _congelado(self):
        return self.paused or not self.perms["ativo"] or self.wiping

    def apply_perms(self, new):
        was_active = bool(self.perms.get("ativo", True))
        was_routine = self.perms["rotina"]
        was_autostart = bool(self.perms.get("iniciar_windows", False))
        was_multi = bool(self.perms.get("multi_monitor", True))
        was_audio = bool(self.perms.get("ouvir_audio", True))
        was_media = bool(self.perms.get("identificar_midia", True))
        was_hide = bool(self.perms.get("esconder_janelas", False))
        self.store.update(new)
        now_active = bool(self.perms.get("ativo", True))
        if was_routine and not self.perms["rotina"]:
            self.timeline.close()
        now_autostart = bool(self.perms.get("iniciar_windows", False))
        if now_autostart != was_autostart and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            set_autostart(now_autostart)
        now_audio = bool(self.perms.get("ouvir_audio", True)) and now_active
        if (now_audio != (was_audio and was_active)) and hasattr(self, "audio_listener"):
            if now_audio:
                self.audio_listener.start()
            else:
                self.audio_listener.stop()
                self.audio_analyzer.reset()
                self.pet.set_audio_level(0.0, 0.0, 0.0)
        now_media = bool(self.perms.get("identificar_midia", True)) and now_active
        if (now_media != (was_media and was_active)) and hasattr(self, "media_listener"):
            if now_media:
                self.media_listener.start()
            else:
                self.media_listener.stop()
        now_hide = bool(self.perms.get("esconder_janelas", False))
        if was_hide and not now_hide and hasattr(self, "hide_ctl") and self.hide_ctl.hidden:
            self.hide_ctl.exit_hide(time.monotonic(), int(self.pet.winId()), self.pet.body, hop=False)
            if hasattr(self, "ensure_overlays_on_top"):
                self.ensure_overlays_on_top(force=True)
        now_multi = bool(self.perms.get("multi_monitor", True))
        if was_multi and not now_multi and hasattr(self, "screen_svc"):
            self.screen_svc.rescue_entities(invalidate=False)
        if hasattr(self, "refresh_owner_identity"):
            self.refresh_owner_identity()
        if not was_active and now_active:
            ft = getattr(self, "frame_timer", None)
            if ft is not None and not ft.isActive() and not self._congelado():
                self.last_frame = time.monotonic()
                ft.start(16)
        self.prof = config.profile(self.perms)
        self.conditioning.rate = self.prof["cond_rate"]
        self._apply_settings()

    def _apply_settings(self):
        st = self.pet_state
        st.show_label = self.perms["modo_teste"] and self.perms["mostrar_emocao"]
        st.allow_drag = self.perms["arrastar"]
        st.allow_poke = self.perms["cutucar"]
        self.pet.weather_fx_enabled = bool(self.perms.get("efeitos_climaticos", True))
        self.update_visibility()

    def floats_allowed(self):
        return self.perms["modo_teste"] and self.floats_base()

    def floats_base(self):
        return (self.perms["ativo"] and not self.hidden
                and (not self.fullscreen or self.perms["tela_cheia"]))

    def update_visibility(self):
        visible = (
            self.perms["ativo"]
            and not self.hidden
            and (not self.fullscreen or self.perms["tela_cheia"])
        )
        if visible != self.pet.isVisible():
            self.pet.setVisible(visible)
            if not visible:
                self.behavior.drop_carried()
                self.pet.cancel_interaction()
                self.senses.set_dragging(False)
        self.mischief.set_visible(visible)
        if not self.perms["travessuras"] and self.mischief.things:
            self.clear_things()
        self.mesa.set_visible(visible)
        self.castigo.set_visible(visible)
        if not visible:
            self.revolucao.esconder()
        self.floats.sync(self.floats_allowed(), self.floats_base())
        self.protest_ctl.set_visible(visible, self.asleep)
        self.sad_ctl.set_visible(visible, self.asleep)
        if not visible:
            self.castigo.pausar(self.pet_state)
        bola_visivel = visible and self.perms["bolinha"] and not self.ball_stored
        if not bola_visivel:
            self.ball.cancel_drag()
        self.ball.setVisible(bola_visivel)
        if not visible or not self.perms["fogos"]:
            self.festa.fogos.recolher()
        if hasattr(self, "duo") and self.duo.active:
            self.duo.set_visible(visible)
        if not visible and hasattr(self, "speech_bubble"):
            self.speech_bubble.hide()
        if not visible and hasattr(self, "interactive_card"):
            self.interactive_card.hide()
        if not visible:
            for attr in ("laser_toy", "music_box_toy", "treat_toy"):
                w = getattr(self, attr, None)
                if w is not None:
                    w.hide()
        else:
            if hasattr(self, "inventory"):
                if hasattr(self, "laser_toy") and self.inventory.is_out("laser"):
                    self.laser_toy.show()
                if hasattr(self, "music_box_toy") and self.inventory.is_out("music_box"):
                    self.music_box_toy.show()
        self.tray.set_state(self.paused, self.hidden, self.perms["modo_teste"])
        if visible and hasattr(self, "ensure_overlays_on_top"):
            self.ensure_overlays_on_top(force=True)

    def open_settings(self):
        if self.settings and self.settings.isVisible():
            self.settings.raise_()
            return
        self.settings = SettingsDialog(self.perms, self.paths, first_run=False)
        self.settings.changed.connect(self.apply_perms)
        self.settings.wipe_all.connect(self.wipe_all_data)
        self.settings.history_wiped.connect(self.timeline.discard)
        self.settings.show()

    def toggle_floating(self):
        self.floats.toggle_tray(self.floats_allowed(), self.floats_base())

    def toggle_pause(self):
        self.paused = not self.paused
        now = time.monotonic()
        if self.paused:
            self._pausado_em = now
        else:
            if self._pausado_em is not None:
                parado = now - self._pausado_em
                self.memory.deslocar(parado)
                self.castigo.deslocar(parado)
                self.mesa.deslocar(parado)
                self._pausado_em = None
            self._ultimo_think = now
        self.festa.fogos.pausar(self.paused)
        ft = getattr(self, "frame_timer", None)
        if ft is not None:
            if self._congelado():
                ft.stop()
            elif not ft.isActive():
                self.last_frame = time.monotonic()
                ft.start(16)
        self.update_visibility()

    def menu_close(self):
        self.hidden = True
        self.update_visibility()

    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.update_visibility()

    def clear_things(self):
        self.mischief_ctl.clear()

    def panic(self):
        self.store.panic()
        if hasattr(self, "audio_listener"):
            self.audio_listener.stop()
            if hasattr(self, "audio_analyzer"):
                self.audio_analyzer.reset()
            self.pet.set_audio_level(0.0, 0.0, 0.0)
        if hasattr(self, "media_listener"):
            self.media_listener.stop()
        if hasattr(self, "hide_ctl") and self.hide_ctl.hidden:
            self.hide_ctl.exit_hide(time.monotonic(), int(self.pet.winId()), self.pet.body, hop=False)
        self.pet.cancel_interaction()
        self.clear_things()
        self.protest_ctl.drop_sign()
        self.sad_ctl.drop_sign()
        if self.settings:
            self.settings.set_active(False)
        self.update_visibility()
        ft = getattr(self, "frame_timer", None)
        if ft is not None:
            ft.stop()
        self.tray.icon.showMessage(
            config.APP_NOME, f"Pânico: {config.APP_NOME} desligado. Religue em Configurações.",
            QSystemTrayIcon.Warning, 4000,
        )

    def wipe_all_data(self):
        import shutil
        self.wiping = True
        log_module.desligar_arquivo()
        falhas = []
        if self.paths.memory.exists():
            shutil.rmtree(self.paths.memory, onerror=lambda _f, caminho, _e: falhas.append(caminho))
        if falhas or self.paths.memory.exists():
            print(f"[dados] não consegui apagar tudo: {falhas or self.paths.memory}")
        else:
            print("[dados] tudo apagado pelo usuário")
        self.quit()

    def save_async(self):
        self.persistence.save_async()

    def save(self):
        self.persistence.save()

    def quit(self):
        try:
            for timer in list(getattr(self, "_timers", ())):
                try:
                    timer.stop()
                except Exception:
                    pass
            if hasattr(self, "neural_worker"):
                try:
                    self.neural_worker.stop()
                except Exception:
                    pass
            try:
                self.save()
            except Exception as err:
                log(f"[app] erro ao salvar no encerramento: {err}")
            if hasattr(self, "focus_timer"):
                self.focus_timer.stop()
            if hasattr(self, "persistence"):
                self.persistence.shutdown()
            if hasattr(self, "pet_computer_svc"):
                self.pet_computer_svc.shutdown()
            if hasattr(self, "audio_listener"):
                self.audio_listener.stop()
            if hasattr(self, "media_listener"):
                self.media_listener.stop()
            if hasattr(self, "voice_engine"):
                self.voice_engine.stop()
            if hasattr(self, "mic_listener"):
                self.mic_listener.stop()
            if hasattr(self, "music_player"):
                self.music_player.stop()
            if hasattr(self, "cuda_backend"):
                try:
                    self.cuda_backend.release_vram()
                except Exception:
                    pass
            if hasattr(self, "vector_memory"):
                try:
                    self.vector_memory.close()
                except Exception:
                    pass
            if hasattr(self, "sound"):
                self.sound.close()
            try:
                from ..plataforma import parar_atalho
                parar_atalho()
            except Exception:
                pass
            for attr in (
                "speech_bubble", "interactive_card", "meme_card", "plus_hub", "emotion_debug_dialog", "pet_os_dialog",
                "laser_toy", "music_box_toy", "treat_toy", "yarn_ball_toy", "bubble_wand_toy", "paper_plane_toy",
                "rubber_duck_toy", "disco_ball_toy", "sketchpad_toy", "trampoline_toy", "magic_dice_toy",
                "brick_game", "slingshot_game", "bughunt_game", "standby_window", "settings",
            ):
                w = getattr(self, attr, None)
                if w is not None:
                    try:
                        w.close()
                    except Exception:
                        pass
            if hasattr(self, "duo"):
                try:
                    self.duo.stop()
                except Exception:
                    pass
            for ctrl_name, m_name in (("mesa", "fechar"), ("festa", "fechar"), ("revolucao", "fechar")):
                ctrl = getattr(self, ctrl_name, None)
                if ctrl is not None:
                    try:
                        getattr(ctrl, m_name)()
                    except Exception:
                        pass
            if not self.wiping:
                try:
                    self.protest_ctl.drop_sign()
                    self.sad_ctl.drop_sign()
                    if self.perms["rotina"]:
                        self.timeline.close()
                    self.mischief.clear()
                except Exception:
                    pass
        finally:
            try:
                self.tray.icon.hide()
            except Exception:
                pass
            QApplication.quit()
