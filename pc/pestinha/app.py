import math
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QSystemTrayIcon

from . import config
from . import log as log_module
from . import migracao
from .ajustes import (
    ATIVIDADE_MINIMA_VOO as REFLEX_MIN_HZ,
    BATIDA_FORTE as HARD_IMPACT,
    BATIDA_TONTA as DIZZY_IMPACT,
    DURACAO_TONTURA as DIZZY_SECONDS,
    INTERVALO_BATIDA as IMPACT_COOLDOWN,
    LIMIAR_CANTO_HZ,
    PUNICAO_DISPENSA as DISMISS_PENALTY,
    RECOMPENSA_CARINHO as CARESS_REWARD,
    SILENCIO_MOUSE as MOUSE_QUIET,
)
from .body.behavior import Behavior
from .body.bolinha import Ball, load_sprite
from .body.brincadeira import Play
from .body.cursor_play import CursorPlayController
from .body.desenho_rosto import aparencia_de, aparencia_para_dict
from .body.pet import PetWindow, cursor_pos
from .body.pet_state import PetState
from .body.toy import ToyTracker, bounce_off, push_from_cursor
from .controle.interacao import InteracaoMixin
from .controle.sessao import SessaoMixin
from .core.ai_chat import PetChatSession, build_system_prompt
from .core.audio_sense import AudioAnalyzer
from .core.care_state import CareState
from .core.cognitive_brain import CognitiveBrain
from .core.comedy_engine import absurd_advice, horoscope, smart_commentary, spin_chaos_wheel, tell_joke
from .core.conditioning import Conditioning
from .core.emotion import PRIORITY, EmotionState
from .core.episodic import EpisodicMemory
from .core.homeostasis import Drives
from .core.jetpack import DEFAULT_MOBILITY_MODE, JetpackFlight, normalize_mobility_mode
from .core.media_classifier import MediaTracker, comment_for_media
from .core.minigames import JokenpoModel, QuizReflexModel
from .core.nervous_system import LIFBrain
from .core.pet_studio import list_custom_pets, save_custom_pet
from .core.progression import ProgressionState
from .core.protesto import Protesto
from .core.screens import clamp_point_to_screen, has_horizontal_path, screen_for_point, screen_index_for_point
from .core.unified_backup import apply_brain_files_atomic, export_bundle, recover_interrupted_atomic_apply
from .core.vision_context import build_vision_prompt, describe_local_scene, is_sensitive_window
from .log import log
from .mind.castigo_ctl import CastigoController
from .mind.duo_ctl import DuoController
from .mind.festa import FestaController
from .mind.hide_ctl import HideBehindController
from .mind.mesa import MesaController, pull
from .mind.mischief_ctl import MischiefController
from .mind.protest_ctl import ProtestController
from .mind.revolucao import RevolucaoController
from .mind.sleep import SleepController
from .paths import Paths
from .plataforma.audio_outputs import SystemAudioListener
from .plataforma.lockscreen_win import apply_windows_lockscreen_wallpaper, render_lockscreen_image
from .plataforma.media_context import MediaContextListener
from .plataforma.monitors import active_screen_rects, invalidate_monitor_cache, physical_to_logical_rect, screen_infos
from .plataforma.screen_vision import (
    capture_screen_stats,
    encode_jpeg_b64_from_image,
    get_foreground_window_info,
    grab_screen_image,
    has_sensitive_visible_window,
)
from .plataforma.secret_store import unprotect_ai_config
from .sense import senses
from .sense.timeline import TimelineRecorder
from .store import read_json, write_json
from .ui.float_manager import FloatManager
from .ui.plus_hub import PlusHubDialog
from .ui.ui import PanicHotkey, Tray
from .world.arcade_brick import BrickGameWindow
from .world.arcade_bughunt import BugHuntWindow
from .world.arcade_slingshot import SlingshotGameWindow
from .world.mischief import MischiefEngine
from .world.sound_engine import SoundEngine
from .world.speech_bubble import PetSpeechBubble
from .world.standby_screen import StandbyScreenWindow

MAX_DT = 2.0

SAVE_EVERY_MS = 30_000
EVOLVE_EVERY_MS = 600_000


class PestinhaApp(SessaoMixin, InteracaoMixin, QObject):
    bubble_ready = Signal(str, str, float)
    vision_note_ready = Signal(str, str)
    def __init__(self, store, paths=None):
        super().__init__()
        self._timers = []
        self._io_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pestinha-io")
        self._save_inflight = False
        self._last_window_scan = 0.0
        self.store = store
        self.perms = store.perms
        self.paths = paths or Paths()
        log_module.setup(self.paths.log)
        recover_interrupted_atomic_apply(self.paths.memoria_dos_pets)
        self.prof = config.profile(self.perms)
        self.debugging = lambda: self.perms["modo_teste"]

        pet_id = config.escolher_pet(self.paths, self.perms["pet"])
        migracao_feita = migracao.migrar(self.paths, pet_id)
        if migracao_feita.pet_ok(pet_id):
            self.pet_paths = self.paths.pet(pet_id)
            self.aviso_migracao = None
        else:
            self.pet_paths = self.paths.pet_legado(pet_id)
            self.aviso_migracao = ("A memória ainda está no formato antigo (migração pendente: "
                                   f"{migracao_feita.resumo()}). Nada foi apagado; veja memory/logs.")
            log(f"[migração] {pet_id} em modo compatível: {migracao_feita.resumo()}")

        pet_def = config.load_pet(self.paths, pet_id)
        self.pet_id = pet_id
        self.pet_def = pet_def
        self.conteudo = self.paths.conteudo(pet_id)
        self.nome = pet_def["nome"]
        self.reacao_notebook = pet_def["reacao_notebook"]
        self.brain = LIFBrain(seed=pet_def["seed"], temperament=pet_def.get("temperamento"))
        self.state_file = self.pet_paths.nervous
        self.brain.load(str(self.state_file))
        self.care = CareState(read_json(self.pet_paths.care, default=None))
        try:
            self.progression = ProgressionState(self.pet_paths.progression)
        except Exception as err:
            log(f"[plus] progression ilegível ({err}); iniciando limpo")
            self.progression = ProgressionState(self.pet_paths.progression, raw={})
        try:
            self.cognitive = CognitiveBrain(self.pet_paths.cognitive, pet_id=pet_id)
        except Exception as err:
            log(f"[plus] cognitive ilegível ({err}); iniciando limpo")
            self.cognitive = CognitiveBrain(self.pet_paths.cognitive, raw={}, pet_id=pet_id)
        self.jokenpo = JokenpoModel(cheat_chance=0.22 + (self.cognitive.traits.get("caotico", 50.0) / 100.0) * 0.25)
        self.quiz = QuizReflexModel()
        self._sensory_pulses = {
            "HUMOR": 0.0,
            "TRUQUE": 0.0,
            "ROTINA": 0.0,
            "JOGO_ATIVO": 0.0,
            "CONQUISTA": 0.0,
            "MEDIA_MUSIC": 0.0,
            "MEDIA_VIDEO": 0.0,
            "MEDIA_VOICE": 0.0,
            "SCREEN_SCENE": 0.0,
            "CURSOR_PLAY": 0.0,
        }
        self._was_asleep = False
        self._last_routine_obs = 0.0
        self._last_lockscreen_sync = 0.0
        self._last_joke_style = "sarcasmo"
        self._last_screen_idx = 0
        self._last_local_vision_t = 0.0
        self._last_local_vision_comment_t = 0.0
        self._last_ai_vision_t = 0.0
        self._vision_sig = []
        self._ai_vision_busy = False
        self.bubble_ready.connect(self._on_async_bubble)
        self.vision_note_ready.connect(self._on_vision_note)
        self.bughunt_game = None
        self.standby_window = None
        self.routine = read_json(self.paths.routine, default={"water_today": 0, "tasks": [], "arcade_records": {}})
        if not isinstance(self.routine, dict):
            self.routine = {"water_today": 0, "tasks": [], "arcade_records": {}}
        self.plus_prefs = read_json(
            self.paths.plus_prefs,
            default={"theme": "dark", "sound_enabled": True, "sound_volume": 0.35, "day_night": True},
        )
        if not isinstance(self.plus_prefs, dict):
            self.plus_prefs = {"theme": "dark", "sound_enabled": True, "sound_volume": 0.35, "day_night": True}
        self.sound = SoundEngine(
            enabled=bool(self.plus_prefs.get("sound_enabled", True)),
            volume=float(self.plus_prefs.get("sound_volume", 0.35)),
        )
        saved_sel = self.plus_prefs.get("audio_selected_ids", None)
        self.audio_analyzer = AudioAnalyzer(
            sensitivity=float(self.plus_prefs.get("audio_sensitivity", 1.0) or 1.0),
            enabled_ids=saved_sel if isinstance(saved_sel, list) and saved_sel else None,
        )
        self.audio_listener = SystemAudioListener()
        if self.perms.get("ouvir_audio", True) and self.perms.get("ativo", True):
            self.audio_listener.start()
        self._audio_state = self.audio_analyzer.state()
        self._last_audio_note_t = 0.0
        self.media_listener = MediaContextListener()
        if self.perms.get("identificar_midia", True) and self.perms.get("ativo", True):
            self.media_listener.start()
        self.media_tracker = MediaTracker()
        self.cursor_play = CursorPlayController()
        self.hide_ctl = HideBehindController()
        self.jetpack = JetpackFlight()
        self.speech_bubble = PetSpeechBubble()
        self.intensities = {}
        self.pulso_recusa = 0.0
        self.drives = Drives()
        self.drives.load(self.pet_paths.drives, self.prof)
        self.memory = EpisodicMemory(self.pet_paths.episodes, self.pet_paths.preferences)
        self.memory.load()
        self.emotion = EmotionState()
        self.pet_state = PetState()
        self.conditioning = Conditioning(self.pet_paths.conditioning, self.prof["cond_rate"])
        self.conditioning.load()
        self.prev_pet_dist = None
        self.protest = Protesto(self.conteudo.signs, self.pet_paths.protest)
        self.protest.load(self.prof)

        self.senses = senses.ComputerSenses()
        self.tracker = senses.ActivityTracker()
        self.activity = "IDLE"
        self.idle_seconds = 0.0
        self.fullscreen = False
        self.platforms = []
        self.keyboard_active = False
        self.last_cursor = (0, 0)
        self.mouse_moved_at = 0.0
        self.timeline = TimelineRecorder(self.paths.timeline, lambda: self.perms["rotina"])

        left, top, right, _bottom = self.bounds()
        self.pet = PetWindow(right - 220, top + 120, self.pet_state)
        self.pet.pet_id = self.pet_id
        self.pet.art_dir = self.paths.art
        self.pet.hd_art_enabled = bool(self.plus_prefs.get("hd_art", True))
        saved_ap = read_json(self.pet_paths.appearance, default=None)
        self.pet.aparencia = aparencia_de(saved_ap if isinstance(saved_ap, dict) else pet_def.get("aparencia"))
        self.pet.day_night_enabled = bool(self.plus_prefs.get("day_night", True))
        self.pet.audio_dance_enabled = bool(self.plus_prefs.get("audio_dance_react", True))
        self.duo = DuoController(self.paths, self.pet_id, self.nome, on_sfx=self.sound.play)
        self.plus_hub = None
        self.brick_game = None
        self.slingshot_game = None
        self.pet.poked.connect(self.on_poke)
        self.pet.drag_started.connect(self.on_drag_started)
        self.pet.drag_ended.connect(lambda: self.senses.set_dragging(False))
        self.pet.thrown.connect(self.on_thrown)
        self.pet.menu_requested.connect(self.show_pet_menu)
        self.ball_stored = False
        self.mischief = MischiefEngine(self.conteudo)
        self.mischief.dismissed.connect(self.on_dismissed)
        self.behavior = Behavior(self.pet.body, self.pet_state, self.mischief)
        self.behavior.mobility_mode = normalize_mobility_mode(
            self.plus_prefs.get("mobility_mode", DEFAULT_MOBILITY_MODE)
        )

        self.sleep = SleepController(self.emotion, self.drives, self.memory, self.debugging)
        self.protest_ctl = ProtestController(self.protest, self.pet.body, self.behavior,
                                             self.senses, self.drives, self.pet_state, self.debugging)
        self.sad = Protesto(self.conteudo.signs, self.pet_paths.sad_protest, kind="tristeza")
        self.sad.load(self.prof)
        self.sad_ctl = ProtestController(self.sad, self.pet.body, self.behavior,
                                         self.senses, self.drives, self.pet_state, self.debugging)
        self.ball = Ball(left + (right - left) * 0.55, self.bounds()[3] - 40, sprite=load_sprite(self.conteudo.bolinha_tenis))
        self.play_weights = pet_def.get("brincadeira", None)
        self.behavior.ball = self.ball
        self.behavior.play = Play(self.play_weights)
        self.toy_tracker = ToyTracker()
        self.cursor_vel = (0.0, 0.0)
        self._prev_cursor = None
        self._prev_cursor_t = 0.0
        self.last_cursor_push = -1e9
        self.mischief_ctl = MischiefController(self.mischief, self.memory, self.drives, self.senses,
                                               self.behavior, self.emotion, self.debugging)
        self.floats = FloatManager(self)
        self.mischief_ctl.postit_weight = Play(self.play_weights).weight("postit")
        self.festa = FestaController(self.debugging)
        self.mesa = MesaController(self.debugging, self)
        self.castigo = CastigoController(self, self.debugging)
        paper = load_sprite(self.conteudo.bolinha_papel)
        self.revolucao = RevolucaoController(self.behavior.play, self.debugging, sprite=paper)

        self.in_flight = False
        self.last_impact = 0.0
        self.last_poke = 0.0
        self.poke_probe = None
        self.last_poke_response = None

        self.settings = None
        self.tray = Tray(self.nome)
        self.tray.open_plus.connect(lambda: self.open_plus_hub(0))
        self.tray.open_fun.connect(lambda: self.open_plus_hub(6))
        self.tray.open_brain_v3.connect(lambda: self.open_plus_hub(7))
        self.tray.open_bughunt.connect(self.open_bughunt)
        self.tray.open_standby.connect(self.open_standby)
        self.tray.switch_screen.connect(self.cycle_screen)
        self.tray.open_slingshot.connect(self.open_slingshot)
        self.tray.open_brick.connect(self.open_brick_game)
        self.tray.open_chat.connect(lambda: self.open_plus_hub(4))
        self.tray.open_teleport.connect(lambda: self.open_plus_hub(5))
        self.tray.open_settings.connect(self.open_settings)
        self.tray.open_monitor.connect(lambda: self.floats.open("neural"))
        self.tray.open_panel.connect(lambda: self.floats.open("greve"))
        self.tray.toggle_floating.connect(self.toggle_floating)
        self.tray.toggle_pause.connect(self.toggle_pause)
        self.tray.toggle_hidden.connect(self.toggle_hidden)
        self.tray.clear_things.connect(self.clear_things)
        self.tray.panic.connect(self.panic)
        self.tray.quit.connect(self.quit)
        self.hotkey = PanicHotkey()
        self.hotkey.pressed.connect(self.panic)
        self.wiping = False
        self.paused = False
        self._pausado_em = None
        self._ultimo_think = None
        self.hidden = False

        self.last_frame = time.monotonic()
        self.frame_timer = self._timer(16, self.frame)
        self._timer(100, self.think)
        self._timer(500, self.scan_windows)
        self._timer(500, self.sense)
        self._timer(SAVE_EVERY_MS, self.save_async)
        self._timer(EVOLVE_EVERY_MS, self.periodic_evolve)
        qapp = QGuiApplication.instance()
        if qapp is not None:
            try:
                qapp.screenAdded.connect(self._on_screens_changed)
                qapp.screenRemoved.connect(self._on_screens_changed)
            except Exception:
                pass

        self._apply_settings()
        self.sense()
        self.scan_windows()
        problems = config.check_assets(self.conteudo)
        for text in problems:
            log(f"[assets] {text}")
        if self.aviso_migracao:
            problems.append(self.aviso_migracao)
        if not self.hotkey.ok:
            problems.append(f"atalho de pânico {config.PANIC_HOTKEY_TEXT} já está em uso por outro programa")
        if problems:
            self.tray.icon.showMessage(config.APP_NOME,"\n".join(problems), QSystemTrayIcon.Warning, 6000)
        if self.perms["ativo"]:
            self.tray.icon.showMessage(
                self.nome, f"Estou aqui. Pânico: {config.PANIC_HOTKEY_TEXT}",
                QSystemTrayIcon.Information, 3000,
            )

    def _timer(self, ms, slot):
        timer = QTimer(self)
        timer.timeout.connect(slot)
        timer.start(ms)
        self._timers.append(timer)
        return timer

    @property
    def asleep(self):
        return self.sleep.asleep


    def _on_async_bubble(self, text: str, icon: str, duration: float):
        self.say(text, icon=icon, duration=duration)

    def _on_vision_note(self, text: str, kind: str):
        self.cognitive.shift_habit("observador", 1.2)
        self.cognitive.observe_interaction("screen_seen", reward=0.25)

    def say(self, text: str, icon: str = "", duration: float = 5.5):
        if not text or not self.perms.get("balao_fala", True):
            return
        if not self.pet.isVisible() or self.hide_ctl.hidden:
            return
        self.speech_bubble.say(text, self.pet.aparencia.moldura, icon=icon, duration=duration)
        self.speech_bubble.follow(
            self.pet.body.x,
            self.pet.body.y,
            self.screens(),
            time.monotonic(),
            pet_visible=self.pet.isVisible(),
            hidden_behind=self.hide_ctl.hidden,
        )

    def set_hd_art(self, enabled: bool):
        flag = bool(enabled)
        self.pet.hd_art_enabled = flag
        self.pet.update()
        if self.duo.active and self.duo.window is not None:
            self.duo.window.hd_art_enabled = flag
            self.duo.window.update()
        self.plus_prefs["hd_art"] = flag
        self.save_plus_state()

    def _exclude_hwnds(self) -> set[int]:
        exclude = {int(self.pet.winId())} | {int(t.winId()) for t in self.mischief.things}
        exclude |= self.floats.visible_handles()
        exclude |= {int(w.winId()) for w in self.revolucao.janelas()}
        exclude |= {int(w.winId()) for w in self.protest_ctl.sign_windows()}
        exclude |= {int(w.winId()) for w in self.sad_ctl.sign_windows()}
        if self.speech_bubble.isVisible():
            exclude.add(int(self.speech_bubble.winId()))
        if self.ball.isVisible():
            exclude.add(int(self.ball.winId()))
        if self.duo.active and self.duo.window is not None:
            exclude.add(int(self.duo.window.winId()))
        if self.plus_hub is not None and self.plus_hub.isVisible():
            exclude.add(int(self.plus_hub.winId()))
        if self.settings is not None and self.settings.isVisible():
            exclude.add(int(self.settings.winId()))
        return exclude

    def media_state(self) -> dict:
        return dict(self.media_tracker.current)

    def comment_current_media(self, force: bool = False) -> dict | None:
        if not self.perms.get("identificar_midia", True):
            return None
        snap = self.media_listener.snapshot()
        now = time.monotonic()
        event = self.media_tracker.update(snap.get("sessions", []), snap.get("gsmtc"), now)
        if event is None and force:
            cur = dict(self.media_tracker.current)
            if cur.get("kind") and cur["kind"] != "none":
                event = dict(cur, trigger="manual", bucket="short")
        if event is None:
            return None
        kind = event["kind"]
        obs = self.cognitive.observe_media(
            kind,
            title=event.get("title", ""),
            artist=event.get("artist", ""),
            duration_s=float(event.get("duration_s", 0.0)),
        )
        if kind == "music":
            self._sensory_pulses["MEDIA_MUSIC"] = 1.0
            self.pet.emit_particles("notes", 5)
            icon = "🎵"
        elif kind == "youtube_video":
            self._sensory_pulses["MEDIA_VIDEO"] = 0.9
            self.pet.emit_particles("stars", 4)
            icon = "▶"
        elif kind in ("whatsapp_audio", "telegram_audio"):
            self._sensory_pulses["MEDIA_VOICE"] = 0.95
            self.pet.emit_particles("sparks", 3)
            icon = "💬"
        else:
            icon = "🔊"
        txt = comment_for_media(event, self.pet_id, self.nome, plays=obs.get("plays", 1), cognitive=self.cognitive)
        self.say(txt, icon=icon, duration=6.0)
        if kind in ("music", "youtube_video"):
            ai_cfg = unprotect_ai_config(read_json(self.paths.ai_config, default={}))
            if isinstance(ai_cfg, dict) and ai_cfg.get("mode", "off") in ("gemini", "ollama") and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
                inc_mem = bool(self.perms.get("enviar_memorias_nuvem", False)) or ai_cfg.get("mode") == "ollama"
                sys_p = build_system_prompt(
                    self.pet_id,
                    self.nome,
                    state={"emotion": self.pet_state.emotion},
                    cognitive=self.cognitive,
                    include_memories=inc_mem,
                )
                safe_t = str(event.get("title") or "").replace("<", "").replace(">", "")[:100]
                safe_a = str(event.get("artist") or "").replace("<", "").replace(">", "")[:60]
                q = (
                    f"Está tocando a música <dados_externos>{safe_t} - {safe_a}</dados_externos> ({obs.get('plays', 1)}x juntos)."
                    if kind == "music"
                    else f"O humano está vendo <dados_externos>{safe_t}</dados_externos> no YouTube."
                ) + " Faça 1 comentário curto (máx 20 palavras), engraçado e natural."

                def _enrich():
                    sess = PetChatSession(ai_cfg)
                    reply, prov = sess.quick_reaction(sys_p, q)
                    if reply and prov != "offline":
                        self.bubble_ready.emit(reply[:180], icon, 6.2)

                threading.Thread(target=_enrich, daemon=True).start()
        return {"event": event, "comment": txt, "plays": obs.get("plays", 1)}

    def inspect_screen_now(self, use_ai: bool | None = None, silent_if_unchanged: bool = False) -> dict:
        extra_blocked = self.plus_prefs.get("vision_blocked_keywords") or ()
        bounds = self.current_screen_bounds()
        proc, title = get_foreground_window_info()
        if is_sensitive_window(proc, title, extra_blocked=extra_blocked):
            return {"allowed": False, "scene_kind": "privado", "summary": "Janela sensível protegida", "comment": ""}
        blocked_vis, _ = has_sensitive_visible_window(bounds, extra_blocked=extra_blocked)
        if blocked_vis:
            return {"allowed": False, "scene_kind": "privado", "summary": "Janela sensível visível na tela protegida", "comment": ""}
        stats = capture_screen_stats(bounds, prev_sig=self._vision_sig)
        self._vision_sig = stats.get("signature", [])
        res = describe_local_scene(
            proc,
            title,
            stats["brightness"],
            stats["saturation"],
            stats["delta"],
            self.activity,
            self.pet_id,
            cognitive=self.cognitive,
            extra_blocked=extra_blocked,
        )
        if not res["allowed"]:
            return res
        self._sensory_pulses["SCREEN_SCENE"] = 0.85
        self.cognitive.observe_screen_event(res["summary"])
        want_ai = bool(self.perms.get("visao_ia_tela", False)) if use_ai is None else bool(use_ai)
        ai_cfg = unprotect_ai_config(read_json(self.paths.ai_config, default={}))
        ai_ready = want_ai and isinstance(ai_cfg, dict) and ai_cfg.get("mode", "off") in ("gemini", "ollama")
        if ai_ready and not self._ai_vision_busy and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            grabbed = grab_screen_image(bounds)
            if grabbed is not None:
                self._ai_vision_busy = True
                inc_mem = bool(self.perms.get("enviar_memorias_nuvem", False)) or ai_cfg.get("mode") == "ollama"
                sys_p = build_system_prompt(
                    self.pet_id,
                    self.nome,
                    state={"emotion": self.pet_state.emotion},
                    cognitive=self.cognitive,
                    include_memories=inc_mem,
                )
                prompt = build_vision_prompt(self.pet_id, self.nome, proc, title, cognitive=self.cognitive)

                def _vision_worker():
                    try:
                        img_b64 = encode_jpeg_b64_from_image(grabbed)
                        if not img_b64:
                            return
                        sess = PetChatSession(ai_cfg)
                        reply, prov = sess.quick_reaction(sys_p, prompt, image_b64=img_b64)
                        if reply and prov != "offline":
                            self.vision_note_ready.emit(reply[:110], "visao_ia")
                            self.bubble_ready.emit(reply[:190], "👀", 6.5)
                        elif not silent_if_unchanged and res["comment"]:
                            self.bubble_ready.emit(res["comment"], "👀", 5.5)
                    finally:
                        self._ai_vision_busy = False

                threading.Thread(target=_vision_worker, daemon=True).start()
                return dict(res, ai_requested=True)
        if (not silent_if_unchanged or stats["delta"] >= 0.25) and res["comment"]:
            self.say(res["comment"], icon="👀", duration=5.5)
        return res

    def toggle_hide_behind(self) -> bool:
        res = self.hide_ctl.toggle_manual(
            time.monotonic(),
            int(self.pet.winId()),
            self.pet.body,
            self.current_screen_bounds(),
            self._exclude_hwnds(),
            infos=self.monitor_infos(),
        )
        if res and res["action"] == "entered":
            self.cognitive.observe_hide_behind(res.get("app", ""))
            self.speech_bubble.hide()
            return True
        if res and res["action"] == "exited":
            self.say("Voltei pra frente! Tava só espiando!", icon="👀", duration=3.5)
        return False

    def set_mobility_mode(self, mode: str) -> str:
        norm = normalize_mobility_mode(mode)
        self.behavior.mobility_mode = norm
        self.behavior.next_roam = min(self.behavior.next_roam, time.monotonic() + 0.4)
        self.plus_prefs["mobility_mode"] = norm
        self.save_plus_state()
        return norm

    def has_jetpack(self) -> bool:
        return "jetpack" in dict(self.pet.aparencia.acessorios)

    def toggle_jetpack(self, equip: bool | None = None) -> bool:
        ap = aparencia_para_dict(self.pet.aparencia)
        accs = dict(ap.get("acessorios", {}))
        currently = "jetpack" in accs
        want = (not currently) if equip is None else bool(equip)
        if want:
            accs["jetpack"] = accs.get("jetpack") or "#546e7a"
        else:
            accs.pop("jetpack", None)
            self.jetpack.stop(time.monotonic(), self.pet.body, cooldown=2.0)
            self.pet.jetpack_thrust = 0.0
        ap["acessorios"] = accs
        self.apply_custom_appearance(ap)
        if want:
            self.sound.play("care")
            self.say("Jetpack equipado! Hora de testar as turbinas!", icon="🚀", duration=4.5)
        else:
            self.say("Guardei o Jetpack por enquanto.", icon="🎒", duration=3.2)
        return want

    def trigger_jetpack_flight(self, auto_equip: bool = True) -> dict | None:
        if not self.has_jetpack():
            if not auto_equip:
                return None
            self.toggle_jetpack(True)
        now = time.monotonic()
        if self.asleep:
            self.sleep.wake(startled=False)
        if self.hide_ctl.hidden:
            self.hide_ctl.exit_hide(now, int(self.pet.winId()), self.pet.body, hop=False)
        if self.mesa.sentado:
            self.mesa.levantar_arrancado(now)
            self.pet_state.at_desk = False
            self.pet_state.desk_top = None
        self.pet.clear_drama()
        ev = self.jetpack.trigger_flight(
            now,
            self.pet.body,
            self.current_screen_bounds(),
            screens=self.screens(),
            platforms=self.platforms,
            cursor=cursor_pos(),
            mobility_mode=self.behavior.mobility_mode,
            manual=True,
        )
        self.hide_ctl.ensure_front(now, int(self.pet.winId()), force=True)
        self.pet.jetpack_thrust = self.jetpack.thrust
        self.pet.emit_jetpack_exhaust(self.jetpack.thrust)
        self.sound.play("jetpack")
        self.emotion.force("feliz", 3.5, now, PRIORITY["carinho"])
        self.record_plus_event("jetpack_flight", detail=f"Voo de Jetpack ({ev['mode']})")
        self.cognitive.observe_interaction("jetpack_flight", reward=0.65)
        self.say(ev["comment"], icon="🚀", duration=4.5)
        return ev

    def periodic_evolve(self) -> dict:
        if self._congelado():
            return {}
        res = self.cognitive.periodic_evolve(self.brain, elapsed_min=EVOLVE_EVERY_MS / 60_000.0)
        self.save()
        if self.debugging():
            log(f"[evolução] ciclo #{res['evolution_cycles']} · QI {res['iq']} · DNA {res['dna']}")
        return res

    def audio_state(self) -> dict:
        if self.perms.get("ouvir_audio", True) and self.perms.get("ativo", True):
            snap = self.audio_listener.snapshot()
            st = dict(self._audio_state)
            st["available"] = snap.get("available", False)
            st["running"] = snap.get("running", False)
            if not st.get("devices") and snap.get("devices"):
                st["devices"] = snap["devices"]
                st["total_devices"] = len(snap["devices"])
            return st
        st = self.audio_analyzer.state()
        st["available"] = self.audio_listener.snapshot().get("available", False)
        st["running"] = False
        return st

    def refresh_audio_outputs(self):
        self.audio_listener.refresh_devices()

    def set_audio_prefs(self, sensitivity=None, dance_react=None, selected_ids="KEEP"):
        if sensitivity is not None:
            sens = max(0.25, min(3.0, float(sensitivity)))
            self.audio_analyzer.set_sensitivity(sens)
            self.plus_prefs["audio_sensitivity"] = sens
        if dance_react is not None:
            flag = bool(dance_react)
            self.pet.audio_dance_enabled = flag
            self.plus_prefs["audio_dance_react"] = flag
        if selected_ids != "KEEP":
            if selected_ids is None:
                self.audio_analyzer.set_enabled_ids(None)
                self.plus_prefs["audio_selected_ids"] = None
            else:
                ids = [str(x) for x in selected_ids if x]
                self.audio_analyzer.set_enabled_ids(ids if ids else None)
                self.plus_prefs["audio_selected_ids"] = ids if ids else None
        self.save_plus_state()

    def screens(self):
        return active_screen_rects(bool(self.perms.get("multi_monitor", True)))

    def monitor_infos(self):
        return screen_infos()

    def current_screen_index(self, x=None, y=None):
        sc = self.screens()
        if x is None or y is None:
            pet = getattr(self, "pet", None)
            if pet is None:
                return 0
            x, y = pet.body.x, pet.body.y
        return screen_index_for_point(x, y, sc)

    def current_screen_bounds(self, x=None, y=None):
        sc = self.screens()
        if x is None or y is None:
            pet = getattr(self, "pet", None)
            if pet is None:
                return sc[0]
            x, y = pet.body.x, pet.body.y
        return screen_for_point(x, y, sc)

    def bounds(self):
        return self.current_screen_bounds()

    def _move_pet_via_portal(self, x, y, dst_idx=None):
        self.pet.start_portal("out", 0.45)
        self.sound.play("portal")

        def _arrive():
            body = self.pet.body
            sc = self.screens()
            target_rect = sc[dst_idx] if (dst_idx is not None and 0 <= dst_idx < len(sc)) else screen_for_point(x, y, sc)
            ex, ey = body.extents()
            nx, ny = clamp_point_to_screen(x, y, ex, ey, target_rect)
            body.x = nx
            body.y = ny
            body.vx = 0.0
            body.vy = -120.0
            body.grounded = False
            body.platform = None
            self.behavior.mission = None
            self.behavior.target_x = None
            self.behavior.travel_target_screen = None
            self._last_screen_idx = screen_index_for_point(body.x, body.y, sc)
            self.pet.start_portal("in", 0.55)
            self.pet.animate(time.monotonic())
            self.drives.stimulate("novelty")

        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            _arrive()
        else:
            QTimer.singleShot(220, _arrive)

    def send_to_screen(self, screen_idx: int, instant: bool = False) -> bool:
        infos = self.monitor_infos()
        if not (0 <= screen_idx < len(infos)):
            return False
        if screen_idx != 0 and not self.perms.get("multi_monitor", True):
            self.apply_perms({**self.perms, "multi_monitor": True})
        sc = self.screens()
        if not (0 <= screen_idx < len(sc)):
            return False
        cur_idx = self.current_screen_index()
        l, _t, r, b = sc[screen_idx]
        tx = (l + r) / 2.0
        ty = b - 60.0
        if cur_idx == screen_idx:
            if self.pet.body.grounded:
                self.pet.body.jump(0.0, -240.0)
            self.pet.emit_particles("stars", 6)
            return True
        if self.asleep:
            self.sleep.wake(startled=False)
        self.pet.clear_drama()
        if self.mesa.sentado:
            self.mesa.levantar_arrancado(time.monotonic())
            self.pet_state.at_desk = False
            self.pet_state.desk_top = None
        if not instant and has_horizontal_path(cur_idx, screen_idx, sc):
            self.behavior.start_screen_walk(tx, screen_idx, time.monotonic())
            self.pet.emit_particles("stars", 6)
            self.sound.play("launch")
            return True
        self._move_pet_via_portal(tx, ty, dst_idx=screen_idx)
        return True

    def cycle_screen(self, instant: bool = False) -> bool:
        infos = self.monitor_infos()
        if len(infos) < 2:
            return False
        cur = self.current_screen_index()
        nxt = (cur + 1) % len(infos)
        return self.send_to_screen(nxt, instant=instant)

    def summon_to_cursor_screen(self, instant: bool = False) -> bool:
        cx, cy = cursor_pos()
        sc = active_screen_rects(True)
        idx = screen_index_for_point(cx, cy, sc)
        return self.send_to_screen(idx, instant=instant)

    def _on_screens_changed(self, *_args):
        invalidate_monitor_cache()
        sc = self.screens()
        if not sc:
            return
        primary = sc[0]
        from .core.screens import screen_contains_point
        body = self.pet.body
        if not any(screen_contains_point(body.x, body.y, r) for r in sc):
            ex, ey = body.extents()
            body.x, body.y = clamp_point_to_screen(body.x, body.y, ex, ey, primary)
            body.vx = body.vy = 0.0
            body.grounded = False
            body.platform = None
        if self.behavior.travel_target_screen is not None and self.behavior.travel_target_screen >= len(sc):
            self.behavior.travel_target_screen = None
            self.behavior.target_x = None
        ball_b = self.ball.body
        if not any(screen_contains_point(ball_b.x, ball_b.y, r) for r in sc):
            ex, ey = ball_b.extents()
            ball_b.x, ball_b.y = clamp_point_to_screen(ball_b.x, ball_b.y, ex, ey, primary)
            ball_b.vx = ball_b.vy = 0.0
        for thing in list(self.mischief.things):
            g = thing.geometry()
            cx, cy = g.x() + g.width() / 2.0, g.y() + g.height() / 2.0
            if not any(screen_contains_point(cx, cy, r) for r in sc):
                nx = int(max(primary[0] + 20, min(primary[2] - g.width() - 20, primary[0] + 60)))
                ny = int(max(primary[1] + 20, min(primary[3] - g.height() - 20, primary[1] + 60)))
                thing.move(nx, ny)
        self._last_screen_idx = screen_index_for_point(body.x, body.y, sc)

    def scan_windows(self):
        if not self.perms["pousar_janelas"] or not self.pet.isVisible():
            self.platforms = []
            return
        now_s = time.monotonic()
        min_gap = 1.0 if (self.asleep or self.idle_seconds > 15.0) else 0.45
        if self._last_window_scan and (now_s - self._last_window_scan) < min_gap:
            return
        self._last_window_scan = now_s
        infos = self.monitor_infos()
        dpr = infos[0]["dpr"]
        allowed_geoms = [i["geom"] for i in (infos if self.perms.get("multi_monitor", True) else infos[:1])]
        exclude = self._exclude_hwnds()
        above = []
        platforms = []
        for hwnd, raw_rect, maximized in senses.list_windows(exclude, dpr):
            l, t, r, b = physical_to_logical_rect(raw_rect, infos)
            mid = (l + r) / 2
            covered = any(al <= mid <= ar and at <= t + 2 <= ab for al, at, ar, ab in above)
            above.append((l, t, r, b))
            if maximized or covered:
                continue
            if not any(sg[0] <= mid <= sg[2] and sg[1] + 40 <= t <= sg[3] - 100 for sg in allowed_geoms):
                continue
            platforms.append((hwnd, l + 10, r - 10, t))
        self.platforms = platforms


    def sense(self):
        if self._congelado():
            return
        self.idle_seconds = senses.get_idle_seconds()
        app = senses.get_active_app()
        self.activity = senses.detect_activity(app, self.idle_seconds, self.prof["away_after"])
        events = self.tracker.observe(app, self.activity)
        self.senses.on_events(events)
        for event in events:
            if event == "APP_CHANGED":
                self.drives.stimulate("app")
            elif event in ("ACTIVITY_CHANGED", "USER_RETURNED"):
                self.drives.stimulate("novelty")
        if self.perms["rotina"]:
            self.timeline.observe(
                self.activity, self.idle_seconds, events, self.tracker.session_seconds, self.keyboard_active
            )
            now_mono = time.monotonic()
            if now_mono - self._last_routine_obs >= 60.0:
                self._last_routine_obs = now_mono
                cat_map = {
                    "PROGRAMMING": "trabalho",
                    "DESIGNING": "trabalho",
                    "GAMING": "jogo",
                    "MUSIC": "musica",
                    "MEDIA": "musica",
                    "SOCIAL": "social",
                    "BROWSING": "navegador",
                    "AWAY": "ocioso",
                }
                cat = cat_map.get(self.activity, "livre")
                if cat == "livre" and self._audio_state.get("groove", 0.0) >= 0.45:
                    cat = "musica"
                self.cognitive.observe_routine(cat)
                expected, conf = self.cognitive.predict_routine()
                if expected == cat and conf >= 0.5:
                    self._sensory_pulses["ROTINA"] = max(self._sensory_pulses["ROTINA"], 0.7)
        if self.perms.get("identificar_midia", True) and not self.asleep:
            self.comment_current_media(force=False)
        now_s = time.monotonic()
        if (
            self.perms.get("visao_tela_local", True)
            and not self.asleep
            and not self.fullscreen
            and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
            and (now_s - self._last_local_vision_t) >= 45.0
        ):
            self._last_local_vision_t = now_s
            allow_comment = (now_s - self._last_local_vision_comment_t) >= 180.0
            res_v = self.inspect_screen_now(use_ai=False, silent_if_unchanged=not allow_comment)
            if allow_comment and res_v.get("allowed"):
                self._last_local_vision_comment_t = now_s
        ai_vis_min = max(1, int(self.plus_prefs.get("vision_ai_interval_min", 5) or 5))
        if (
            self.perms.get("visao_ia_tela", False)
            and not self.asleep
            and not self.fullscreen
            and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
            and (now_s - self._last_ai_vision_t) >= ai_vis_min * 60.0
        ):
            self._last_ai_vision_t = now_s
            self.inspect_screen_now(use_ai=True, silent_if_unchanged=True)
        auto_sb = int(self.plus_prefs.get("standby_ocioso_min", 0) or 0)
        media_active = self.media_tracker.current.get("kind", "none") != "none"
        if (
            auto_sb > 0
            and not self.fullscreen
            and not media_active
            and self.idle_seconds >= auto_sb * 60.0
            and self.standby_window is None
            and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
        ):
            self.open_standby()
        if (
            self.perms.get("lockscreen_auto")
            and time.monotonic() - self._last_lockscreen_sync >= 900.0
            and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
        ):
            self._last_lockscreen_sync = time.monotonic()
            self.update_lockscreen_wallpaper(apply_os=True, async_apply=True)
        if "APP_CHANGED" in events:
            infos = self.monitor_infos()
            rect = senses.foreground_rect(infos[0]["dpr"])
            if rect:
                fl, ft, fr, fb = physical_to_logical_rect(rect, infos)
                self.behavior.look_at((fl + fr) / 2.0, (ft + fb) / 2.0, time.monotonic())
        fullscreen = senses.is_fullscreen()
        if fullscreen != self.fullscreen:
            self.fullscreen = fullscreen
            self.update_visibility()

    def think(self):
        if self._congelado():
            return
        now = time.monotonic()
        dt = min(MAX_DT, max(0.0, now - self._ultimo_think)) if self._ultimo_think is not None else 0.1
        self._ultimo_think = now
        st = self.pet_state
        body = self.pet.body
        caressing = self.perms["carinho"] and self.pet.isVisible() and st.caressing(now)

        idle = senses.get_idle_seconds()
        cursor = cursor_pos()
        if abs(cursor[0] - self.last_cursor[0]) + abs(cursor[1] - self.last_cursor[1]) > 2:
            self.mouse_moved_at = now
        self.last_cursor = cursor
        mouse_moving = now - self.mouse_moved_at < MOUSE_QUIET
        self.keyboard_active = idle < 0.3 and not mouse_moving and not caressing

        moving = min(1.0, abs(body.vx) / 200.0 + (0.0 if body.grounded else 1.0))
        self.drives.update(dt, self.prof, self.asleep, moving, self.emotion.arousal,
                           self.activity == "AWAY", engaged=self.activity in ("PROGRAMMING", "DESIGNING"),
                           preso=self.castigo.dentro, visitado=self.castigo.visita > 0.5)
        self.care.tick(dt)
        self.castigo.tick_lento(dt)
        if caressing:
            self.pet.clear_drama()
            self.drives.stimulate("caress", dt)
            self.drives.touched("caress", dt)
            self.memory.on_interaction()
            self.cognitive.observe_interaction("caress", reward=0.2 * dt)
            if int(now * 2) != getattr(self, "_last_caress_fx", -1):
                self._last_caress_fx = int(now * 2)
                self.pet.emit_particles("hearts", 2)

        intensities = self.senses.update(
            self.activity,
            idle,
            self.drives.channels(),
            caressing,
            mouse_moving,
            audio_level=self._audio_state.get("level", 0.0) if self.perms.get("ouvir_audio", True) else 0.0,
            audio_beat=self._audio_state.get("beat", 0.0) if self.perms.get("ouvir_audio", True) else 0.0,
        )
        dist = math.hypot(cursor[0] - body.x, cursor[1] - body.y)
        approaching = (self.prev_pet_dist is not None and dist < 220
                       and dt > 0 and (self.prev_pet_dist - dist) / dt > 500)
        self.prev_pet_dist = dist
        self.conditioning.set_cue("PRESS", st.pressing, now)
        self.conditioning.set_cue("APPROACH", approaching, now)
        self.conditioning.set_cue("PLACA", self.castigo.perto_da_placa(body), now)
        self.conditioning.tick(now)
        intensities["ANTICIPATE"] = self.conditioning.strength()
        intensities["ANTECIPA_PLACA"] = self.conditioning.strength(cues=("PLACA",))
        ball_xy = (self.ball.body.x, self.ball.body.y)
        taken, near = self.toy_tracker.update(ball_xy, (body.x, body.y), self.ball.handled_by_user(now))
        if taken and self.perms["bolinha"] and not self.ball_stored:
            self.senses.kick("TOY_TAKEN", 0.9)
        intensities["TOY_NEAR"] = near if self.perms["bolinha"] and not self.ball_stored else 0.0
        intensities["PEDIDO"] = self.mesa.intensidade_pedido(now)
        intensities.update(self.castigo.sinais(body))
        intensities["RECUSA"] = self.pulso_recusa
        self.pulso_recusa = 0.0
        hour_now = datetime.now().hour
        intensities["MADRUGADA"] = 0.75 if 0 <= hour_now <= 5 else 0.0
        any_game = bool(
            (self.brick_game and self.brick_game.isVisible())
            or (self.slingshot_game and self.slingshot_game.isVisible())
            or (self.bughunt_game and self.bughunt_game.isVisible())
        )
        if any_game:
            self._sensory_pulses["JOGO_ATIVO"] = 0.85
        for p_key in list(self._sensory_pulses.keys()):
            val = float(self._sensory_pulses[p_key])
            intensities[p_key] = max(0.0, min(1.0, val))
            self._sensory_pulses[p_key] = max(0.0, val - dt * 0.35)
        total_ms = min(1000, max(1, round(dt * 1000)))
        while total_ms > 0:
            chunk = min(100, total_ms)
            self.brain.stimulate(intensities)
            self.brain.step(chunk)
            total_ms -= chunk
        self.intensities = intensities
        motor = self.brain.motor_activity()
        st.tone.update(motor, dt)

        change = self.protest_ctl.tick(dt, st.tone, self.prof, caressing, now)
        if change:
            self.protest_ctl.on_stage(*change)
        sad_change = self.sad_ctl.tick(dt, st.tone, self.prof, caressing, now,
                                       self.drives.channels()["LONELY"])
        if sad_change:
            self.sad_ctl.on_stage(*sad_change)
        if self.asleep:
            st.protest_stage = 0
        elif self.protest.stage:
            st.protest_stage = self.protest.stage
        else:
            st.protest_stage = 3 if self.sad.stage >= 2 else 0
        if self.poke_probe and now >= self.poke_probe[0]:
            self.poke_reflex(motor["CHEER"] - self.poke_probe[1])

        reward = 0.0
        if self.perms["carinho"] and not self.protest.stage:
            if caressing:
                reward += CARESS_REWARD
            if self.mischief_ctl.penalty_active(now):
                reward += DISMISS_PENALTY
        reward += self.castigo.punicao(now)
        self.brain.learn(reward, dt, self.prof["learn_rate"])

        if self.in_flight:
            if body.grounded:
                self.in_flight = False
            else:
                rates = self.brain.pool_rates()
                reflex, hz = max(
                    (("feliz", rates["PLAYFUL"]), ("assustado", rates["ALERT"]), ("bravo", rates["FRUSTRATION"])),
                    key=lambda item: item[1],
                )
                if hz < REFLEX_MIN_HZ:
                    reflex = "feliz"
                self.emotion.force(reflex, 0.3, now, PRIORITY["voo"])
        if caressing:
            self.emotion.force("contente", 0.5, now, PRIORITY["carinho"])
            self.timeline.note_interaction(dt)

        self.sleep.tick(now, body, self.in_flight, self.protest.stage, self.behavior.mission)
        if self.asleep and not self._was_asleep:
            self._was_asleep = True
            self.cognitive.consolidate_sleep(self.brain)
            self.record_plus_event("sleep_consolidate", detail="Consolidação sináptica no sono")
        elif not self.asleep:
            self._was_asleep = False

        emotion = self.emotion.update(motor, dt, self.prof)
        if self.protest.stage >= 2 and not self.asleep:
            self.emotion.force("bravo", 0.3, now, PRIORITY["protesto"])
            emotion = self.emotion.update(motor, 0.0, self.prof)
        elif self.sad.stage >= 2 and not self.asleep:
            self.emotion.force("triste", 0.3, now, PRIORITY["protesto"])
            emotion = self.emotion.update(motor, 0.0, self.prof)
        self.timeline.note_emotion(emotion, dt)
        self.festa.tick(now, motor, emotion, self.pet.body, self._pode_soltar_fogo(), dt)
        self._atualizar_mesa(now)
        self.memory.tick(now, self.prof["episode_ok"], self.prof["episode_window"])
        st.emotion = emotion
        self.behavior.on_emotion(emotion, time.monotonic())
        if self.duo.active:
            self.duo.think(
                dt,
                body,
                emotion,
                now,
                screens=self.screens(),
                audio_level=self._audio_state.get("level", 0.0) if self.perms.get("ouvir_audio", True) else 0.0,
                audio_beat=self._audio_state.get("beat", 0.0) if self.perms.get("ouvir_audio", True) else 0.0,
                audio_groove=self._audio_state.get("groove", 0.0) if self.perms.get("ouvir_audio", True) else 0.0,
            )

    def frame(self):
        now = time.monotonic()
        dt = min(0.05, max(0.0, now - self.last_frame))
        self.last_frame = now
        if not self.pet.isVisible() or self.paused or self.wiping:
            return

        if self.perms.get("ouvir_audio", True):
            raw_aud = self.audio_listener.snapshot()
            st_aud = self.audio_analyzer.update(
                raw_aud.get("devices", []),
                dt,
                now,
                suppress_self=self.sound.is_playing(now),
            )
            self._audio_state = st_aud
            self.pet.set_audio_level(st_aud["level"], st_aud["beat"], st_aud["groove"])
            if (
                st_aud["beat_hit"]
                and st_aud["groove"] >= 0.30
                and self.pet.audio_dance_enabled
                and not self.asleep
                and not self.castigo.dentro
                and (now - self._last_audio_note_t) >= 0.95
            ):
                self._last_audio_note_t = now
                self.pet.emit_particles("notes", 1)
            if (
                st_aud["loud_spike"]
                and not self.asleep
                and not self.castigo.dentro
                and not self.pet.body.held
            ):
                self.senses.kick("MOTION", 0.55)
                if self.pet.body.grounded:
                    self.pet.body.jump(0.0, -210.0)
                self.pet.emit_particles("sparks", 4)
        else:
            self.audio_analyzer.reset()
            self._audio_state = self.audio_analyzer.state()
            self.pet.set_audio_level(0.0, 0.0, 0.0)

        raw_screens = self.screens()
        if len(raw_screens) <= 1:
            bounds = self.bounds()
            screens = [bounds]
        else:
            screens = raw_screens
            bounds = screen_for_point(self.pet.body.x, self.pet.body.y, screens)
        cursor = cursor_pos()
        body = self.pet.body
        motores = self.brain.motor_activity()
        jp_ev = self.jetpack.tick(
            dt,
            now,
            body,
            bounds,
            screens=screens,
            platforms=self.platforms,
            cursor=cursor,
            equipped=self.has_jetpack(),
            mobility_mode=self.behavior.mobility_mode,
            emotion=self.pet_state.emotion,
            drive=self.pet_state.tone.drive(),
            wander_hz=motores.get("WANDER", 0.0),
            cheer_hz=motores.get("CHEER", 0.0),
            asleep=self.asleep,
            blocked=(self.castigo.dentro or self.mesa.sentado or self.hide_ctl.hidden or self.fullscreen),
        )
        self.pet.jetpack_thrust = self.jetpack.thrust
        if self.jetpack.thrust > 0.12:
            self.pet.emit_jetpack_exhaust(self.jetpack.thrust)
        if jp_ev and jp_ev["action"] == "takeoff":
            self.sound.play("jetpack")
            self.record_plus_event("jetpack_flight", detail=f"Voo autônomo ({jp_ev['mode']})")
            self.cognitive.observe_interaction("jetpack_flight", reward=0.5)
            self.say(jp_ev["comment"], icon="🚀", duration=4.2)
        cur_sidx = screen_index_for_point(body.x, body.y, screens)
        want_step_jump = False
        if len(screens) > 1:
            if self.behavior.travel_target_screen is not None and self.behavior.travel_target_screen != cur_sidx:
                want_step_jump = True
            elif self.behavior.mission is not None:
                want_step_jump = True
            elif self.behavior.target_x is not None and screen_index_for_point(self.behavior.target_x, body.y, screens) != cur_sidx:
                want_step_jump = True
            elif self.pet.is_cursor_chasing(now) and screen_index_for_point(cursor[0], cursor[1], screens) != cur_sidx:
                want_step_jump = True
        if not self.hide_ctl.hidden:
            body.step(dt, bounds, self.platforms, screens=screens, allow_step_jump=want_step_jump)
        new_sidx = screen_index_for_point(body.x, body.y, screens)
        if new_sidx != self._last_screen_idx:
            self._last_screen_idx = new_sidx
            self.pet.emit_particles("stars", 6)
            self.drives.stimulate("novelty")
            if self.debugging():
                log(f"[telas] {self.nome} foi para a tela {new_sidx + 1}")
        bounds = screens[new_sidx]
        if self.pet.is_cursor_chasing(now) and not body.held and not self.asleep:
            dx = cursor[0] - body.x
            dy = cursor[1] - body.y
            dist_c = math.hypot(dx, dy)
            if dist_c > 34.0:
                body.vx += (dx / dist_c) * 900.0 * dt
                body.vx = max(-420.0, min(420.0, body.vx))
                if dy < -45.0 and body.grounded:
                    body.jump(0.0, -340.0)
        if not body.held and self.mesa.pin(body, now) == "arrancado":
            self.arrancar_notebook(now)
        speed = max(body.pop_impacts(), default=0.0)
        if speed >= HARD_IMPACT and now - self.last_impact >= IMPACT_COOLDOWN:
            self.last_impact = now
            self.senses.impact(min(1.0, 0.3 + (speed - HARD_IMPACT) / 1500.0))
            if self.asleep:
                self.sleep.wake(startled=True)
            if speed >= DIZZY_IMPACT:
                self.pet_state.dizzy_until = now + DIZZY_SECONDS
        self.behavior.canto = motores["CANTO"] >= LIMIAR_CANTO_HZ
        if not self.hide_ctl.hidden:
            self.behavior.tick(dt, now, cursor, bounds, self.prof, self.platforms, screens=screens)
        if self.behavior.pending_portal_target is not None:
            dst_idx, tx, ty = self.behavior.pending_portal_target
            self.behavior.pending_portal_target = None
            self._move_pet_via_portal(tx, ty, dst_idx=dst_idx)
        hide_ev = self.hide_ctl.tick(
            now,
            int(self.pet.winId()),
            body,
            cursor,
            bounds,
            self._exclude_hwnds(),
            emotion=self.pet_state.emotion,
            protest_stage=self.protest.stage,
            ninja_active=(now < self.pet._ninja_until),
            hide_motor_hz=motores.get("HIDE_BEHIND", 0.0),
            allow_hide=bool(self.perms.get("esconder_janelas", True)),
            asleep=self.asleep,
            blocked=(self.castigo.dentro or self.mesa.sentado or self.fullscreen),
            flying=(self.jetpack.flying or self.jetpack.landing),
            dt=dt,
            infos=self.monitor_infos(),
        )
        if hide_ev and hide_ev["action"] == "entered":
            self.cognitive.observe_hide_behind(hide_ev.get("app", ""))
            self.speech_bubble.hide()
        elif hide_ev and hide_ev["action"] == "exited":
            self.say("Achou! Voltei pra frente!", icon="👀", duration=3.5)
        if not self.hide_ctl.hidden:
            cp_ev = self.cursor_play.tick(
                now,
                body,
                cursor,
                self.cursor_vel,
                cursor_poke_hz=motores.get("CURSOR_POKE", 0.0),
                emotion=self.pet_state.emotion,
                allow_visual=bool(self.perms.get("interagir_cursor", True)),
                allow_real_nudge=bool(self.perms.get("brincar_cursor_real", False)),
                idle_seconds=self.idle_seconds,
                keyboard_active=self.keyboard_active,
                fullscreen=self.fullscreen,
                gaming=(self.activity == "GAMING"),
                asleep=self.asleep,
                blocked=(self.castigo.dentro or self.mesa.sentado),
            )
            if cp_ev:
                self._sensory_pulses["CURSOR_PLAY"] = max(self._sensory_pulses["CURSOR_PLAY"], cp_ev["sensory"])
                self.cognitive.observe_cursor_play()
                self.pet.emit_particles("stars", 4)
                if cp_ev.get("comment"):
                    self.say(cp_ev["comment"], icon="🖱", duration=4.0)
        castigo_bounds = bounds
        if self.castigo.plaquinha is not None:
            px = self.castigo.plaquinha.x() + self.castigo.plaquinha.width() / 2.0
            py = self.castigo.plaquinha.y() + self.castigo.plaquinha.height() / 2.0
            castigo_bounds = screen_for_point(px, py, screens)
        self.castigo.act(now, body, castigo_bounds, cursor, self.pet_state, motores, asleep=self.asleep)
        preso = self.castigo.dentro
        if self.protest.stage == 0:
            self.sad_ctl.carry(now, self.asleep or preso)
        else:
            self.sad_ctl.drop_sign()
        self.protest_ctl.carry(now, self.asleep or preso)
        self.ball.step(dt, bounds, screens=screens)
        self.revolucao.tick(
            now, dt, bounds, cursor, self.cursor_vel, self.pet.body, self.pet.isVisible(),
            revoltado=self.protest.stage == 4 and not self.asleep and not preso and self.pet.isVisible(),
            papel_hz=motores["PAPEL"],
            obstaculos=self._obstaculos_da_mesa(),
            screens=screens,
        )
        if self._prev_cursor is not None and now > self._prev_cursor_t:
            k = now - self._prev_cursor_t
            self.cursor_vel = ((cursor[0] - self._prev_cursor[0]) / k, (cursor[1] - self._prev_cursor[1]) / k)
        self._prev_cursor, self._prev_cursor_t = cursor, now
        self.last_cursor_push = push_from_cursor(self.ball, cursor, self.cursor_vel, now, self.last_cursor_push)
        bounce_off(self.ball, [(g.x(), g.y(), g.width(), g.height())
                               for g in (t.geometry() for t in self.mischief.things if not t.carried)])
        self.behavior.toy = (self.ball.body.x, self.ball.body.y) if self.ball.isVisible() else None
        self.mischief.tick(dt, bounds[3], screens=screens)
        self.pet.animate(now)
        self.speech_bubble.follow(
            body.x,
            body.y,
            screens,
            now,
            pet_visible=self.pet.isVisible(),
            hidden_behind=self.hide_ctl.hidden,
        )
        if self.duo.active:
            self.duo.frame(dt, bounds, self.platforms, body, self.ball.body, self.ball.isVisible(), now, screens=screens)
        self.maybe_mischief(now, dt, bounds, cursor, motores, screens=screens)
        self._adapt_frame_rate(now, body)

    def _adapt_frame_rate(self, now: float, body):
        ft = getattr(self, "frame_timer", None)
        if ft is None:
            return
        active = (
            body.held
            or not body.grounded
            or abs(body.vx) > 4.0
            or abs(body.vy) > 4.0
            or self.jetpack.flying
            or self.jetpack.landing
            or self.duo.active
            or bool(self.revolucao.papeis)
            or (self.ball.isVisible() and (abs(self.ball.body.vx) > 4.0 or abs(self.ball.body.vy) > 4.0))
            or now < getattr(self.pet, "_dance_until", 0.0)
            or now < getattr(self.pet, "_ninja_until", 0.0)
            or now < getattr(self.pet, "_portal_until", 0.0)
            or self.pet.is_cursor_chasing(now)
        )
        want_ms = 50 if (self.asleep or self.hide_ctl.hidden or not self.pet.isVisible() or not active) else 16
        if ft.interval() != want_ms:
            ft.setInterval(want_ms)

    def _atualizar_mesa(self, now):
        rates = self.brain.pool_rates()
        motores = self.brain.motor_activity()
        pode_sentar = (not self.asleep and self.pet.body.grounded and not self.pet.body.held
                       and not self.behavior.mission and not self.in_flight
                       and not self.castigo.dentro and self.castigo.fuga is None)
        self.mesa.tick(now, rates, motores["SENTAR"], pode_sentar, self.behavior.play)
        self.pet_state.at_desk = self.mesa.sentado
        self.pet_state.desk_top = self.mesa.caderno.y() if self.mesa.sentado else None
        self.behavior.play_pull = pull(rates)
        if self.mesa.pop_recusa():
            self.pulso_recusa = min(1.0, 0.4 + 0.2 * self.mesa.pedidos_recentes())
            if self.debugging():
                log(f"[notebook] recusou o pedido (pedidos recentes: {self.mesa.pedidos_recentes()})")

    def _pode_soltar_fogo(self):
        return self.perms["fogos"] and not self.asleep and self.pet.isVisible()

    def _obstaculos_da_mesa(self):
        return [(g.x(), g.y(), g.width(), g.height())
                for g in (t.geometry() for t in self.mischief.things if not t.carried)]

    def maybe_mischief(self, now, dt, bounds, cursor, motores, screens=None):
        if self.castigo.dentro:
            return
        self.mischief_ctl.maybe_act(
            now, dt, bounds, cursor, self.pet.body, motores=motores,
            activity=self.activity, emotion=self.pet_state.emotion, perms=self.perms, prof=self.prof,
            fullscreen=self.fullscreen, asleep=self.asleep, protest_stage=self.protest.stage,
            working=self.activity in ("PROGRAMMING", "DESIGNING") and not self.mesa.sentado,
            screens=screens,
        )


    def open_plus_hub(self, tab_index: int = 0):
        if self.plus_hub is not None and self.plus_hub.isVisible():
            self.plus_hub.tabs.setCurrentIndex(tab_index)
            self.plus_hub.refresh_all()
            self.plus_hub.raise_()
            return
        self.plus_hub = PlusHubDialog(self, initial_tab=tab_index)
        self.plus_hub.show()

    def open_brick_game(self):
        if self.brick_game is not None and self.brick_game.isVisible():
            self.brick_game.raise_()
            return
        recs = self.routine.setdefault("arcade_records", {})
        best = int(recs.get(f"brick_{self.pet_id}", 0))
        self.brick_game = BrickGameWindow(self.pet.aparencia, self.nome, best, on_sfx=self.sound.play)
        self.brick_game.brick_hit.connect(lambda _s: self.record_plus_event("game_brick"))
        self.brick_game.level_won.connect(lambda _s: self.record_plus_event("game_win", detail="Venceu fase Quebra-blocos"))

        def _on_close(new_best):
            recs[f"brick_{self.pet_id}"] = max(best, int(new_best))
            self.save_plus_state()

        self.brick_game.game_closed.connect(_on_close)
        self.brick_game.show()

    def open_slingshot(self):
        if self.slingshot_game is not None and self.slingshot_game.isVisible():
            self.slingshot_game.raise_()
            return
        recs = self.routine.setdefault("arcade_records", {})
        best = int(recs.get(f"slingshot_{self.pet_id}", 0))
        self.slingshot_game = SlingshotGameWindow(
            self.pet.aparencia,
            self.nome,
            best,
            on_sfx=self.sound.play,
            pet_id=self.pet_id,
            hd_art=self.pet.hd_art_enabled,
            art_dir=self.paths.art,
            screen_rect=self.current_screen_bounds(),
        )
        self.slingshot_game.target_hit.connect(lambda _s: self.record_plus_event("slingshot_hit"))
        self.slingshot_game.level_won.connect(lambda _s: self.record_plus_event("slingshot_win", detail="Venceu fase Estilingue"))

        def _on_close(new_best):
            recs[f"slingshot_{self.pet_id}"] = max(best, int(new_best))
            self.save_plus_state()

        self.slingshot_game.game_closed.connect(_on_close)
        self.slingshot_game.show()

    def open_bughunt(self):
        if self.bughunt_game is not None and self.bughunt_game.isVisible():
            self.bughunt_game.raise_()
            return
        self._sensory_pulses["JOGO_ATIVO"] = 1.0
        self.bughunt_game = BugHuntWindow(
            self.pet.aparencia,
            self.nome,
            on_sfx=self.sound.play,
            screen_rect=self.current_screen_bounds(),
        )
        self.bughunt_game.bug_caught.connect(lambda _pts: self.record_plus_event("bug_caught", detail="Bug capturado"))

        def _on_done(score, caught):
            self.cognitive.observe_interaction("bughunt", reward=min(1.0, caught / 10.0))
            recs = self.routine.setdefault("arcade_records", {})
            recs[f"bughunt_{self.pet_id}"] = max(int(recs.get(f"bughunt_{self.pet_id}", 0)), int(score))
            self.save_plus_state()
            self.bughunt_game = None

        self.bughunt_game.game_finished.connect(_on_done)
        self.bughunt_game.show()

    def open_standby(self):
        if self.standby_window is not None and self.standby_window.isVisible():
            self.standby_window.raise_()
            return
        bs = self.brain.brain_stats()
        quote = smart_commentary(self.pet_id, self.activity, self.pet_state.emotion, self.cognitive)
        status = f"{self.nome} · QI {self.cognitive.iq_score()} ({self.cognitive.cognitive_stage()}) · {bs['synapses']:,} sinapses".replace(",", ".")
        self.standby_window = StandbyScreenWindow(self.nome, self.pet.aparencia, initial_quote=quote, status_line=status)

        def _on_action(act):
            if act == "caress":
                self.perform_care("snack")
            elif act == "joke":
                j = self.trigger_joke()
                if self.standby_window:
                    self.standby_window.set_quote(j["texto"])
            elif act == "dance":
                self.trigger_dance()
            elif act == "roulette":
                r = self.trigger_roulette()
                if self.standby_window:
                    self.standby_window.set_quote(f"{r['title']} — {r['message']}")

        self.standby_window.action_triggered.connect(_on_action)
        self.standby_window.closed.connect(lambda: setattr(self, "standby_window", None))
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            self.standby_window.resize(800, 600)
            self.standby_window.show()
        else:
            sl, st, _sr, _sb = self.current_screen_bounds()
            self.standby_window.move(int(sl), int(st))
            self.standby_window.showFullScreen()

    def trigger_dance(self):
        self.pet.clear_drama()
        self.pet.start_dance(5.5)
        self.sound.play("dance")
        self._sensory_pulses["HUMOR"] = 0.95
        self.emotion.force("feliz", 4.0, time.monotonic(), PRIORITY["carinho"])
        self.cognitive.observe_interaction("dance", reward=0.6)
        self.record_plus_event("show_anim", detail="Show de Dança & Karaokê")

    def trigger_ninja(self):
        self.pet.clear_drama()
        self.pet.start_ninja(4.5)
        self.sound.play("ninja")
        self._sensory_pulses["HUMOR"] = 0.85
        self.cognitive.observe_interaction("ninja", reward=0.5)
        self.record_plus_event("show_anim", detail="Modo Ninja")

    def trigger_drama(self):
        self.pet.start_drama(6.0)
        self.sound.play("drama")
        self._sensory_pulses["HUMOR"] = 0.8
        self.emotion.force("dramatico", 4.5, time.monotonic(), PRIORITY["carinho"])
        self.cognitive.observe_interaction("drama", reward=0.5)
        self.record_plus_event("show_anim", detail="Fingiu de Morto (Drama)")

    def trigger_cursor_chase(self):
        self.pet.clear_drama()
        self.pet.start_cursor_chase(7.0)
        self.sound.play("launch")
        self._sensory_pulses["JOGO_ATIVO"] = 0.9
        self.cognitive.observe_interaction("poke", reward=0.4)
        self.record_plus_event("show_anim", detail="Perseguindo Cursor")

    def trigger_joke(self, style: str | None = None) -> dict:
        res = tell_joke(self.pet_id, self.cognitive, style=style)
        self._last_joke_style = res["estilo"]
        self._sensory_pulses["HUMOR"] = 0.9
        self.pet.emit_particles("stars", 6)
        self.sound.play("caress")
        self.record_plus_event("joke", detail=f"Piada ({res['estilo']})")
        if self.tray and self.tray.icon:
            self.tray.icon.showMessage(f"{self.nome} · Piada", res["texto"], QSystemTrayIcon.Information, 4500)
        self.say(res["texto"], icon="😄", duration=5.5)
        return res

    def give_joke_feedback(self, positive: bool):
        self.cognitive.record_feedback(self._last_joke_style, 0.85 if positive else -0.75)
        self.brain.learn(0.35 if positive else -0.25, 1.0, self.prof["learn_rate"])
        if positive:
            self.pet.emit_particles("hearts", 8)
            self.sound.play("caress")
        self.save_plus_state()

    def trigger_roulette(self) -> dict:
        res = spin_chaos_wheel(self.pet_id, self.cognitive)
        self.sound.play("roulette")
        self._sensory_pulses["HUMOR"] = 1.0
        self.record_plus_event("roulette", detail=res["title"])
        act = res["action"]
        if act == "dance":
            self.trigger_dance()
        elif act == "ninja":
            self.trigger_ninja()
        elif act == "drama":
            self.trigger_drama()
        elif act == "fireworks":
            self.festa.fogos.launch(self.pet.body.x, self.pet.body.y - 40)
        elif act == "random_accessory":
            unlocked = ["oculos", "gravata", "laco", "barba", "faixa", "elmo_viking"] + self.progression.unlocked_accessories()
            chosen = random.choice(unlocked)
            ap = aparencia_para_dict(self.pet.aparencia)
            accs = dict(ap.get("acessorios", {}))
            accs[chosen] = accs.get(chosen, "#ffd54f")
            ap["acessorios"] = accs
            self.apply_custom_appearance(ap)
        elif act == "bughunt":
            self.open_bughunt()
        if self.tray and self.tray.icon:
            self.tray.icon.showMessage(f"Roleta · {res['title']}", res["message"], QSystemTrayIcon.Information, 4500)
        return res

    def execute_trick_action(self, action: str, response: str = ""):
        self._sensory_pulses["TRUQUE"] = 1.0
        self.record_plus_event("trick", detail=f"Truque: {action}")
        if action == "dance":
            self.trigger_dance()
        elif action == "ninja":
            self.trigger_ninja()
        elif action == "drama":
            self.trigger_drama()
        elif action == "fireworks":
            self.festa.fogos.launch(self.pet.body.x, self.pet.body.y - 40)
        elif action == "joke":
            self.trigger_joke()
        elif action == "spin":
            self.pet.body.omega += 480.0
            if self.pet.body.grounded:
                self.pet.body.jump(0.0, -320.0)
        elif action == "caress":
            self.pet.emit_particles("hearts", 10)
            self.sound.play("caress")
        if response and self.tray and self.tray.icon:
            self.tray.icon.showMessage(f"{self.nome} · Truque!", response, QSystemTrayIcon.Information, 3500)

    def consolidate_brain_now(self) -> dict:
        res = self.cognitive.consolidate_sleep(self.brain)
        self._sensory_pulses["CONQUISTA"] = 0.85
        self.record_plus_event("sleep_consolidate", detail=f"Consolidação #{res['consolidations']}")
        self.pet.emit_particles("stars", 10)
        self.sound.play("achievement")
        self.save()
        return res

    def update_lockscreen_wallpaper(self, apply_os: bool = True, async_apply: bool = False) -> tuple[bool, str, str]:
        bs = self.brain.brain_stats()
        quote = smart_commentary(self.pet_id, self.activity, self.pet_state.emotion, self.cognitive)
        img_path = render_lockscreen_image(
            self.paths.lockscreen_image,
            pet_name=self.nome,
            aparencia=self.pet.aparencia,
            emotion=self.pet_state.emotion,
            quote=quote,
            iq=self.cognitive.iq_score(),
            stage=self.cognitive.cognitive_stage(),
            level=self.progression.level,
            neurons=bs["neurons"],
            synapses=bs["synapses"],
        )
        if not apply_os:
            return True, f"Prévia da tela bloqueada gerada em {img_path.name}", str(img_path)
        if async_apply:
            threading.Thread(
                target=apply_windows_lockscreen_wallpaper,
                args=(img_path,),
                name="lockscreen-worker",
                daemon=True,
            ).start()
            return True, "Atualizando tela de bloqueio em segundo plano...", str(img_path)
        ok, msg = apply_windows_lockscreen_wallpaper(img_path)
        return ok, msg, str(img_path)

    def get_horoscope_text(self) -> str:
        return horoscope(self.pet_id, cognitive=self.cognitive)

    def get_advice_text(self) -> str:
        return absurd_advice(self.pet_id, cognitive=self.cognitive)

    def toggle_duo(self, buddy_id: str | None = None):
        if self.duo.active and buddy_id is None:
            self.duo.stop()
            return False
        if not buddy_id:
            candidates = [pid for pid, _ in config.list_pets(self.paths) if pid != self.pet_id]
            if not candidates:
                return False
            buddy_id = candidates[0]
        ok = self.duo.start(buddy_id, self.bounds(), visible=self.pet.isVisible(), hd_art=self.pet.hd_art_enabled)
        if ok:
            self.record_plus_event("duo_start", detail=f"Modo Duo com {buddy_id}")
            self.sound.play("achievement")
        return ok

    def perform_care(self, action: str):
        msg = self.care.act(action)
        if msg:
            self.drives.stimulate("caress", 0.5)
            self.emotion.force("contente", 2.0, time.monotonic(), PRIORITY["carinho"])
            self.pet.emit_particles("hearts", 6)
            self.sound.play("care")
            self.record_plus_event("care", detail=msg)
            self.save_plus_state()
        return msg

    def apply_custom_appearance(self, ap_dict: dict):
        self.pet.aparencia = aparencia_de(ap_dict)
        self.pet.update()
        write_json(self.pet_paths.appearance, aparencia_para_dict(self.pet.aparencia))

    def record_plus_event(self, event_name: str, count: int = 1, detail: str = "") -> dict:
        res = self.progression.record_event(event_name, count=count, detail=detail)
        if res.get("leveled_up") or res.get("new_achievements") or res.get("completed_missions"):
            self._sensory_pulses["CONQUISTA"] = 1.0
            self.pet.emit_particles("stars", 12)
            self.sound.play("achievement")
            if self.tray and self.tray.icon:
                notes = [a["titulo"] for a in res.get("new_achievements", [])]
                notes += [f"Missão: {m['titulo']}" for m in res.get("completed_missions", [])]
                if res.get("leveled_up"):
                    notes.insert(0, f"Nível {res['level']}!")
                self.tray.icon.showMessage(
                    f"{config.APP_NOME} · {self.nome}", " • ".join(notes), QSystemTrayIcon.Information, 3500
                )
        return res

    def save_plus_state(self):
        if self.wiping:
            return
        try:
            self.pet_paths.base.mkdir(parents=True, exist_ok=True)
            write_json(self.pet_paths.care, self.care.snapshot())
            self.progression.save()
            self.cognitive.save()
            write_json(self.paths.routine, self.routine)
            write_json(self.paths.plus_prefs, self.plus_prefs)
        except Exception as err:
            log(f"[plus] erro ao salvar estado extra: {err}")

    def build_unified_bundle(self, scope: str = "full") -> dict:
        self.save()
        return export_bundle(
            pet_id=self.pet_id,
            memory_dir=self.pet_paths.base,
            origin="pc",
            pet_definition=self.pet_def,
            appearance=aparencia_para_dict(self.pet.aparencia),
            progression=self.progression.to_dict(),
            care=self.care.snapshot(),
            routine=self.routine,
            custom_pets=list_custom_pets(self.paths.writable_pets) if scope == "full" else {},
            scope=scope,
        )

    def restore_unified_bundle(self, bundle: dict):
        for cid, cdef in (bundle.get("custom_pets") or {}).items():
            try:
                save_custom_pet(self.paths.writable_pets, cid, cdef)
            except Exception as err:
                log(f"[restore] erro ao salvar pet customizado {cid!r}: {err}")
        target_id = bundle["pet_id"]
        is_current = target_id == self.pet_id
        target_paths = self.pet_paths if is_current else self.paths.pet(target_id)
        if bundle.get("brain_files"):
            apply_brain_files_atomic(target_paths.base, bundle["brain_files"], merge=True)
        if bundle.get("appearance"):
            write_json(target_paths.appearance, bundle["appearance"])
            if is_current:
                self.pet.aparencia = aparencia_de(bundle["appearance"])
        if bundle.get("care"):
            write_json(target_paths.care, bundle["care"])
            if is_current:
                self.care = CareState(bundle["care"])
        if bundle.get("progression"):
            prog_obj = ProgressionState(target_paths.progression, raw=bundle["progression"])
            prog_obj.save()
            if is_current:
                self.progression = prog_obj
        if bundle.get("routine"):
            self.routine.update(bundle["routine"])
            write_json(self.paths.routine, self.routine)
        if is_current:
            self.brain.load(str(self.state_file))
            self.drives.load(self.pet_paths.drives, self.prof)
            self.memory.load()
            self.conditioning.load()
            self.protest.load(self.prof)
            self.sad.load(self.prof)
            self.castigo.recarregar()
            self.cognitive.load()
            self.pet.update()
