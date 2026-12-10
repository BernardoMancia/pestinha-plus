import json
import math
import random
import threading
import time
from datetime import datetime
from pathlib import Path

from pestinha.config import PROFILES
from pestinha.core.ai_chat import (
    LOCAL_MODEL_PROFILES,
    PetChatSession,
    discover_local_models,
)
from pestinha.core.autonomy import AutonomyEngine, normalize_autonomy_level
from pestinha.core.care_state import CareState
from pestinha.core.cognitive_brain import CognitiveBrain
from pestinha.core.comedy_engine import absurd_advice, horoscope, smart_commentary, spin_chaos_wheel, tell_joke
from pestinha.core.conditioning import Conditioning
from pestinha.core.emotion import EYE_SHAPES, EmotionState
from pestinha.core.emotion_debug import build_emotion_debug_report, format_emotion_debug_text
from pestinha.core.episodic import EpisodicMemory
from pestinha.core.expression_planner import ProceduralExpressionComposer, normalize_initiative_mode
from pestinha.core.homeostasis import Drives
from pestinha.core.interactive_cards import build_custom_poll, generate_interactive_card, resolve_card_choice
from pestinha.core.inventory import PetInventory
from pestinha.core.meme_engine import MemeEngine
from pestinha.core.music_composer import compose_polyphonic_track
from pestinha.core.self_identity import AutonomousPreferenceEngine
from pestinha.core.self_module_forge import PetSandboxAPI, SelfModuleForge
from pestinha.core.vector_memory import SemanticVectorMemory
from pestinha.core.lan_sync import (
    LanSyncServer,
    encode_qr_matrix,
    parse_pairing_input,
    pull_bundle_from_peer,
    send_bundle_to_peer,
    sync_bundle_with_peer,
)
from pestinha.core.minigames import JokenpoModel, QuizReflexModel
from pestinha.core.motor import MotorTone
from pestinha.core.nervous_system import LIFBrain
from pestinha.core.pet_computer import (
    DailyReportStore,
    build_daily_report,
    compose_melody,
    evaluate_system_health,
    fetch_quotes_brl,
    fetch_weather_open_meteo,
    parse_and_run_command,
    search_city_open_meteo,
)
from pestinha.core.pet_studio import (
    build_pet_definition,
    delete_custom_pet,
    list_custom_pets,
    save_custom_pet,
)
from pestinha.core.progression import ProgressionState
from pestinha.core.protesto import STAGE_NAMES, Protesto
from pestinha.core.shop import NOTEBOOK_THEMES, PetShopState
from pestinha.core.unified_backup import (
    apply_brain_files_atomic,
    export_bundle,
    recover_interrupted_atomic_apply,
    validate_bundle,
)
from pestinha.store import read_json, write_json

_CHAT_SESSIONS: dict[str, PetChatSession] = {}
_JOKENPO_SESSIONS: dict[str, JokenpoModel] = {}
_QUIZ_SESSIONS: dict[str, QuizReflexModel] = {}
_LAN_LOCK = threading.Lock()
_LAN_SERVER: LanSyncServer | None = None
_LAN_LAST_RECEIVED: dict | None = None
_LIVE_LOCK = threading.RLock()
_LIVE_BRAINS: dict[str, "AndroidBrain"] = {}


def _mem_key(memory_dir) -> str:
    try:
        return str(Path(memory_dir).resolve())
    except OSError:
        return str(memory_dir)


def _live_for(memory_dir) -> "AndroidBrain | None":
    return _LIVE_BRAINS.get(_mem_key(memory_dir))


class AndroidBrain:
    def __init__(self, memory_dir, definition, ram_profile="android_low"):
        pet = json.loads(definition)
        self.definition = pet
        self.name = pet["nome"]
        self.custom_phrases = pet.get("frases") if isinstance(pet.get("frases"), list) else None
        self.root = Path(memory_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        recover_interrupted_atomic_apply(self.root.parent)
        self._key = _mem_key(self.root)
        self.prof = dict(PROFILES["normal"])
        self.pet_id = str(pet.get("id") or self.root.name or "bryan")
        req_prof = str(ram_profile or "android_low").strip().lower()
        self.ram_profile = "android_8gb" if req_prof == "android_8gb" else "android_low"
        self._write_cartazes(pet)
        self._load_subsystems()
        self._last_routine_at = 0.0
        self._next_evolve_at = 600.0
        self.gaming = False
        self.events = {}
        self.asleep = False
        self.manual_sleep = False
        self.corner = False
        self.corner_until = 0
        self.rancor = 0.0
        self.context = "livre"
        self.notebook = False
        self.mischief = False
        self.as_fast = False
        self.last_touch = time.monotonic()
        self.elapsed = 0.0
        self.next_mischief = 120.0
        self.action_id = 0
        self.action = None
        self.last_sign = 0
        self.last_result = ""
        self.last_activity = {}
        self.last_channels = {}
        self.pending_thing = None
        self.pending_since = 0
        self.dragging = False
        self.snapshot = {}
        self.paused_at = None
        self._android_dirty = False
        self._last_emotion = "observando"
        self._last_caring = False
        with _LIVE_LOCK:
            _LIVE_BRAINS[self._key] = self

    def _write_cartazes(self, pet):
        if self.name == "Mimir":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nHmpf. Mais tato, menos cutucadas.\n"
                "[manifestacao]\nATÉ UM SÁBIO TEM LIMITES\n"
                "[greve]\nMEU CONSELHO ESTÁ EM GREVE\n"
                "[revolucao]\nPELOS GALHOS DE YGGDRASIL, CHEGA!\n"
                "[castigo]\nJá vi salões mais hospitaleiros em Jotunheim.\n"
                "[saudade]\nHmpf. Até este velho sente falta de companhia.\n"
                "[chorando]\nO salão ficou silencioso demais.\n"
                "[abandonado]\nAs sagas não se contam sozinhas, sabia?\n"
                "[volto]\nFinalmente. Sente-se, temos histórias a contar.\n",
                encoding="utf-8",
            )
        elif self.pet_id == "palacio":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nEi! Cadê meu carinho e minha fatia de pizza?\n"
                "[manifestacao]\nEXIJO PIZZA, MÚSICA E ZERO PUDIM!\n"
                "[greve]\nGREVE DO GUAXINIM PREGUIÇOSO\n"
                "[revolucao]\nREVOLUÇÃO DO D20 E DA CAMISA FLORIDA!\n"
                "[castigo]\nFicar no cantinho sozinho é pior que remédio...\n"
                "[saudade]\nEi... não gosto de ficar sozinho não, volta pra cá!\n"
                "[chorando]\nTô no cantinho sem ninguém pra jogar D&D comigo...\n"
                "[abandonado]\nEsqueceu do seu guaxinim favorito na tela?\n"
                "[volto]\nAÊÊÊ! Bora ouvir música e rir junto!\n",
                encoding="utf-8",
            )
        elif self.pet_id == "lupy":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nEi! Esse celular tá silencioso demais!\n"
                "[manifestacao]\nAUMENTA O SYNTH E SOLTA O BEAT!\n"
                "[greve]\nGREVE DO ESTÚDIO NEON!\n"
                "[revolucao]\nREVOLUÇÃO CIANO 140 BPM!\n"
                "[castigo]\nColocar o DJ no cantinho corta a vibe toda...\n"
                "[saudade]\nO estúdio ficou vazio sem você por aqui...\n"
                "[chorando]\nA juba neon tá fraquinha de saudade...\n"
                "[abandonado]\nDeixou o som no mudo e esqueceu de mim?\n"
                "[volto]\nISSO AÍ! Volta pro estúdio que o drop vai começar!\n",
                encoding="utf-8",
            )
        elif self.pet_id == "dokkie":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nAu! Cadê o cafuné do seu Good Boy?!\n"
                "[manifestacao]\nQUEREMOS BOLINHA E PETISCO JÁ!\n"
                "[greve]\nGREVE DO HUSKY CARENTE!\n"
                "[revolucao]\nREVOLUÇÃO DAS PATINHAS AZUIS!\n"
                "[castigo]\nFicar de castigo murcha minhas orelhinhas...\n"
                "[saudade]\nFiquei esperando na porta da tela por você...\n"
                "[chorando]\nMinhas orelhinhas de husky caíram de saudade...\n"
                "[abandonado]\nEsqueceu do seu Good Boy aqui no canto?\n"
                "[volto]\nAU-AU-AU! VOCÊ VOLTOU! MELHOR DIA DO ANO!\n",
                encoding="utf-8",
            )
        elif self.pet_id == "delphy":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nEi! A chef também precisa de pausa e carinho!\n"
                "[manifestacao]\nEXIJO FILAMENTO SECO, CAFÉ E CARINHO!\n"
                "[greve]\nGREVE NA COZINHA E NO ATELIÊ 3D!\n"
                "[revolucao]\nREVOLUÇÃO DAS RAPOSAS MAKERS!\n"
                "[castigo]\nColocar a chef de castigo atrasa toda a produção...\n"
                "[saudade]\nO ateliê ficou quieto demais sem você...\n"
                "[chorando]\nAté meu chapéu de chef murchou de saudade...\n"
                "[abandonado]\nEsqueceu da sua raposa maker na bancada?\n"
                "[volto]\nOba! Bem-vindo de volta ao ateliê criativo!\n",
                encoding="utf-8",
            )
        elif self.pet_id == "luke":
            (self.root / "cartazes.txt").write_text(
                "[reclamacao]\nEiê! Um abracinho de dragão-anjo não custa nada!\n"
                "[manifestacao]\nQUEREMOS ABRAÇOS, BOLHAS E AMIGOS!\n"
                "[greve]\nGREVE DAS ASINHAS PLUMADAS!\n"
                "[revolucao]\nREVOLUÇÃO FOFA DOS DRAGÕES-ANJO!\n"
                "[castigo]\nFicar no cantinho deixa minhas asinhas caidinhas...\n"
                "[saudade]\nSenti tanta saudade que abracei a borda da tela...\n"
                "[chorando]\nMinhas asinhas ficaram murchinhas esperando você...\n"
                "[abandonado]\nPera... você esqueceu do seu dragãozinho azul?\n"
                "[volto]\nEBAAA! VOCÊ VOLTOU! VEM CÁ GANHAR UM ABRAÇÃO!\n",
                encoding="utf-8",
            )
        elif isinstance(pet.get("cartazes"), list) and pet["cartazes"]:
            cz = [str(x).strip() for x in pet["cartazes"] if str(x).strip()]
            if cz:
                (self.root / "cartazes.txt").write_text(
                    f"[reclamacao]\n{cz[0]}\n[manifestacao]\n{cz[min(1, len(cz)-1)]}\n"
                    f"[greve]\n{cz[min(2, len(cz)-1)]}\n[revolucao]\n{cz[-1]}\n",
                    encoding="utf-8",
                )

    def _load_subsystems(self):
        pet = self.definition
        self.brain = LIFBrain(seed=pet["seed"], temperament=pet.get("temperamento", {}), scale_profile=self.ram_profile)
        self.brain.load(self.root / "nervous.json")
        self.drives = Drives()
        self.drives.load(self.root / "drives.json", self.prof)
        self.emotion = EmotionState()
        self.motor = MotorTone()
        self.conditioning = Conditioning(self.root / "conditioning.json", self.prof["cond_rate"])
        self.conditioning.load()
        self.memory = EpisodicMemory(self.root / "episodes.jsonl", self.root / "preferences.json")
        self.memory.load()
        self.protest = Protesto(self.root / "cartazes.txt", self.root / "protest.json")
        self.protest.load(self.prof)
        self.sad = Protesto(self.root / "cartazes.txt", self.root / "sad_protest.json", "tristeza")
        self.sad_prof = dict(
            self.prof,
            grievance_up=self.prof["sad_up"],
            grievance_down=self.prof["sad_down"],
            stage_up=self.prof["sad_stage_up"],
        )
        self.sad.load(self.sad_prof)
        data = read_json(self.root / "android.json", {})
        self.care = CareState(data.get("care") if isinstance(data, dict) else None)
        self.progression = ProgressionState(self.root / "progression.json")
        self.cognitive = CognitiveBrain(self.root / "cognitive_v3.json", pet_id=self.pet_id)
        self.inventory = PetInventory(self.root / "inventory.json")
        if self.inventory.is_out("laser") and not self.inventory.is_locked("laser"):
            self.inventory.set_out("laser", False, auto=True)
            self.inventory.save()
        self.shop = PetShopState(self.root / "shop.json")
        self.daily_reports = DailyReportStore(self.root / "daily_reports.json")
        self.self_identity = AutonomousPreferenceEngine(self.root / "self_identity.json", pet_id=self.pet_id, seed=pet["seed"])
        self.vector_memory = SemanticVectorMemory(self.root / "vector_rag.db", max_entries=5000)
        self.meme_engine = MemeEngine(self.root / "meme_state.json", memes_dir=self.root / "memes")
        self.module_forge = SelfModuleForge(self.root / "self_modules", index_path=self.root / "self_modules_index.json")
        self.expr_composer = ProceduralExpressionComposer()
        self.initiative_mode = "equilibrado"
        self.autonomy = AutonomyEngine()
        self.autonomy_level = "full"
        self.cards_enabled = True
        self.auto_backpack_enabled = True
        self._last_bp_decide = 0.0
        self._last_auto_decide = 0.0
        self._ball_out = False
        self._ball_since = 0.0
        self._laser_out = False
        self._laser_since = 0.0
        self._notebook_since = 0.0
        self._notebook_auto_until = 0.0
        self._focus_active = False
        counters = data.get("counts", {}) if isinstance(data, dict) else {}
        self.counts = {k: max(0, v) for k, v in counters.items() if type(v) is int} if isinstance(counters, dict) else {}
        durations = data.get("durations", {}) if isinstance(data, dict) else {}
        self.durations = (
            {k: max(0.0, float(v)) for k, v in durations.items() if isinstance(v, (int, float)) and math.isfinite(v)}
            if isinstance(durations, dict)
            else {}
        )
        self.escapes = data.get("escapes", 0) if isinstance(data, dict) and type(data.get("escapes")) is int else 0

    def reload_from_disk(self):
        with _LIVE_LOCK:
            self._load_subsystems()
            self._android_dirty = False
            self._build_full_snapshot()
            return json.dumps(self.snapshot)

    def downgrade_ram_profile(self):
        with _LIVE_LOCK:
            if self.ram_profile == "android_low":
                return False
            rt = self.brain.export_runtime_state()
            self.ram_profile = "android_low"
            self.brain = LIFBrain(
                seed=self.definition["seed"],
                temperament=self.definition.get("temperamento", {}),
                scale_profile="android_low",
            )
            self.brain.import_runtime_state(rt)
            return True

    def close(self):
        with _LIVE_LOCK:
            if getattr(self, "vector_memory", None) is not None:
                try:
                    self.vector_memory.close()
                except Exception:
                    pass
            if _LIVE_BRAINS.get(self._key) is self:
                del _LIVE_BRAINS[self._key]

    def _action(self, kind, text="", **details):
        self.action_id += 1
        self.action = dict(id=self.action_id, kind=kind, text=text, **details)

    def _record_xp(self, event_name, detail=""):
        res = self.progression.record_event(event_name, detail=detail)
        self.shop.earn(event_name)
        if not self.gaming:
            if res.get("new_achievements"):
                titles = ", ".join(a["titulo"] for a in res["new_achievements"])
                self._action("achievement", f"Conquista desbloqueada: {titles}!")
            elif res.get("leveled_up"):
                self._action("level_up", f"{self.name} subiu para o Nível {res['level']}!")

    def _note(self, force=None):
        if self.pending_thing is not None:
            return
        ctx = self.memory.context(self.context, self.emotion.current)
        allowed = ["bilhete", "atravessar", "nada"]
        if (self.root / "custom-meme.png").exists():
            allowed.append("meme")
        action = force or self.memory.choose(ctx, allowed, self.prof["explore"])
        if action in ("bilhete", "meme"):
            self.pending_thing = object()
            self.pending_since = self.elapsed
            self.memory.start(ctx, action, self.pending_thing)
            if self.custom_phrases:
                phrases = list(self.custom_phrases)
            else:
                phrases = [
                    "Pausa para um carinho?",
                    "Estou de olho em você.",
                    "Bora brincar?",
                    "Seu pequeno caos está aqui.",
                ]
                if self.name == "Luna":
                    phrases = [
                        "Uma ideia brilhante: pausa para brincar?",
                        "Estou aqui, uma estrelinha de cada vez.",
                        "Carinho recebido. Vou guardar esse momento.",
                    ]
                if self.name in ("Presidente", "L.U.L.A", "Lula (caricatura)"):
                    phrases = [
                        "Companheiro, veja bem: essa bolinha não vai brincar sozinha.",
                        "Nunca antes na história deste pet um carinho foi tão necessário.",
                        "É o seguinte: uma pausa e um lanchinho.",
                        "Não é pouca coisa, não. Hoje ainda cabe mais uma travessura.",
                        "Vamos conversar: essa barba merece um carinho.",
                    ]
                if self.name == "Jorge":
                    phrases = [
                        "Minha mentoria custa um carinho.",
                        "Diversifique seus investimentos em bolinhas.",
                        "Retorno garantido: mais travessuras.",
                    ]
                if self.name == "Mimir":
                    phrases = [
                        "Pelos galhos de Yggdrasil... faça uma pausa antes de inventar outra tarefa.",
                        "Até Odin fazia perguntas. Tente uma boa, para variar.",
                        "Hmpf. Uma boa ideia. Não deixe que isso lhe suba ao elmo.",
                        "Nem as Nornas desembaraçam uma lista de tarefas desse tamanho.",
                        "Carinho? Está bem. Mas não amasse o elmo.",
                        "Thor tem um martelo. Você tem uma bolinha. Use-a com juízo.",
                    ]
                elif self.pet_id == "palacio":
                    phrases = [
                        "Bora pedir uma pizza e rolar um d20 hoje?",
                        "Modo Xinos Bobus Preguiçosus ativado — mas sempre pronto pra ouvir você!",
                        "Se aparecer pudim ou remédio por aqui, eu fecho a telinha na hora!",
                        "Coloca uma música boa e chama os amigos!",
                    ]
                elif self.pet_id == "lupy":
                    phrases = [
                        "Sobe o synth! Minha juba ciano neon tá vibrando em 128 BPM!",
                        "Bora criar um beat elétrico agora mesmo?",
                        "Duas patinhas ciano no peito, fone no ouvido e criatividade no talo!",
                        "Sem silêncio parado — deixa a música guiar a mente!",
                    ]
                elif self.pet_id == "dokkie":
                    phrases = [
                        "Au-au! Quem é o Good Boy mais feliz da sua tela?",
                        "Joga a bolinha! Joga a bolinha!",
                        "Cafuné na orelha recarrega qualquer husky azul em segundos!",
                        "Abanando o rabo em 120 FPS por você!",
                    ]
                elif self.pet_id == "delphy":
                    phrases = [
                        "Camada 0.2mm calibrada e receita pronta — bora criar algo incrível!",
                        "Pausa pro café e foco criativo na bancada!",
                        "Na cozinha e na impressão 3D, capricho nos detalhes faz toda diferença!",
                        "Meus olhos turquesa estão acompanhando cada projeto seu!",
                    ]
                elif self.pet_id == "luke":
                    phrases = [
                        "Oiê! Demorei dois segundinhos pra entender, mas tô super feliz de te ver!",
                        "Manda um abraço de dragão-anjo! Minhas asinhas já estão abertas!",
                        "Hehe, quase esbarrei na borda da tela — mas foi com estilo!",
                        "Bora soltar bolhas e dar boas risadas juntos?",
                    ]
            self._action("image" if action == "meme" else "note", random.choice(phrases))
        elif action == "atravessar":
            self.memory.start(ctx, action)
            self._action("roam")
        else:
            self.memory.start(ctx, "nada")

    def event(self, kind):
        with _LIVE_LOCK:
            self._event_locked(kind)

    def _event_locked(self, kind):
        now = time.monotonic()
        if kind.startswith("auto_backpack:"):
            self.auto_backpack_enabled = kind.split(":", 1)[1].lower() in ("1", "true", "on")
            return
        if kind.startswith("autonomy_level:"):
            self.autonomy_level = normalize_autonomy_level(kind.split(":", 1)[1])
            return
        if kind.startswith("cards_enabled:"):
            self.cards_enabled = kind.split(":", 1)[1].lower() in ("1", "true", "on")
            return
        if kind.startswith("rename_pet:"):
            new_n = kind.split(":", 1)[1].strip()[:28]
            if new_n:
                self.name = new_n
            return
        if kind.startswith("owner_name:"):
            oname = kind.split(":", 1)[1].strip()[:28]
            self.cognitive.set_detected_owner_name(oname)
            return
        if kind.startswith("ball_state:"):
            self._ball_out = kind.split(":", 1)[1].lower() in ("1", "true", "on")
            self._ball_since = self.elapsed
            self.inventory.set_out("ball", self._ball_out, auto=False)
            return
        if kind.startswith("laser_state:"):
            self._laser_out = kind.split(":", 1)[1].lower() in ("1", "true", "on")
            self._laser_since = self.elapsed
            self.inventory.set_out("laser", self._laser_out, auto=True)
            self.inventory.save()
            return
        if kind == "treat_caught":
            self.care.act("snack")
            self.drives.touched("snack")
            self.drives.stimulate("snack")
            self.sad.relieve(0.25)
            self.protest.relieve(0.10)
            self.inventory.set_out("treat", False, auto=True)
            self._record_xp("treat_caught", detail="Petisco pego")
            self._action("care", "Nhac! Petisco delicioso! +5 Pesticoins!")
            return
        if kind.startswith("plus:"):
            sub = kind.split(":", 1)[1]
            self._record_xp(sub, detail=sub)
            return
        if kind.startswith("care:"):
            result = self.care.act(kind.split(":", 1)[1])
            if result:
                self.counts[kind] = self.counts.get(kind, 0) + 1
                self._android_dirty = True
                self.events["TOY_NEAR"] = 0.6
                self.drives.touched("care")
                self.drives.stimulate("care")
                self.sad.relieve(0.25)
                self.protest.relieve(0.15)
                self.emotion.force("contente", 2.4, priority=25, reason=f"Recebeu cuidado ({result})")
                self._record_xp("care", detail=result)
                self._action(
                    "care",
                    ("Hmpf. " if self.name == "Mimir" else "Companheiro, veja bem: " if self.name == "Presidente" else "")
                    + result,
                )
            return
        if kind in (
            "game_start",
            "game_end",
            "game_hit",
            "game_brick",
            "game_life",
            "game_win",
            "game_over",
            "game_launch",
            "slingshot_hit",
            "slingshot_win",
        ):
            if kind == "game_start":
                self.gaming = True
                self.asleep = self.manual_sleep = False
                self.last_touch = now
            elif kind == "game_end":
                self.gaming = False
            if kind not in ("game_end", "game_launch"):
                self.counts[kind] = self.counts.get(kind, 0) + 1
                self._android_dirty = True
            if kind in ("game_hit", "game_brick", "game_win", "game_start", "slingshot_hit", "slingshot_win"):
                self.events["TOY_NEAR"] = 1.0
                self.events["NOVELTY"] = 0.6
            if kind in ("game_brick", "game_win", "slingshot_hit", "slingshot_win"):
                self._record_xp(kind)
            return
        if kind == "focus_start":
            self.context = "trabalho"
            self.notebook = True
            self._focus_active = True
            self._notebook_auto_until = 0.0
            self.asleep = self.manual_sleep = False
            return
        if kind == "focus_end":
            self.context = "livre"
            self.notebook = False
            self._focus_active = False
            self._notebook_auto_until = 0.0
            self._record_xp("focus_done", detail="Foco concluído")
            return
        if kind == "pause":
            self.paused_at = now
            return
        if kind == "resume":
            if self.paused_at is not None:
                self.memory.deslocar(max(0, now - self.paused_at))
                self.paused_at = None
            return
        if kind.startswith("context:"):
            context = kind.split(":", 1)[1]
            if context in ("livre", "trabalho", "jogo", "musica", "social"):
                self.context = context
                self.events["NOVELTY"] = 1.0
            return
        if kind == "fast":
            self.as_fast = not self.as_fast
            self.prof = dict(PROFILES["teste" if self.as_fast else "normal"])
            self.sad_prof = dict(
                self.prof,
                grievance_up=self.prof["sad_up"],
                grievance_down=self.prof["sad_down"],
                stage_up=self.prof["sad_stage_up"],
            )
            return
        if kind == "mischief":
            self.mischief = not self.mischief
            self.next_mischief = self.elapsed + (8 if self.as_fast else 30)
            return
        if kind in ("note", "meme"):
            if kind == "meme" and not (self.root / "custom-meme.png").exists():
                return
            self._note("meme" if kind == "meme" else "bilhete")
            return
        if kind == "dismiss":
            if self.pending_thing is not None:
                self.memory.on_dismiss(
                    self.pending_thing, self.elapsed - self.pending_since, self.prof["dismiss_patience"]
                )
                self.pending_thing = None
            if self.protest.stage > 0 and not self.corner:
                self.protest.repressed()
                self.events["DISMISS"] = 1.0
            return
        if kind == "accepted":
            return
        if kind == "press":
            self.conditioning.set_cue("PRESS", True, now)
            return
        if kind == "release":
            self.conditioning.set_cue("PRESS", False, now)
            self.dragging = False
            return
        if kind == "toy_near":
            self.events["TOY_NEAR"] = 1.3
            return
        if kind == "toy_taken":
            self.events["TOY_TAKEN"] = 1.2
            return
        if kind == "motion":
            self.events["MOTION"] = 1.0
            self.counts["motion"] = self.counts.get("motion", 0) + 1
            self._android_dirty = True
            return
        if kind == "impact":
            self.events["IMPACT"] = 0.5
            return
        if kind == "work":
            self.notebook = not self.notebook
            self._notebook_since = self.elapsed
            self._notebook_auto_until = (self.elapsed + 35.0) if (self.notebook and not self._focus_active) else 0.0
            self.events["PEDIDO"] = 20.0
            if self.notebook:
                self._record_xp("work", detail="Notebook aberto")
            else:
                self.context = "livre"
            return
        if kind == "corner":
            self.corner = not self.corner
            self.corner_until = self.elapsed + (15 if self.as_fast else 90)
            if self.corner:
                self.memory.punir(now, self.prof["episode_window"])
                self._action("sign", "CANTINHO DO CASTIGO")
            return
        if kind == "sleep":
            self.asleep = not self.asleep
            self.manual_sleep = self.asleep
            if self.asleep:
                self.memory.consolidate()
                self.cognitive.consolidate_sleep(self.brain, mood_label=self._last_emotion)
                self._record_xp("sleep_consolidate", detail="Consolidação sináptica no sono")
                self._record_xp("dream_recalled", detail="Sonho gerado no sono")
            return
        if kind == "consolidate":
            self.memory.consolidate()
            self.cognitive.consolidate_sleep(self.brain, mood_label=self._last_emotion)
            self._record_xp("sleep_consolidate", detail="Consolidação sináptica")
            self._record_xp("dream_recalled", detail="Sonho gerado")
            self.save(force=True)
            return
        if kind in ("dance", "ninja", "drama"):
            self.events["HUMOR"] = 1.6
            self.cognitive.observe_interaction(kind, reward=0.6)
            self._record_xp("show_anim", detail=kind)
            return
        if kind == "bug_caught":
            self.events["JOGO_ATIVO"] = 1.4
            self.cognitive.observe_interaction("bughunt", reward=0.4)
            self._record_xp("bug_caught", detail="Caça-Bugs")
            return
        if kind == "joke":
            self.events["HUMOR"] = 1.5
            self._record_xp("joke", detail="Piada")
            return
        if kind == "trick":
            self.events["TRUQUE"] = 1.6
            self.cognitive.observe_interaction("trick", reward=0.6)
            self._record_xp("trick", detail="Truque")
            return
        if kind not in ("poke", "drag", "caress", "throw"):
            return
        self.counts[kind] = self.counts.get(kind, 0) + 1
        self._android_dirty = True
        self.asleep = False
        self.manual_sleep = False
        self.last_touch = now
        self.events[kind.upper()] = 1.6 if kind == "caress" else 0.8
        self.drives.stimulate(kind)
        self.drives.touched(kind)
        self.memory.on_interaction()
        if kind in ("poke", "drag", "throw"):
            self.conditioning.outcome(now)
        if kind == "drag":
            self.dragging = True
            if self.notebook and not self._focus_active:
                self.notebook = False
                self._notebook_auto_until = 0.0
        if kind == "throw" and self.notebook and not self._focus_active:
            self.notebook = False
            self._notebook_auto_until = 0.0
        if kind == "caress":
            was_protesting = self.protest.stage >= 1 or self.sad.stage >= 1
            self.emotion.force("contente", 2.4, priority=25)
            self.sad.relieve(0.30)
            self.protest.relieve(0.20)
            self.corner = False
            self.rancor = max(0, self.rancor - 0.2)
            self._record_xp("caress")
            if was_protesting and self.protest.grievance < 0.3 and self.sad.grievance < 0.3:
                self._record_xp("protest_calmed")
        elif kind == "poke":
            self._record_xp("poke")

    def _step_core(self, dt):
        dt = min(0.5, max(0.02, float(dt)))
        self.elapsed += dt
        now = time.monotonic()
        self.conditioning.tick(now)
        self.drives.update(
            dt,
            self.prof,
            self.asleep,
            self.dragging,
            self.emotion.arousal,
            now - self.last_touch > 60,
            engaged=self.notebook,
            preso=self.corner,
        )
        if self.drives.sleepy() and not self.asleep:
            self.asleep = True
            self.memory.consolidate()
            self.cognitive.consolidate_sleep(self.brain, mood_label=self._last_emotion)
            self._record_xp("dream_recalled", detail="Sonho no cochilo")
        elif self.asleep and not self.manual_sleep and self.drives.rested():
            self.asleep = False
        if self.elapsed - self._last_routine_at >= 60.0:
            self._last_routine_at = self.elapsed
            self.cognitive.observe_routine(self.context)
        channels = self.drives.channels()
        channels["SILENCE"] = 0.35
        if self.gaming:
            channels["PLAY"] = 0.8
            channels["JOGO_ATIVO"] = 0.85
            channels["PLAY_RUSH"] = 0.80
        hour_now = datetime.now().hour
        if 0 <= hour_now <= 5:
            channels["MADRUGADA"] = 0.75
        if hour_now >= 22 or hour_now <= 5:
            channels["CIRCADIAN_NIGHT"] = 0.75
        elif hour_now >= 20:
            channels["CIRCADIAN_NIGHT"] = 0.25
        wellness = max(0.0, min(1.0, 1.0 - 0.5 * (self.care.hunger + self.care.illness)))
        channels["CARE_WELLNESS"] = round(wellness * 0.28, 3)
        channels["BOND_WARMTH"] = 0.85 if self.events.get("CARESS", 0) > 0 else 0.0
        channels["STRESS_LOAD"] = max(0.0, min(1.0, self.protest.grievance * 0.65))
        om_st = getattr(getattr(self.cognitive, "owner_model", None), "state", "relaxado")
        if om_st == "focado":
            channels["OWNER_FOCUS"] = 0.45
        elif om_st == "estressado":
            channels["OWNER_STRESS"] = 0.55
        elif om_st in ("relaxado", "interativo") and self.protest.stage == 0 and not self.corner:
            channels["OWNER_RELAXED"] = 0.14
        if getattr(getattr(self.cognitive, "goal_stack", None), "active", None) and not self.corner:
            channels["GOAL_DRIVE"] = 0.18
        mc_load = float(getattr(getattr(self.cognitive, "metacognition", None), "cognitive_load", 0.2))
        channels["METACOG_DOUBT"] = max(0.0, min(1.0, (mc_load - 0.35) * 0.85))
        channels["CURIOSITY_PEAK"] = max(0.0, min(1.0, float(self.cognitive._last_surprise or 0.0)))
        exp_cat, exp_conf = self.cognitive.predict_routine()
        if exp_cat == self.context and exp_conf >= 0.5:
            channels["ROTINA"] = 0.65
        channels["ANTICIPATE"] = self.conditioning.strength()
        context_channels = {"trabalho": "WORK", "jogo": "PLAY", "musica": "SOUND", "social": "SOCIAL"}
        if self.context in context_channels:
            channels[context_channels[self.context]] = 0.8
        if self.asleep:
            channels["FATIGUE"] = 1.0
        if self.corner:
            channels.update(PRESO=1.0, PLACA=1.0, RANCOR=self.rancor)
            self.rancor = min(1, self.rancor + dt / 300)
        if self.notebook and not self.asleep:
            channels["WORK"] = 0.8
        reward = 0.0
        for name in list(self.events):
            if self.events[name] > 0:
                channels[name] = 1.0
                if name == "CARESS":
                    reward = 1.0
                if name == "DISMISS":
                    reward = -0.6
                self.events[name] -= dt
            else:
                del self.events[name]
        self.last_channels = dict(channels)
        self.brain.stimulate(channels)
        self.brain.step(min(200.0, dt * 1000.0))
        self.brain.learn(reward, dt, self.prof["learn_rate"])
        activity = self.brain.motor_activity()
        self.last_activity = activity
        self.motor.update(activity, dt)
        emotion = self.emotion.update(activity, dt, self.prof)
        caring = self.events.get("CARESS", 0) > 0
        self.protest.update(dt, max(0, -self.emotion.valence) if emotion == "bravo" else 0, self.prof, caring, now)
        self.sad.update(dt, max(0, -self.emotion.valence) if emotion == "triste" else 0, self.sad_prof, caring, now)
        if self.corner and (self.elapsed >= self.corner_until or activity.get("FUGIR", 0) > 9):
            self.corner = False
            self.escapes += 1
            self._android_dirty = True
            self._action("sign", "Saí do cantinho!")
        active = self.protest if self.protest.stage else self.sad
        if self.mischief and active.stage and self.elapsed - self.last_sign > 15:
            sign = active.escolher_cartaz()
            self._action(
                "sign",
                sign["texto"],
                style="flag" if sign.get("bandeira") else "banner" if sign.get("estilo") in ("march", "strike") else "placard",
            )
            self.last_sign = self.elapsed
        if self.mischief and not self.gaming and not self.asleep and not self.corner and self.elapsed >= self.next_mischief:
            self._note()
            interval = 10 if self.as_fast else max(45, 300 / (1 + activity.get("TRAVESSURA", 0)))
            self.next_mischief = self.elapsed + interval
        self.memory.tick(now, 18, self.prof["episode_window"])
        if self.pending_thing is not None and not any(e["thing"] is self.pending_thing for e in self.memory.open):
            self.pending_thing = None
        for key in (
            ["awake_seconds" if not self.asleep else "sleep_seconds", "context_" + self.context]
            + (["notebook_seconds"] if self.notebook else [])
            + (["corner_seconds"] if self.corner else [])
        ):
            self.durations[key] = self.durations.get(key, 0.0) + dt
        self._android_dirty = True
        self.care.tick(dt)
        if self.elapsed >= self._next_evolve_at:
            self._next_evolve_at = self.elapsed + 600.0
            self.cognitive.periodic_evolve(self.brain, elapsed_min=10.0)
            self.save()
        if self.notebook and not self._focus_active and self._notebook_auto_until > 0.0 and self.elapsed >= self._notebook_auto_until:
            self.notebook = False
            self._notebook_auto_until = 0.0
            self.inventory.set_out("notebook", False, auto=True)
            self._action("roam")
        if self.auto_backpack_enabled and self.autonomy_level != "manual" and not self.gaming and not self.corner and (self.elapsed - self._last_bp_decide >= 25.0):
            self._last_bp_decide = self.elapsed
            bp_act = self.inventory.decide_action(
                self.elapsed,
                emotion=emotion,
                energy=self.drives.energy,
                hunger=self.care.hunger,
                treats_stock=self.shop.treats_stock,
                asleep=self.asleep,
                at_desk=self.notebook,
                ball_idle_s=(self.elapsed - self._ball_since) if self._ball_out else 0.0,
                notebook_idle_s=(self.elapsed - self._notebook_since) if self.notebook else 0.0,
                laser_idle_s=(self.elapsed - self._laser_since) if self._laser_out else 0.0,
                autonomy_level=self.autonomy_level,
                cognitive=self.cognitive,
                allow_autonomy=True,
            )
            if bp_act and bp_act["action"] == "take" and bp_act["item"] == "treat" and self.shop.consume_treat():
                self.care.act("snack")
                self.drives.touched("snack")
                self.drives.stimulate("snack")
                self.sad.relieve(0.25)
                self._record_xp("treat_caught", detail="Auto-petisco")
                self._action("care", "Tava com fominha e comi um petisco da mochila! Nhac!")
            elif bp_act and bp_act["action"] in ("take", "stow") and bp_act["item"] in ("ball", "notebook", "laser", "music_box", "jetpack"):
                want_out = bp_act["action"] == "take"
                if self.inventory.set_out(bp_act["item"], want_out, auto=True):
                    if bp_act["item"] == "notebook":
                        self.notebook = want_out
                        self._notebook_since = self.elapsed
                        self._notebook_auto_until = (self.elapsed + 35.0) if (want_out and not self._focus_active) else 0.0
                    elif bp_act["item"] == "ball":
                        self._ball_out = want_out
                        self._ball_since = self.elapsed
                    elif bp_act["item"] == "laser":
                        self._laser_out = want_out
                        self._laser_since = self.elapsed
                    self._record_xp("item_managed", detail=f"{bp_act['action']} {bp_act['item']}")
                    self._action(
                        "auto_backpack",
                        f"{'Peguei' if want_out else 'Guardei'} {bp_act['item']} na mochila!",
                        item=bp_act["item"],
                        op=bp_act["action"],
                    )
        if not self.gaming and not self.corner and not self.asleep and (self.elapsed - self._last_auto_decide >= 20.0):
            self._last_auto_decide = self.elapsed
            if hasattr(self.cognitive, "update_cognition_v6"):
                self.cognitive.update_cognition_v6(
                    neural_brain=self.brain,
                    mood_label=emotion,
                    activity=self.context,
                    idle_s=max(0.0, now - self.last_touch),
                    dismiss_recent=1.0 if self.protest.grievance >= 0.35 else 0.0,
                    caress_recent=1.0 if self.drives.contact <= 0.20 else 0.0,
                    dt_s=20.0,
                )
            sp = self.autonomy.decide_spontaneous_action(
                self.elapsed,
                level=self.autonomy_level,
                emotion=emotion,
                energy=self.drives.energy,
                hunger=self.care.hunger,
                treats_stock=self.shop.treats_stock,
                treat_locked=self.inventory.is_locked("treat"),
                asleep=self.asleep,
                blocked=(self.corner or self.gaming),
                at_desk=self.notebook,
                coins=self.shop.coins,
                receptivity=self.cognitive.attention_receptivity(),
                motor_rates=activity,
                pool_rates=self.brain.pool_rates(),
                cards_enabled=self.cards_enabled,
                card_active=False,
                cognitive=self.cognitive,
            )
            if sp:
                if sp["kind"] == "share_dream":
                    dream = sp.get("dream") or {}
                    if dream.get("story"):
                        self.events["DREAM_ECHO"] = 1.6
                        self._record_xp("dream_recalled", detail=dream.get("title", "Sonho"))
                        self._action("dream", f"🌙 Acordei lembrando de um sonho ({dream.get('title', 'Sonho')}): {dream['story']}")
                elif sp["kind"] == "living_anim":
                    self._action("living_anim", "", anim=sp["anim"], duration=sp.get("duration", 1.8))
                elif sp["kind"] == "interactive_card":
                    unlocked = ["oculos", "gravata", "laco", "barba", "faixa", "elmo_viking"] + self.progression.unlocked_accessories()
                    owned_themes = self.shop.owned_notebook_themes()
                    card = generate_interactive_card(
                        owner_name=self.cognitive.get_owner_name(),
                        unlocked_accessories=unlocked,
                        owned_themes=owned_themes,
                        cognitive=self.cognitive,
                    )
                    self._action("interactive_card", card.get("question", ""), card=card)
        self._last_emotion = "dormindo" if self.asleep else emotion
        self._last_caring = caring

    def _build_full_snapshot(self):
        em = self._last_emotion
        caring = self._last_caring
        self.snapshot = {
            "care": self.care.snapshot(),
            "progression": self.progression.to_dict(),
            "name": self.name,
            "emotion": em,
            "face": EYE_SHAPES[em],
            "caressing": caring,
            "energy": self.drives.energy,
            "stimulation": self.drives.stimulation,
            "contact": self.drives.contact,
            "speed": 0 if self.asleep or self.corner or self.notebook else self.motor.speed(),
            "drive": 0 if self.asleep or self.corner or self.notebook else self.motor.drive(),
            "valence": self.emotion.valence,
            "arousal": self.emotion.arousal,
            "motors": self.last_activity,
            "learned": self.brain.learned_summary(12),
            "habituation": self.brain.efficacy(),
            "conditioning": self.conditioning.V,
            "preferences": self.memory.preferences(12),
            "recent": self.memory.recent[-15:],
            "durations": self.durations,
            "counts": self.counts,
            "neurons": self.brain.N,
            "synapses": int(self.brain.n_synapses),
            "brain_stats": self.brain.brain_stats(),
            "cognitive": self.cognitive.summary(self.brain),
            "protest": STAGE_NAMES[self.protest.stage],
            "grievance": self.protest.grievance,
            "sad_stage": self.sad.stage,
            "corner": self.corner,
            "escapes": self.escapes,
            "gaming": self.gaming,
            "notebook": self.notebook,
            "mischief": self.mischief,
            "fast": self.as_fast,
            "context": self.context,
            "coins": self.shop.coins,
            "notebook_theme": self.shop.notebook_theme,
            "has_umbrella": self.shop.has_item("guarda_chuva"),
            "has_scarf": self.shop.has_item("cachecol"),
            "action": self.action,
        }
        return self.snapshot

    def tick(self, dt):
        with _LIVE_LOCK:
            self._step_core(dt)
            self._build_full_snapshot()
            return json.dumps(self.snapshot)

    def tick_light(self, dt):
        with _LIVE_LOCK:
            self._step_core(dt)
            em = self._last_emotion
            light = {
                "emotion": em,
                "face": EYE_SHAPES[em],
                "caressing": self._last_caring,
                "energy": self.drives.energy,
                "speed": 0 if self.asleep or self.corner or self.notebook else self.motor.speed(),
                "drive": 0 if self.asleep or self.corner or self.notebook else self.motor.drive(),
                "corner": self.corner,
                "notebook": self.notebook,
                "gaming": self.gaming,
                "context": self.context,
                "protest": STAGE_NAMES[self.protest.stage],
                "sad_stage": self.sad.stage,
                "coins": self.shop.coins,
                "notebook_theme": self.shop.notebook_theme,
                "has_umbrella": self.shop.has_item("guarda_chuva"),
                "has_scarf": self.shop.has_item("cachecol"),
                "action": self.action,
            }
            return json.dumps(light)

    def full_snapshot_json(self):
        with _LIVE_LOCK:
            self._build_full_snapshot()
            return json.dumps(self.snapshot)

    def emotion_debug_report(self):
        with _LIVE_LOCK:
            rep = build_emotion_debug_report(
                pet_name=self.name,
                owner_name=self.cognitive.get_owner_name(),
                emotion_state=self.emotion,
                current_emotion=self._last_emotion,
                brain=self.brain,
                drives=self.drives,
                care=self.care,
                protest=self.protest,
                sad=self.sad,
                intensities=self.last_channels,
                motor_activity=self.last_activity or self.brain.motor_activity(),
                activity=self.context,
                asleep=self.asleep,
                caressing=self._last_caring,
                at_desk=self.notebook,
                in_corner=self.corner,
                in_flight=False,
                cognitive=self.cognitive,
                autonomy_level=self.autonomy_level,
            )
            rep["formatted_text"] = format_emotion_debug_text(rep)
            return rep

    def rest(self, seconds):
        with _LIVE_LOCK:
            seconds = max(0.0, min(3600.0, float(seconds)))
            self.drives.energy = min(1.0, self.drives.energy + seconds / self.prof["sleep_recover"])
            self.drives.stimulation = max(0.0, self.drives.stimulation - seconds / self.prof["stim_decay"])
            offline_cap = max(self.drives.contact, 0.45)
            self.drives.contact = min(offline_cap, min(1.0, self.drives.contact + 0.15 * seconds / self.prof["contact_span"]))
            self.protest.relieve(seconds / max(1.0, float(self.prof.get("grievance_down", 3600.0))))
            self.sad.relieve(seconds / max(1.0, float(self.sad_prof.get("grievance_down", 1800.0))))

    def save(self, force=False):
        with _LIVE_LOCK:
            if force or getattr(self.brain, "dirty", True):
                self.brain.save(self.root / "nervous.json")
            self.drives.save(self.root / "drives.json")
            self.conditioning.save()
            self.protest.save()
            self.sad.save()
            self.memory.save()
            if force or getattr(self.progression, "dirty", True):
                self.progression.save()
            if force or getattr(self.cognitive, "dirty", True):
                self.cognitive.save()
            if force or getattr(self.inventory, "dirty", False):
                self.inventory.save()
            if force or getattr(self.shop, "dirty", False):
                self.shop.save()
            if force or getattr(self.daily_reports, "dirty", False):
                self.daily_reports.save()
            if force or self._android_dirty:
                write_json(
                    self.root / "android.json",
                    {
                        "care": self.care.snapshot(),
                        "durations": self.durations,
                        "counts": self.counts,
                        "escapes": self.escapes,
                        "saved_at": time.time(),
                    },
                )
                self._android_dirty = False
            snap = self._build_full_snapshot() if force else self.snapshot
            if snap:
                write_json(self.root / "snapshot.json", dict(snap, saved_at=time.time()))


def progression_status(memory_dir):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        p = live.progression if live is not None else ProgressionState(Path(memory_dir) / "progression.json")
        return json.dumps({"state": p.to_dict(), "catalog": p.catalog_status()})


def progression_event(memory_dir, event_name, detail=""):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        p = live.progression if live is not None else ProgressionState(Path(memory_dir) / "progression.json")
        res = p.record_event(str(event_name), detail=str(detail or ""))
        p.save()
        return json.dumps({"result": res, "state": p.to_dict()})


def create_custom_pet(custom_dir, payload_json):
    data = json.loads(payload_json)
    existing = list_custom_pets(Path(custom_dir))
    seeds = {int(v.get("seed", 0)) for v in existing.values() if isinstance(v, dict)}
    pid, defn = build_pet_definition(
        nome=data.get("nome", ""),
        pet_id=data.get("id") or None,
        descricao=data.get("descricao", ""),
        cores=data.get("cores"),
        acessorios=data.get("acessorios"),
        temperamento=data.get("temperamento"),
        frases=data.get("frases"),
        cartazes=data.get("cartazes"),
        existing_seeds=seeds,
    )
    save_custom_pet(Path(custom_dir), pid, defn)
    return json.dumps({"id": pid, "definition": defn})


def delete_custom_pet_api(custom_dir, pet_id):
    return json.dumps({"deleted": delete_custom_pet(Path(custom_dir), str(pet_id))})


def list_custom_pets_api(custom_dir):
    return json.dumps(list_custom_pets(Path(custom_dir)))


def chat_reply(config_json, pet_id, pet_name, user_text, state_json="{}", description="", phrases_json="[]", memory_dir=""):
    cfg = json.loads(config_json) if config_json else {}
    state = json.loads(state_json) if state_json else {}
    phrases = json.loads(phrases_json) if phrases_json else []
    matched_trick = None
    with _LIVE_LOCK:
        live = _live_for(memory_dir) if memory_dir else None
        cog = live.cognitive if live is not None else (CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id) if memory_dir else None)
        if cog is not None:
            matched_trick = cog.match_trick(user_text)
        sess = _CHAT_SESSIONS.get(pet_id)
        if sess is None:
            sess = PetChatSession(cfg)
            _CHAT_SESSIONS[pet_id] = sess
        else:
            sess.update_config(cfg)
    if matched_trick is not None:
        res = {
            "reply": matched_trick["response"],
            "provider": "trick",
            "trick": matched_trick,
        }
    else:
        res = sess.send(
            pet_id,
            pet_name,
            user_text,
            state=state,
            description=description,
            custom_phrases=phrases or None,
            cognitive=cog,
            mutate_cognitive=False,
        )
    with _LIVE_LOCK:
        live = _live_for(memory_dir) if memory_dir else None
        target_cog = live.cognitive if live is not None else cog
        if target_cog is not None:
            target_cog.extract_facts_from_text(user_text)
            target_cog.observe_interaction("chat", reward=0.35)
            target_cog.save()
        if live is not None:
            live.drives.touched("chat")
            live.drives.stimulate("chat")
            live.sad.relieve(0.20)
            live._record_xp("trick" if matched_trick else "chat", detail="Chat Android")
    return json.dumps(res)


def cognitive_summary_api(memory_dir, pet_id="bryan"):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        if live is not None:
            out = live.cognitive.summary(live.brain)
            out["brain_stats"] = live.brain.brain_stats()
            return json.dumps(out, ensure_ascii=False)
        mem = Path(memory_dir)
        cog = CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        snap = read_json(mem / "snapshot.json", {})
        out = cog.summary()
        if isinstance(snap, dict) and isinstance(snap.get("brain_stats"), dict) and int(snap["brain_stats"].get("version", 0) or 0) >= 6:
            out["brain_stats"] = snap["brain_stats"]
        else:
            b = LIFBrain(seed=7, scale_profile="android")
            out["brain_stats"] = b.brain_stats()
        return json.dumps(out, ensure_ascii=False)


def teach_trick_api(memory_dir, pet_id, trigger, action, response):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        ok, msg = cog.teach_trick(trigger, action, response)
        if ok:
            p = live.progression if live is not None else ProgressionState(mem / "progression.json")
            p.record_event("trick", detail=f"Ensinou '{msg}'")
            p.save()
        return json.dumps({"ok": ok, "key": msg, "summary": cog.summary()}, ensure_ascii=False)


def remove_trick_api(memory_dir, pet_id, trigger):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        ok = cog.remove_trick(trigger)
        return json.dumps({"ok": ok, "summary": cog.summary()}, ensure_ascii=False)


def remember_fact_api(memory_dir, pet_id, key, value):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        ok = cog.remember_fact(key, value)
        return json.dumps({"ok": ok, "summary": cog.summary()}, ensure_ascii=False)


def consolidate_sleep_api(memory_dir, pet_id="bryan", seed=7):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        if live is not None:
            res = live.cognitive.consolidate_sleep(live.brain, mood_label=live._last_emotion)
            live.memory.consolidate()
            live.progression.record_event("sleep_consolidate", detail="Consolidação sináptica")
            live.progression.record_event("dream_recalled", detail=(res.get("dream") or {}).get("title", "Sonho"))
            live.save(force=True)
            return json.dumps(res, ensure_ascii=False)
        mem = Path(memory_dir)
        cog = CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        b = LIFBrain(seed=int(seed), scale_profile="android")
        b.load(mem / "nervous.json")
        res = cog.consolidate_sleep(b)
        b.save(mem / "nervous.json")
        p = ProgressionState(mem / "progression.json")
        p.record_event("sleep_consolidate", detail="Consolidação sináptica")
        p.record_event("dream_recalled", detail=(res.get("dream") or {}).get("title", "Sonho"))
        p.save()
        return json.dumps(res, ensure_ascii=False)


def evolve_periodic_api(memory_dir, pet_id="bryan", seed=7):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        if live is not None:
            res = live.cognitive.periodic_evolve(live.brain, elapsed_min=10.0)
            live.save(force=True)
            return json.dumps(res, ensure_ascii=False)
        mem = Path(memory_dir)
        cog = CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        b = LIFBrain(seed=int(seed), scale_profile="android")
        b.load(mem / "nervous.json")
        res = cog.periodic_evolve(b, elapsed_min=10.0)
        b.save(mem / "nervous.json")
        return json.dumps(res, ensure_ascii=False)


def discover_local_models_api(base_url="http://127.0.0.1:11434"):
    return json.dumps(discover_local_models(base_url, auto_start=False), ensure_ascii=False)


def local_model_profiles_api():
    return json.dumps(list(LOCAL_MODEL_PROFILES), ensure_ascii=False)


def comedy_joke_api(memory_dir, pet_id="bryan", style=""):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        res = tell_joke(pet_id, cog, style=style or None)
        cog.save()
        p = live.progression if live is not None else ProgressionState(mem / "progression.json")
        p.record_event("joke", detail=res["estilo"])
        p.save()
        return json.dumps(res, ensure_ascii=False)


def comedy_feedback_api(memory_dir, pet_id, style, positive):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        cog.record_feedback(style, 0.85 if bool(positive) else -0.75)
        cog.save()
        return json.dumps({"preferred_style": cog.preferred_style(), "iq": cog.iq_score()}, ensure_ascii=False)


def comedy_horoscope_api(memory_dir, pet_id="bryan"):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        return json.dumps({"texto": horoscope(pet_id, cognitive=cog)}, ensure_ascii=False)


def comedy_advice_api(memory_dir, pet_id="bryan"):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        return json.dumps({"texto": absurd_advice(pet_id, cognitive=cog)}, ensure_ascii=False)


def comedy_wheel_api(memory_dir, pet_id="bryan"):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        res = spin_chaos_wheel(pet_id, cog)
        cog.save()
        p = live.progression if live is not None else ProgressionState(mem / "progression.json")
        p.record_event("roulette", detail=res["title"])
        p.save()
        return json.dumps(res, ensure_ascii=False)


def comedy_lockscreen_quote_api(memory_dir, pet_id="bryan", activity="livre", emotion="feliz"):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(Path(memory_dir) / "cognitive_v3.json", pet_id=pet_id)
        neurons = int(live.brain.N) if live is not None else 4266
        synapses = int(live.brain.n_synapses) if live is not None else 1075663
        return json.dumps({
            "quote": smart_commentary(pet_id, activity, emotion, cog),
            "iq": cog.iq_score(),
            "stage": cog.cognitive_stage(),
            "neurons": neurons,
            "synapses": synapses,
        }, ensure_ascii=False)


def jokenpo_play_api(memory_dir, pet_id, move):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
        jk = _JOKENPO_SESSIONS.get(pet_id)
        if jk is None:
            jk = JokenpoModel(cheat_chance=0.25 + (cog.traits.get("caotico", 50.0) / 100.0) * 0.25)
            _JOKENPO_SESSIONS[pet_id] = jk
        res = jk.play(move)
        cog.observe_interaction("jokenpo", reward=0.6 if res["outcome"] == "vitoria" else 0.2)
        cog.save()
        p = live.progression if live is not None else ProgressionState(mem / "progression.json")
        p.record_event("jokenpo", detail=res["outcome"])
        p.save()
        return json.dumps(res, ensure_ascii=False)


def jokenpo_catch_api(memory_dir, pet_id):
    with _LIVE_LOCK:
        jk = _JOKENPO_SESSIONS.get(pet_id)
        if jk is None:
            return json.dumps({"ok": False, "xp": 0, "message": "Jogue uma rodada primeiro!"}, ensure_ascii=False)
        res = jk.catch_cheat()
        if res.get("ok"):
            live = _live_for(memory_dir)
            p = live.progression if live is not None else ProgressionState(Path(memory_dir) / "progression.json")
            p.record_event("cheat_caught", detail="Pego no flagra")
            p.save()
        return json.dumps(res, ensure_ascii=False)


def quiz_next_api(pet_id="bryan"):
    qr = _QUIZ_SESSIONS.setdefault(pet_id, QuizReflexModel())
    return json.dumps(qr.next_question(), ensure_ascii=False)


def quiz_answer_api(memory_dir, pet_id, option_index):
    with _LIVE_LOCK:
        qr = _QUIZ_SESSIONS.setdefault(pet_id, QuizReflexModel())
        res = qr.answer(int(option_index))
        if res.get("correct"):
            live = _live_for(memory_dir)
            mem = Path(memory_dir)
            cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=pet_id)
            cog.observe_interaction("quiz", reward=0.8)
            cog.save()
            p = live.progression if live is not None else ProgressionState(mem / "progression.json")
            p.record_event("quiz_ok", detail="Quiz correto")
            p.save()
        return json.dumps(res, ensure_ascii=False)


def reflex_record_api(memory_dir, pet_id, ms):
    with _LIVE_LOCK:
        ms_val = max(1, int(ms))
        xp = 25 if ms_val < 260 else 15 if ms_val < 420 else 8
        live = _live_for(memory_dir)
        p = live.progression if live is not None else ProgressionState(Path(memory_dir) / "progression.json")
        p.record_event("reflex_ok", detail=f"Reflexo {ms_val}ms")
        p.save()
        tier = "Reflexo Ninja!" if ms_val < 260 else "Muito rápido!" if ms_val < 420 else "Bom reflexo!"
        return json.dumps({"ms": ms_val, "xp": xp, "message": f"{ms_val} ms — {tier} (+{xp} XP)"}, ensure_ascii=False)


def export_unified_v2(pet_id, memory_dir, pet_def_json="{}", appearance_json="{}", routine_json="{}", custom_dir=""):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        if live is not None:
            live.save(force=True)
            p = live.progression
            care = live.care.snapshot()
        else:
            p = ProgressionState(Path(memory_dir) / "progression.json")
            ad = read_json(Path(memory_dir) / "android.json", {})
            care = ad.get("care", {}) if isinstance(ad, dict) else {}
        custom = list_custom_pets(Path(custom_dir)) if custom_dir else {}
        bundle = export_bundle(
            pet_id=pet_id,
            memory_dir=Path(memory_dir),
            origin="android",
            pet_definition=json.loads(pet_def_json) if pet_def_json else {},
            appearance=json.loads(appearance_json) if appearance_json else {},
            progression=p.to_dict(),
            care=care,
            routine=json.loads(routine_json) if routine_json else {},
            custom_pets=custom,
            scope="full",
        )
        return json.dumps(bundle, ensure_ascii=False, indent=2)


def validate_and_apply_unified(raw_json, dest_dir, custom_dir="", expected_pet_id=""):
    bundle = validate_bundle(raw_json, expected_pet_id=expected_pet_id or None)
    with _LIVE_LOCK:
        if custom_dir and bundle.get("custom_pets"):
            for cid, cdef in bundle["custom_pets"].items():
                try:
                    save_custom_pet(Path(custom_dir), cid, cdef)
                except Exception:
                    pass
        if bundle.get("brain_files"):
            apply_brain_files_atomic(Path(dest_dir), bundle["brain_files"], merge=True)
        if bundle.get("progression"):
            write_json(Path(dest_dir) / "progression.json", bundle["progression"])
        if bundle.get("care") and isinstance(bundle["care"], dict):
            ad = read_json(Path(dest_dir) / "android.json", {})
            if not isinstance(ad, dict):
                ad = {}
            ad["care"] = bundle["care"]
            write_json(Path(dest_dir) / "android.json", ad)
        live = _live_for(dest_dir)
        if live is not None:
            live.reload_from_disk()
    return json.dumps(bundle, ensure_ascii=False)


def start_lan_server_api(mode, role, bundle_json=""):
    global _LAN_SERVER, _LAN_LAST_RECEIVED
    with _LAN_LOCK:
        if _LAN_SERVER is not None:
            _LAN_SERVER.stop()
        _LAN_LAST_RECEIVED = None
        provider = (lambda: json.loads(bundle_json)) if (role in ("send", "sync") and bundle_json) else None

        def _on_recv(bundle, recv_mode):
            global _LAN_LAST_RECEIVED
            _LAN_LAST_RECEIVED = {"event": "received", "bundle": bundle, "mode": recv_mode}

        def _on_pulled(pull_mode):
            global _LAN_LAST_RECEIVED
            _LAN_LAST_RECEIVED = {"event": "pulled", "mode": pull_mode}

        def _on_synced(merged):
            global _LAN_LAST_RECEIVED
            _LAN_LAST_RECEIVED = {"event": "synced", "bundle": merged, "mode": "sync"}

        _LAN_SERVER = LanSyncServer(
            device_name="Pestinha+ Android",
            mode="sync" if role == "sync" else mode,
            role=role,
            on_receive=_on_recv,
            on_pulled=_on_pulled,
            on_synced=_on_synced,
            bundle_provider=provider,
            timeout_seconds=300,
        )
        info = _LAN_SERVER.start()
        return json.dumps(info)


def stop_lan_server_api():
    global _LAN_SERVER
    with _LAN_LOCK:
        if _LAN_SERVER is not None:
            _LAN_SERVER.stop()
            _LAN_SERVER = None
    return "ok"


def poll_lan_received_api():
    global _LAN_LAST_RECEIVED
    with _LAN_LOCK:
        if _LAN_LAST_RECEIVED is None:
            return ""
        data = _LAN_LAST_RECEIVED
        _LAN_LAST_RECEIVED = None
        return json.dumps(data, ensure_ascii=False)


def parse_pairing_input_api(peer_input):
    return json.dumps(parse_pairing_input(peer_input), ensure_ascii=False)


def lan_push_api(peer_input, pin_override, mode, bundle_json):
    parsed = parse_pairing_input(peer_input)
    pin = (pin_override or "").strip() or parsed["pin"]
    res = send_bundle_to_peer(parsed["host"], parsed["port"], pin, json.loads(bundle_json), mode=mode)
    return json.dumps(res)


def lan_pull_api(peer_input, pin_override):
    parsed = parse_pairing_input(peer_input)
    pin = (pin_override or "").strip() or parsed["pin"]
    res = pull_bundle_from_peer(parsed["host"], parsed["port"], pin)
    return json.dumps(res, ensure_ascii=False)


def lan_sync_api(peer_input, pin_override, local_bundle_json):
    parsed = parse_pairing_input(peer_input)
    pin = (pin_override or "").strip() or parsed["pin"]
    res = sync_bundle_with_peer(parsed["host"], parsed["port"], pin, json.loads(local_bundle_json))
    return json.dumps(res, ensure_ascii=False)


def qr_matrix_json(text):
    return json.dumps(encode_qr_matrix(str(text)))


def inventory_api(memory_dir, action="status", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        inv = live.inventory if live is not None else PetInventory(mem / "inventory.json")
        shop = live.shop if live is not None else PetShopState(mem / "shop.json")
        prog = live.progression if live is not None else ProgressionState(mem / "progression.json")
        item_id = str(data.get("item", "") or "")
        msg = ""
        ok = True
        if action == "take":
            if item_id == "treat":
                if not shop.consume_treat():
                    ok, msg = False, "Sem petiscos no estoque! Compre na Loja."
                else:
                    inv.set_out("treat", True, auto=False)
                    msg = "Petisco jogado na tela!"
            elif not inv.is_owned(item_id):
                ok, msg = False, "Desbloqueie este item primeiro na Loja de Pesticoins."
            else:
                inv.set_out(item_id, True, auto=False)
                if live is not None and item_id == "notebook":
                    live.notebook = True
                if live is not None and item_id == "ball":
                    live._ball_out = True
                prog.record_event("item_managed", detail=f"Pegou {item_id}")
                shop.earn("item_managed")
                msg = f"Item '{item_id}' retirado da mochila!"
        elif action == "stow":
            inv.set_out(item_id, False, auto=False)
            if live is not None and item_id == "notebook":
                live.notebook = False
            if live is not None and item_id == "ball":
                live._ball_out = False
            prog.record_event("item_managed", detail=f"Guardou {item_id}")
            shop.earn("item_managed")
            msg = f"Item '{item_id}' guardado na mochila!"
        elif action == "lock":
            locked = bool(data.get("locked", False))
            inv.set_locked(item_id, locked)
            msg = "Item travado." if locked else "Item destravado."
        inv.save()
        shop.save()
        prog.save()
        return json.dumps({
            "ok": ok,
            "message": msg,
            "items": inv.catalog_status(),
            "coins": shop.coins,
            "treats_stock": shop.treats_stock,
            "notebook_theme": shop.notebook_theme,
        }, ensure_ascii=False)


def shop_api(memory_dir, action="status", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        inv = live.inventory if live is not None else PetInventory(mem / "inventory.json")
        shop = live.shop if live is not None else PetShopState(mem / "shop.json")
        prog = live.progression if live is not None else ProgressionState(mem / "progression.json")
        res = {"ok": True, "message": ""}
        if action == "buy":
            res = shop.buy(str(data.get("item", "")), inventory=inv)
            if res.get("ok") and not res.get("already_owned"):
                prog.record_event("shop_buy", detail=res.get("message", ""))
        elif action == "equip_theme":
            th = str(data.get("theme", "classic"))
            ok = shop.equip_notebook_theme(th)
            res = {"ok": ok, "message": f"Tema '{th}' aplicado!" if ok else "Compre este tema na loja primeiro."}
        elif action == "earn":
            g = shop.earn(str(data.get("event", "")), bonus=int(data.get("bonus", 0) or 0))
            res = {"ok": True, "gained": g, "message": f"+{g} Pesticoins"}
        inv.save()
        shop.save()
        prog.save()
        return json.dumps({
            **res,
            "coins": shop.coins,
            "total_earned": shop.total_earned,
            "treats_stock": shop.treats_stock,
            "notebook_theme": shop.notebook_theme,
            "has_umbrella": shop.has_item("guarda_chuva"),
            "has_scarf": shop.has_item("cachecol"),
            "has_stars": shop.has_item("efeito_estelar"),
            "themes": NOTEBOOK_THEMES,
            "catalog": shop.catalog_status(),
        }, ensure_ascii=False)


def pet_computer_api(memory_dir, action="health", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    if action == "weather":
        city = str(data.get("city", "São Paulo") or "São Paulo").strip()
        lat = data.get("lat")
        lon = data.get("lon")
        try:
            if data.get("search") or lat is None or lon is None:
                found = search_city_open_meteo(city)
                if not found:
                    return json.dumps({"ok": False, "error": f"Cidade '{city}' não encontrada."}, ensure_ascii=False)
                city, lat, lon = found["name"], found["lat"], found["lon"]
            w = fetch_weather_open_meteo(float(lat), float(lon), city_name=city)
            w["ok"] = True
            return json.dumps(w, ensure_ascii=False)
        except Exception as err:
            return json.dumps({"ok": False, "error": str(err)}, ensure_ascii=False)
    if action == "markets":
        try:
            q = fetch_quotes_brl()
            q["ok"] = True
            return json.dumps(q, ensure_ascii=False)
        except Exception as err:
            return json.dumps({"ok": False, "error": str(err)}, ensure_ascii=False)
    if action == "health":
        h = evaluate_system_health(
            cpu_pct=data.get("cpu_pct"),
            ram_pct=data.get("ram_pct"),
            disk_pct=data.get("disk_pct"),
            battery_pct=data.get("battery_pct"),
            plugged=data.get("plugged"),
            temp_c=data.get("temp_c"),
        )
        h["ok"] = True
        return json.dumps(h, ensure_ascii=False)
    if action == "melody":
        mel = compose_melody(mood=str(data.get("mood", "feliz") or "feliz"))
        mel["ok"] = True
        return json.dumps(mel, ensure_ascii=False)
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        prog = live.progression if live is not None else ProgressionState(mem / "progression.json")
        shop = live.shop if live is not None else PetShopState(mem / "shop.json")
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=str(data.get("pet_id", "bryan")))
        rep_store = live.daily_reports if live is not None else DailyReportStore(mem / "daily_reports.json")
        inv = live.inventory if live is not None else PetInventory(mem / "inventory.json")
        if action == "report":
            rep = build_daily_report(
                pet_name=str(data.get("pet_name") or (live.name if live else "Pet")),
                level=prog.level,
                xp=prog.xp,
                coins=shop.coins,
                iq=cog.iq_score(),
                emotion=str(data.get("emotion", "feliz") or "feliz"),
                water_today=int(data.get("water_today", 0) or 0),
                tasks_done=int(data.get("tasks_done", 0) or 0),
                tasks_total=int(data.get("tasks_total", 0) or 0),
                news_read=int(data.get("news_read", 0) or 0),
                focus_sessions=int(prog.stats.get("focus_done", 0)),
                weather_summary=str(data.get("weather_summary", "") or ""),
            )
            rep_store.add_report(rep)
            rep_store.save()
            prog.record_event("daily_report", detail="Cápsula Diária Android")
            shop.earn("daily_report")
            prog.save()
            shop.save()
            return json.dumps({"ok": True, "report": rep, "coins": shop.coins}, ensure_ascii=False)
        if action == "reports_list":
            return json.dumps({"ok": True, "reports": rep_store.reports}, ensure_ascii=False)
        if action == "command":
            line = str(data.get("line", "") or "")
            side_actions = []

            def _bp(_a):
                return "\n".join(
                    f"- {r['nome']} ({r['id']}): {'Bloqueado' if not r['owned'] else ('Na tela' if r['out'] else 'Na mochila')}"
                    for r in inv.catalog_status()
                )

            def _take(iid):
                res_t = json.loads(inventory_api(memory_dir, "take", json.dumps({"item": iid})))
                if res_t.get("ok"):
                    side_actions.append({"op": "take", "item": iid})
                return res_t.get("message", "")

            def _stow(iid):
                res_s = json.loads(inventory_api(memory_dir, "stow", json.dumps({"item": iid})))
                if res_s.get("ok"):
                    side_actions.append({"op": "stow", "item": iid})
                return res_s.get("message", "")

            handlers = {
                "news": lambda _a: side_actions.append({"op": "news"}) or "Abrindo Radar de Notícias 100% PT-BR...",
                "weather": lambda a: side_actions.append({"op": "weather", "city": a}) or f"Consultando clima para '{a or 'sua cidade'}'...",
                "markets": lambda _a: side_actions.append({"op": "markets"}) or "Consultando Dólar, Euro e Bitcoin (BRL)...",
                "health": lambda _a: side_actions.append({"op": "health"}) or "Verificando bateria, temperatura, RAM e armazenamento...",
                "focus": lambda a: side_actions.append({"op": "focus", "arg": a}) or "Modo Foco ativado no notebook PetOS!",
                "studio": lambda _a: side_actions.append({"op": "melody"}) or "Compondo e tocando melodia chiptune...",
                "report": lambda _a: json.loads(pet_computer_api(memory_dir, "report", payload_json))["report"]["text"],
                "backpack": _bp,
                "take": _take,
                "stow": _stow,
                "coins": lambda _a: f"Saldo: {shop.coins} Pesticoins (Petiscos: {shop.treats_stock})",
            }
            out = parse_and_run_command(line, handlers)
            out["side_actions"] = side_actions
            return json.dumps(out, ensure_ascii=False)
    return json.dumps({"ok": False, "error": f"Ação desconhecida: {action}"}, ensure_ascii=False)


def interactive_card_api(memory_dir, action, payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        cog = live.cognitive if live is not None else CognitiveBrain(mem / "cognitive_v3.json", pet_id=str(data.get("pet_id", "bryan")))
        prog = live.progression if live is not None else ProgressionState(mem / "progression.json")
        shop = live.shop if live is not None else PetShopState(mem / "shop.json")
        if action == "generate":
            unlocked = ["oculos", "gravata", "laco", "barba", "faixa", "elmo_viking"] + prog.unlocked_accessories()
            owned_themes = shop.owned_notebook_themes()
            card = generate_interactive_card(
                kind=data.get("kind") or None,
                owner_name=cog.get_owner_name(),
                unlocked_accessories=unlocked,
                owned_themes=owned_themes,
                cognitive=cog,
            )
            return json.dumps({"ok": True, "card": card}, ensure_ascii=False)
        if action == "custom":
            card = build_custom_poll(str(data.get("question", "")), list(data.get("options") or []), owner_name=cog.get_owner_name())
            return json.dumps({"ok": card is not None, "card": card}, ensure_ascii=False)
        if action == "resolve":
            card = data.get("card") if isinstance(data.get("card"), dict) else {}
            opt_id = str(data.get("option_id", ""))
            res = resolve_card_choice(card, opt_id, cognitive=cog, owner_name=cog.get_owner_name())
            if res.get("coins", 0) > 0:
                shop.coins += int(res["coins"])
                shop.total_earned += int(res["coins"])
                shop.save()
            cog.save()
            if live is not None:
                live.drives.touched("poll")
                live.drives.stimulate("poll")
                live.sad.relieve(0.22)
                live._record_xp("chat", detail="Enquete Android")
            return json.dumps(res, ensure_ascii=False)
        if action == "dismiss":
            card = data.get("card") if isinstance(data.get("card"), dict) else {}
            cog.observe_attention(False, weight=0.8)
            cog.record_contextual_feedback("card_kind", str(card.get("kind", "poll")), -0.25)
            cog.save()
            return json.dumps({"ok": True}, ensure_ascii=False)
    return json.dumps({"ok": False}, ensure_ascii=False)


def emotion_debug_api(memory_dir, pet_id="bryan", pet_name="", owner_name=""):
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        if live is not None:
            rep = live.emotion_debug_report()
            return json.dumps(rep, ensure_ascii=False)
        mem = Path(memory_dir)
        prof = dict(PROFILES["normal"])
        drives = Drives()
        drives.load(mem / "drives.json", prof)
        data = read_json(mem / "android.json", {})
        care = CareState(data.get("care") if isinstance(data, dict) else None)
        protest = Protesto(mem / "cartazes.txt", mem / "protest.json")
        protest.load(prof)
        sad = Protesto(mem / "cartazes.txt", mem / "sad_protest.json", "tristeza")
        sad_prof = dict(
            prof,
            grievance_up=prof["sad_up"],
            grievance_down=prof["sad_down"],
            stage_up=prof["sad_stage_up"],
        )
        sad.load(sad_prof)
        cog = CognitiveBrain(mem / "cognitive_v3.json", pet_id=str(pet_id or "bryan"))
        em = "bravo" if protest.stage >= 2 else "triste" if sad.stage >= 2 else "observando"
        rep = build_emotion_debug_report(
            pet_name=str(pet_name or pet_id or "Pet"),
            owner_name=str(owner_name or cog.get_owner_name()),
            emotion_state=None,
            current_emotion=em,
            brain=None,
            drives=drives,
            care=care,
            protest=protest,
            sad=sad,
            intensities=drives.channels(),
            motor_activity={},
            activity="livre",
            asleep=False,
            caressing=False,
            at_desk=False,
            in_corner=False,
            in_flight=False,
            cognitive=cog,
            autonomy_level="full",
        )
        rep["source"] = "Memória salva (pet recolhido)"
        rep["formatted_text"] = format_emotion_debug_text(rep)
        return json.dumps(rep, ensure_ascii=False)


def free_expression_api(memory_dir, action="trigger", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        pet_id = live.pet_id if live is not None else str(data.get("pet_id", "bryan"))
        pet_name = live.name if live is not None else str(data.get("pet_name", "Pet"))
        owner_name = live.cognitive.get_owner_name() if live is not None else str(data.get("owner_name", ""))
        emotion = live.emotion.current if live is not None else str(data.get("emotion", "curioso"))
        si = live.self_identity if live is not None else AutonomousPreferenceEngine(mem / "self_identity.json", pet_id=pet_id)
        me = live.meme_engine if live is not None else MemeEngine(mem / "meme_state.json", memes_dir=mem / "memes")
        vm = live.vector_memory if live is not None else SemanticVectorMemory(mem / "vector_rag.db", max_entries=5000)
        comp = live.expr_composer if live is not None else ProceduralExpressionComposer()
        if action == "set_mode" and live is not None:
            live.initiative_mode = normalize_initiative_mode(data.get("mode"))
            return json.dumps({"ok": True, "mode": live.initiative_mode}, ensure_ascii=False)
        if action == "meme_feedback":
            me.record_feedback(str(data.get("template", "classic_meme")), bool(data.get("liked", True)))
            me.save()
            if live is not None:
                live._record_xp("meme_sent", detail="Feedback de meme")
            return json.dumps({"ok": True, "likes": me.likes, "dislikes": me.dislikes}, ensure_ascii=False)
        if action == "compose_music":
            track = compose_polyphonic_track(style=str(data.get("style", "")), mood=emotion, bars=3)
            return json.dumps({
                "ok": True,
                "title": track["title"],
                "style": track["style"],
                "duration_s": track["duration_s"],
                "notes": track["notes"],
            }, ensure_ascii=False)
        rag = vm.search(f"{emotion} {owner_name}", top_k=3)
        intent = comp.compose(
            pet_name=pet_name,
            owner_name=owner_name,
            emotion=emotion,
            activity=live.context if live is not None else "livre",
            hour=datetime.now().hour,
            self_identity=si,
            meme_engine=me,
            rag_memories=rag,
        )
        if live is not None:
            live._record_xp("free_expression", detail=f"Expressão livre ({intent.get('action')})")
            if intent.get("text"):
                vm.remember(intent["text"], kind="free_expr", tags=str(intent.get("action", "")))
        else:
            vm.close()
        return json.dumps({"ok": True, "intent": intent}, ensure_ascii=False)


def self_identity_api(memory_dir, action="status", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        si = live.self_identity if live is not None else AutonomousPreferenceEngine(mem / "self_identity.json", pet_id=str(data.get("pet_id", "bryan")))
        if action == "opinion":
            op = si.express_opinion(str(data.get("domain", "topics")), str(data.get("item", "musica")), owner_name=str(data.get("owner_name", "")))
            return json.dumps({"ok": True, **op}, ensure_ascii=False)
        if action == "reinforce":
            sc = si.reinforce_experience(str(data.get("domain", "topics")), str(data.get("item", "musica")), valence=float(data.get("valence", 0.5)), reason=str(data.get("reason", "")))
            si.save()
            return json.dumps({"ok": True, "score": sc}, ensure_ascii=False)
        return json.dumps({"ok": True, **si.snapshot()}, ensure_ascii=False)


def self_modules_api(memory_dir, action="list", payload_json="{}"):
    data = json.loads(payload_json) if payload_json else {}
    with _LIVE_LOCK:
        live = _live_for(memory_dir)
        mem = Path(memory_dir)
        forge = live.module_forge if live is not None else SelfModuleForge(mem / "self_modules", index_path=mem / "self_modules_index.json")
        if action == "forge":
            res = forge.forge_offline_combinatorial(goal_hint=str(data.get("goal", "")))
            if res.get("ok") and live is not None:
                live.cognitive.forged_modules_count = len(forge.modules)
                live.cognitive.save()
                live._record_xp("module_forged", detail=res["meta"]["title"])
            return json.dumps(res, ensure_ascii=False)
        if action == "toggle":
            ok = forge.toggle_module(str(data.get("slug", "")), bool(data.get("active", True)))
            return json.dumps({"ok": ok}, ensure_ascii=False)
        if action == "delete":
            ok = forge.delete_module(str(data.get("slug", "")))
            return json.dumps({"ok": ok}, ensure_ascii=False)
        if action == "tick":
            props = forge.tick_active_modules(lambda st: PetSandboxAPI(state_store=st, emotion=live.emotion.current if live else "curioso"))
            forge.save()
            return json.dumps({"ok": True, "proposals": props, "active_count": forge.active_count()}, ensure_ascii=False)
        if action == "source":
            return json.dumps({"ok": True, "code": forge.read_module_source(str(data.get("slug", "")))}, ensure_ascii=False)
        return json.dumps({"ok": True, "modules": forge.list_modules(), "active_count": forge.active_count()}, ensure_ascii=False)
