from __future__ import annotations

import hashlib
import math
import time
from datetime import date
from pathlib import Path

from ..store import read_json, write_json

UNLOCKABLE_ACCESSORIES = {
    "coroa": {
        "nome": "Coroa Real",
        "cor_padrao": "#ffd54f",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "fone_gamer": {
        "nome": "Fone Gamer",
        "cor_padrao": "#4fc3f7",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "chapeu_mago": {
        "nome": "Chapéu de Mago",
        "cor_padrao": "#7e57c2",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "oculos_escuros": {
        "nome": "Óculos Escuros",
        "cor_padrao": "#263238",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "aura_neon": {
        "nome": "Aura Neon",
        "cor_padrao": "#00e5ff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "cartola": {
        "nome": "Cartola Mágica",
        "cor_padrao": "#26222e",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "capa": {
        "nome": "Capa de Super-Herói",
        "cor_padrao": "#e53935",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "bigode": {
        "nome": "Bigode de Detetive",
        "cor_padrao": "#5d4037",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "pirata": {
        "nome": "Chapéu de Pirata",
        "cor_padrao": "#1e272e",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "asas": {
        "nome": "Asas Pixeladas",
        "cor_padrao": "#80deea",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "halo_sinaptico": {
        "nome": "Halo Sináptico",
        "cor_padrao": "#00f5d4",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "oculos_neural": {
        "nome": "Óculos Neural",
        "cor_padrao": "#7c4dff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "coroa_quantica": {
        "nome": "Coroa Quântica",
        "cor_padrao": "#00e5ff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "asas_fotonicas": {
        "nome": "Asas Fotônicas",
        "cor_padrao": "#ff6ec7",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "visor_holografico": {
        "nome": "Visor Holográfico",
        "cor_padrao": "#18ffff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "colar_runico": {
        "nome": "Colar Rúnico",
        "cor_padrao": "#ffd740",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "aura_singularidade": {
        "nome": "Aura Singularidade",
        "cor_padrao": "#b388ff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "antena_cosmica": {
        "nome": "Antena Cósmica",
        "cor_padrao": "#69f0ae",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "colar_pizza": {
        "nome": "Colar de Pizza",
        "cor_padrao": "#ffb300",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "juba_neon": {
        "nome": "Juba & Fones Neon",
        "cor_padrao": "#00f0ff",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "coleira_goodboy": {
        "nome": "Coleira Good Boy",
        "cor_padrao": "#29b6f6",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "chapeu_chef": {
        "nome": "Chapéu de Chef Maker",
        "cor_padrao": "#f5f4ec",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
    "chifres_dragao": {
        "nome": "Chifres Angel Dragon",
        "cor_padrao": "#d4eefc",
        "requisito": "Liberado desde o início",
        "min_level": 1,
    },
}

ACHIEVEMENTS: list[dict] = [
    {"id": "primeiro_carinho", "titulo": "Primeiro Carinho", "descricao": "Faça seu primeiro carinho no pet.", "xp": 30, "icone": "heart"},
    {"id": "coracao_quentinho", "titulo": "Coração Quentinho", "descricao": "Acumule 25 carinhos no pet.", "xp": 80, "icone": "hearts"},
    {"id": "chef_dedicado", "titulo": "Chef Dedicado", "descricao": "Sirva 5 lanchinhos ou cuidados.", "xp": 60, "icone": "food"},
    {"id": "hidratacao_em_dia", "titulo": "Hidratação em Dia", "descricao": "Registre 4 copos de água na rotina.", "xp": 60, "icone": "water"},
    {"id": "mestre_foco", "titulo": "Mestre do Foco", "descricao": "Complete uma sessão de Foco/Pomodoro ou trabalhe com o pet.", "xp": 75, "icone": "focus"},
    {"id": "tarefas_cumpridas", "titulo": "Entrega Feita", "descricao": "Conclua 3 tarefas no painel de rotina.", "xp": 70, "icone": "task"},
    {"id": "quebrador_blocos", "titulo": "Quebrador de Blocos", "descricao": "Quebre 20 blocos no Quebra-blocos transparente.", "xp": 70, "icone": "brick"},
    {"id": "artilheiro_estilingue", "titulo": "Artilheiro do Estilingue", "descricao": "Derrube 10 alvos no Estilingue transparente.", "xp": 80, "icone": "slingshot"},
    {"id": "campea_arcade", "titulo": "Campeão dos Mini-Games", "descricao": "Vença uma fase em qualquer mini-game.", "xp": 90, "icone": "trophy"},
    {"id": "sobrevivente_revolucao", "titulo": "Sobrevivente da Revolução", "descricao": "Acalme um protesto ou sobreviva a uma revolução.", "xp": 85, "icone": "flag"},
    {"id": "sabio_curioso", "titulo": "Sábio Curioso", "descricao": "Converse no chat ou interaja 25 vezes com o pet.", "xp": 65, "icone": "spark"},
    {"id": "dupla_dinamica", "titulo": "Dupla Dinâmica", "descricao": "Ative o Modo Duo com dois pets na tela.", "xp": 70, "icone": "duo"},
    {"id": "criador_de_mundos", "titulo": "Criador de Mundos", "descricao": "Crie um personagem próprio no Pet Studio.", "xp": 90, "icone": "studio"},
    {"id": "viajante_portal", "titulo": "Viajante Interdimensional", "descricao": "Teletransporte ou sincronize o pet entre PC e Android.", "xp": 100, "icone": "portal"},
    {"id": "colecionador_estilos", "titulo": "Estilista de Tela", "descricao": "Combine 2 ou mais acessórios ao mesmo tempo.", "xp": 60, "icone": "style"},
    {"id": "lenda_pestinha", "titulo": "Lenda do Pestinha+", "descricao": "Alcance o Nível 5 com seu companheiro.", "xp": 150, "icone": "crown"},
    {"id": "cacador_de_bugs", "titulo": "Caçador de Bugs", "descricao": "Capture 10 insetos digitais no Caça-Bugs Transparente.", "xp": 95, "icone": "bug"},
    {"id": "pego_no_flagra", "titulo": "Pego no Flagra!", "descricao": "Desmascare o pet trapaceando no Jokenpô Trapaceiro.", "xp": 90, "icone": "pirate"},
    {"id": "mestre_dos_truques", "titulo": "Mestre dos Truques", "descricao": "Ensine 2 truques ou gire a Roleta da Zueira 3 vezes.", "xp": 85, "icone": "magic"},
    {"id": "comediante_nato", "titulo": "Comediante Nato", "descricao": "Ria de 5 piadas ou assista 3 shows de dança/drama.", "xp": 80, "icone": "comedy"},
    {"id": "genio_pixelado", "titulo": "Gênio Pixelado", "descricao": "Consolide o sono 2 vezes ou acerte 5 perguntas no Quiz.", "xp": 110, "icone": "brain"},
    {"id": "guardiao_da_rotina", "titulo": "Guardião das Missões", "descricao": "Complete 3 missões diárias divertidas.", "xp": 120, "icone": "wings"},
    {"id": "piloto_aereo", "titulo": "Piloto de Jetpack", "descricao": "Decole 5 vezes usando o Jetpack Voador.", "xp": 85, "icone": "jetpack"},
    {"id": "leitor_informado", "titulo": "Leitor Informado", "descricao": "Leia ou acompanhe 5 notícias em português no Radar.", "xp": 75, "icone": "news"},
    {"id": "dono_organizado", "titulo": "Mochila Organizada", "descricao": "Veja o pet guardar ou pegar itens sozinho 5 vezes.", "xp": 80, "icone": "backpack"},
    {"id": "mestre_petos", "titulo": "Operador do PetOS", "descricao": "Use 3 funções diferentes no notebook do pet.", "xp": 90, "icone": "terminal"},
    {"id": "colecionador_loja", "titulo": "Mestre dos Brinquedos", "descricao": "Experimente vários brinquedos livres e temas do notebook.", "xp": 85, "icone": "fun"},
    {"id": "cacador_de_laser", "titulo": "Caçador de Laser", "descricao": "Capture petiscos ou brinque com os brinquedos físicos 5 vezes.", "xp": 80, "icone": "laser"},
    {"id": "mente_milionaria", "titulo": "Mente Milionária", "descricao": "Consolide ou evolua o Super Cérebro LIF de mais de 1 milhão de sinapses.", "xp": 120, "icone": "synapse"},
    {"id": "sonhador_lucido", "titulo": "Sonhador Lúcido", "descricao": "Registre 3 sonhos gerados no diário de sonhos do pet.", "xp": 100, "icone": "dream"},
    {"id": "estrategista_autonomo", "titulo": "Estrategista Autônomo", "descricao": "Veja o pet completar 3 metas próprias da pilha de objetivos.", "xp": 110, "icone": "goal"},
    {"id": "telepatia_afetiva", "titulo": "Telepatia Afetiva", "descricao": "Acumule 5 momentos de empatia e vínculo afetivo com oxitocina.", "xp": 95, "icone": "empathy"},
    {"id": "metacognicao_desperta", "titulo": "Metacognição Desperta", "descricao": "Registre 5 insights de autoconsciência ou leituras no Modo Debug.", "xp": 105, "icone": "metacog"},
    {"id": "arquitetura_cosmica", "titulo": "Arquitetura Cósmica", "descricao": "Alcance o Nível 10 ou conquiste 15 marcos com o pet.", "xp": 180, "icone": "cosmos"},
    {"id": "primeira_voz", "titulo": "Voz Viva", "descricao": "Ouça o pet falar pela primeira vez com voz emocional.", "xp": 75, "icone": "spark"},
    {"id": "mestre_sussurro_grito", "titulo": "Sussurro & Trovão", "descricao": "Experimente o pet sussurrando ou gritando com restauração de volume.", "xp": 95, "icone": "spark"},
    {"id": "papo_no_microfone", "titulo": "Conversa ao Vivo", "descricao": "Converse por voz com o pet usando o microfone.", "xp": 100, "icone": "chat"},
    {"id": "dj_sinaptico", "titulo": "DJ Sináptico", "descricao": "Ouça 3 músicas compostas ou escolhidas pelo pet.", "xp": 90, "icone": "musicbox"},
    {"id": "fabrica_de_memes", "titulo": "Fábrica de Memes", "descricao": "Receba 3 memes ou imagens enviados espontaneamente pelo pet.", "xp": 95, "icone": "fun"},
    {"id": "artista_da_tela", "titulo": "Artista da Tela", "descricao": "Veja o pet criar um desenho ou pixel-art ao vivo.", "xp": 100, "icone": "studio"},
    {"id": "explorador_14_brinquedos", "titulo": "Parque Completo", "descricao": "Interaja com os novos brinquedos interativos da mochila livre.", "xp": 110, "icone": "ball"},
    {"id": "espectro_18_emocoes", "titulo": "Alma Multifacetada", "descricao": "Presencie o pet expressando novas emoções vivas.", "xp": 110, "icone": "hearts"},
    {"id": "opiniao_propria", "titulo": "Personalidade Própria", "descricao": "Veja o pet formar e defender gostos e desgostos próprios.", "xp": 115, "icone": "brain"},
    {"id": "memoria_vetorial", "titulo": "Memória Semântica", "descricao": "Indexe e recupere lembranças no RAG vetorial do pet.", "xp": 120, "icone": "synapse"},
    {"id": "forjador_de_modulos", "titulo": "Auto-Evolução (Forge)", "descricao": "Veja o pet escrever, testar e ativar seu próprio módulo de aprendizado.", "xp": 160, "icone": "terminal"},
    {"id": "motor_cuda_extremo", "titulo": "Supernova CUDA", "descricao": "Ative o motor neural extremo na placa de vídeo RTX.", "xp": 180, "icone": "cosmos"},
    {"id": "espirito_livre", "titulo": "Espírito 100% Livre", "descricao": "Receba 5 ações ou expressões inéditas inventadas pelo pet.", "xp": 140, "icone": "sparkles"},
    {"id": "singularidade_sinaptica", "titulo": "Singularidade Sináptica", "descricao": "Alcance o Nível 15 ou conquiste 25 marcos evolutivos.", "xp": 250, "icone": "crown"},
]

ACHIEVEMENTS_BY_ID = {a["id"]: a for a in ACHIEVEMENTS}

DAILY_MISSION_POOL = [
    {"id": "m_carinho", "titulo": "Dose de Carinho", "descricao": "Faça 3 carinhos no seu pet hoje.", "event": "caress", "target": 3, "xp": 40},
    {"id": "m_piada", "titulo": "Stand-up do Dia", "descricao": "Peça 2 piadas ou gire a Roleta da Zueira.", "event": "joke", "target": 2, "xp": 35},
    {"id": "m_bugs", "titulo": "Exterminador de Bugs", "descricao": "Capture 5 insetos no Caça-Bugs.", "event": "bug_caught", "target": 5, "xp": 50},
    {"id": "m_jokenpo", "titulo": "Duelo de Mãos", "descricao": "Jogue 2 rodadas de Jokenpô Trapaceiro.", "event": "jokenpo", "target": 2, "xp": 40},
    {"id": "m_quiz", "titulo": "Treino de Sinapses", "descricao": "Responda 2 perguntas no Quiz ou teste seu Reflexo.", "event": "quiz_ok", "target": 2, "xp": 45},
    {"id": "m_danca", "titulo": "Pista Liberada", "descricao": "Ative Dança, Modo Ninja ou Drama 2 vezes.", "event": "show_anim", "target": 2, "xp": 40},
    {"id": "m_truque", "titulo": "Professor de Pet", "descricao": "Ensine ou execute 1 truque personalizado.", "event": "trick", "target": 1, "xp": 45},
    {"id": "m_chat", "titulo": "Papo Cabeça", "descricao": "Envie 2 mensagens no Chat ou fale no microfone.", "event": "chat", "target": 2, "xp": 35},
    {"id": "m_meme", "titulo": "Chuva de Memes", "descricao": "Veja ou peça 2 memes/desenhos ao vivo do pet.", "event": "meme_sent", "target": 2, "xp": 45},
    {"id": "m_musica", "titulo": "Sessão Musical", "descricao": "Ouça o pet compor ou tocar 2 músicas.", "event": "music_played", "target": 2, "xp": 45},
]

EVENT_XP = {
    "caress": 8,
    "poke": 2,
    "care": 12,
    "water": 10,
    "focus_done": 35,
    "task_done": 25,
    "game_brick": 4,
    "game_win": 45,
    "slingshot_hit": 10,
    "slingshot_win": 50,
    "chat": 6,
    "duo_start": 20,
    "pet_created": 40,
    "teleport": 45,
    "protest_calmed": 30,
    "layered_style": 15,
    "work": 10,
    "bug_caught": 6,
    "jokenpo": 12,
    "cheat_caught": 35,
    "quiz_ok": 15,
    "reflex_ok": 15,
    "joke": 6,
    "roulette": 12,
    "show_anim": 10,
    "trick": 18,
    "sleep_consolidate": 25,
    "mission_done": 40,
    "jetpack_flight": 12,
    "news_read": 8,
    "item_managed": 6,
    "petos_app": 10,
    "shop_buy": 20,
    "treat_caught": 10,
    "daily_report": 20,
    "goal_completed": 30,
    "dream_recalled": 22,
    "metacog_insight": 15,
    "empathy_moment": 14,
    "voice_spoken": 8,
    "voice_dynamic": 15,
    "mic_chat": 14,
    "music_played": 12,
    "meme_sent": 14,
    "art_drawn": 18,
    "toy_play": 10,
    "emotion_expressed": 6,
    "self_opinion": 14,
    "vector_rag": 12,
    "module_forged": 45,
    "cuda_active": 35,
    "free_expression": 16,
}

MAX_JOURNAL = 120


def xp_for_level(level: int) -> int:
    lvl = max(1, int(level))
    if lvl <= 1:
        return 0
    n = lvl - 1
    return 100 * n + 25 * n * (n - 1)


def level_from_xp(xp: int) -> int:
    xp = max(0, int(xp))
    lvl = 1
    while xp >= xp_for_level(lvl + 1):
        lvl += 1
        if lvl >= 99:
            break
    return lvl


def _missions_for_day(day_str: str) -> list[dict]:
    digest = hashlib.sha256(f"pestinha-missions:{day_str}".encode("utf-8")).digest()
    pool = list(DAILY_MISSION_POOL)
    chosen = []
    idx = digest[0] % len(pool)
    for step in range(3):
        item = pool.pop((idx + digest[step + 1]) % len(pool))
        chosen.append({**item, "progress": 0, "done": False})
    return chosen


def _safe_int(val, default: int = 0, lo: int = 0, hi: int = 10_000_000) -> int:
    if isinstance(val, bool) or val is None:
        return default
    try:
        num = float(val)
        if not math.isfinite(num):
            return default
        return max(lo, min(hi, int(num)))
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_float(val, default: float = 0.0, lo: float = -1e12, hi: float = 1e12) -> float:
    if isinstance(val, bool) or val is None:
        return default
    try:
        num = float(val)
        if not math.isfinite(num):
            return default
        return max(lo, min(hi, num))
    except (TypeError, ValueError, OverflowError):
        return default


class ProgressionState:

    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.xp: int = 0
        self.stats: dict[str, int] = {}
        self.unlocked: dict[str, float] = {}
        self.journal: list[dict] = []
        self.daily_date: str = ""
        self.daily_missions: list[dict] = []
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()
        self.ensure_daily_missions()

    def ensure_daily_missions(self, day_str: str | None = None) -> list[dict]:
        today = day_str or date.today().isoformat()
        if self.daily_date != today or not self.daily_missions:
            self.daily_date = today
            self.daily_missions = _missions_for_day(today)
        return self.daily_missions

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        self.xp = _safe_int(data.get("xp", 0), 0, 0, 100_000_000)
        stats = data.get("stats", {})
        if isinstance(stats, dict):
            self.stats = {
                str(k)[:48]: _safe_int(v, 0, 0, 100_000_000)
                for k, v in list(stats.items())[:160]
                if isinstance(k, str) and not isinstance(v, bool)
            }
        unlocked = data.get("unlocked", {})
        if isinstance(unlocked, dict):
            self.unlocked = {
                str(k): _safe_float(v, 0.0, 0.0, 1e12)
                for k, v in unlocked.items()
                if k in ACHIEVEMENTS_BY_ID and not isinstance(v, bool)
            }
        journal = data.get("journal", [])
        if isinstance(journal, list):
            self.journal = [
                {
                    "ts": _safe_float(item.get("ts", 0), 0.0, 0.0, 1e12),
                    "kind": str(item.get("kind", "marco"))[:32],
                    "title": str(item.get("title", ""))[:120],
                    "detail": str(item.get("detail", ""))[:180],
                }
                for item in journal[-MAX_JOURNAL:]
                if isinstance(item, dict)
            ]
        d_date = data.get("daily_date")
        d_list = data.get("daily_missions")
        if isinstance(d_date, str) and isinstance(d_list, list) and d_list:
            self.daily_date = d_date[:16]
            self.daily_missions = [
                {
                    "id": str(m.get("id", ""))[:32],
                    "titulo": str(m.get("titulo", ""))[:80],
                    "descricao": str(m.get("descricao", ""))[:160],
                    "event": str(m.get("event", ""))[:32],
                    "target": _safe_int(m.get("target", 1), 1, 1, 1000),
                    "xp": _safe_int(m.get("xp", 25), 25, 5, 5000),
                    "progress": _safe_int(m.get("progress", 0), 0, 0, 1000),
                    "done": bool(m.get("done", False)),
                }
                for m in d_list[:5]
                if isinstance(m, dict) and m.get("id")
            ]

    def load(self):
        if self.path is None:
            return
        data = read_json(self.path, default=None)
        if isinstance(data, dict):
            self._load_dict(data)
            self.dirty = False

    def save(self):
        if self.path is None:
            return
        write_json(self.path, self.to_dict(), keep_backup=True)
        self.dirty = False

    @property
    def level(self) -> int:
        return level_from_xp(self.xp)

    def progress_in_level(self) -> tuple[int, int, float]:
        cur_lvl = self.level
        floor_xp = xp_for_level(cur_lvl)
        next_xp = xp_for_level(cur_lvl + 1)
        span = max(1, next_xp - floor_xp)
        into = max(0, self.xp - floor_xp)
        return into, span, min(1.0, into / span)

    def _log(self, kind: str, title: str, detail: str = ""):
        self.journal.append({
            "ts": round(time.time(), 2),
            "kind": kind,
            "title": title,
            "detail": detail,
        })
        if len(self.journal) > MAX_JOURNAL:
            self.journal = self.journal[-MAX_JOURNAL:]

    def award_xp(self, amount: int, reason: str = "", _before_level: int | None = None) -> dict:
        amount = max(0, int(amount))
        before_level = self.level if _before_level is None else int(_before_level)
        self.xp += amount
        self.dirty = True
        newly = self._evaluate_achievements()
        after_level = self.level
        leveled_up = after_level > before_level
        if leveled_up:
            self._log("level_up", f"Alcançou o Nível {after_level}!", reason or f"{self.xp} XP total")
            extra_ach = self._evaluate_achievements()
            if extra_ach:
                newly.extend(extra_ach)
        return {
            "xp_gained": amount,
            "xp": self.xp,
            "level": self.level,
            "leveled_up": leveled_up,
            "new_achievements": newly,
        }

    def _advance_missions(self, event_name: str, count: int) -> list[dict]:
        self.ensure_daily_missions()
        completed: list[dict] = []
        aliases = {
            "roulette": "joke",
            "reflex_ok": "quiz_ok",
            "mic_chat": "chat",
            "art_drawn": "meme_sent",
        }
        match_names = {event_name, aliases.get(event_name, "")}
        for m in self.daily_missions:
            if m["done"]:
                continue
            if m["event"] in match_names:
                m["progress"] = min(m["target"], m["progress"] + count)
                self.dirty = True
                if m["progress"] >= m["target"]:
                    m["done"] = True
                    self.stats["mission_done"] = self.stats.get("mission_done", 0) + 1
                    self.xp += int(m["xp"])
                    self._log("mission", f"Missão diária: {m['titulo']}", f"+{m['xp']} XP")
                    completed.append(dict(m))
        return completed

    def record_event(self, event_name: str, count: int = 1, detail: str = "") -> dict:
        count = max(1, int(count))
        before_level = self.level
        self.stats[event_name] = self.stats.get(event_name, 0) + count
        self.stats["total_interactions"] = self.stats.get("total_interactions", 0) + count
        self.dirty = True
        done_missions = self._advance_missions(event_name, count)
        xp_gain = EVENT_XP.get(event_name, 3) * count
        result = self.award_xp(xp_gain, reason=detail or event_name, _before_level=before_level)
        result["completed_missions"] = done_missions
        return result

    def _unlock(self, ach_id: str, newly: list[dict]):
        if ach_id in self.unlocked or ach_id not in ACHIEVEMENTS_BY_ID:
            return
        ach = ACHIEVEMENTS_BY_ID[ach_id]
        self.unlocked[ach_id] = round(time.time(), 2)
        self.xp += int(ach["xp"])
        self._log("achievement", f"Conquista: {ach['titulo']}", ach["descricao"])
        newly.append(dict(ach))

    def _evaluate_achievements(self) -> list[dict]:
        newly: list[dict] = []
        s = self.stats

        if s.get("caress", 0) >= 1:
            self._unlock("primeiro_carinho", newly)
        if s.get("caress", 0) >= 25:
            self._unlock("coracao_quentinho", newly)
        if s.get("care", 0) >= 5:
            self._unlock("chef_dedicado", newly)
        if s.get("water", 0) >= 4:
            self._unlock("hidratacao_em_dia", newly)
        if s.get("focus_done", 0) >= 1 or s.get("work", 0) >= 3:
            self._unlock("mestre_foco", newly)
        if s.get("task_done", 0) >= 3:
            self._unlock("tarefas_cumpridas", newly)
        if s.get("game_brick", 0) >= 20:
            self._unlock("quebrador_blocos", newly)
        if s.get("slingshot_hit", 0) >= 10:
            self._unlock("artilheiro_estilingue", newly)
        if s.get("game_win", 0) >= 1 or s.get("slingshot_win", 0) >= 1:
            self._unlock("campea_arcade", newly)
        if s.get("protest_calmed", 0) >= 1:
            self._unlock("sobrevivente_revolucao", newly)
        if s.get("chat", 0) >= 1 or s.get("total_interactions", 0) >= 25:
            self._unlock("sabio_curioso", newly)
        if s.get("duo_start", 0) >= 1:
            self._unlock("dupla_dinamica", newly)
        if s.get("pet_created", 0) >= 1:
            self._unlock("criador_de_mundos", newly)
        if s.get("teleport", 0) >= 1:
            self._unlock("viajante_portal", newly)
        if s.get("layered_style", 0) >= 1:
            self._unlock("colecionador_estilos", newly)
        if s.get("bug_caught", 0) >= 10:
            self._unlock("cacador_de_bugs", newly)
        if s.get("cheat_caught", 0) >= 1:
            self._unlock("pego_no_flagra", newly)
        if s.get("trick", 0) >= 2 or s.get("roulette", 0) >= 3:
            self._unlock("mestre_dos_truques", newly)
        if s.get("joke", 0) >= 5 or s.get("show_anim", 0) >= 3:
            self._unlock("comediante_nato", newly)
        if s.get("sleep_consolidate", 0) >= 2 or s.get("quiz_ok", 0) >= 5:
            self._unlock("genio_pixelado", newly)
        if s.get("mission_done", 0) >= 3:
            self._unlock("guardiao_da_rotina", newly)
        if s.get("jetpack_flight", 0) >= 5:
            self._unlock("piloto_aereo", newly)
        if s.get("news_read", 0) >= 5:
            self._unlock("leitor_informado", newly)
        if s.get("item_managed", 0) >= 5:
            self._unlock("dono_organizado", newly)
        if s.get("petos_app", 0) >= 3:
            self._unlock("mestre_petos", newly)
        if s.get("shop_buy", 0) >= 2 or s.get("toy_play", 0) >= 4:
            self._unlock("colecionador_loja", newly)
        if s.get("treat_caught", 0) >= 5 or s.get("toy_play", 0) >= 5:
            self._unlock("cacador_de_laser", newly)
        if s.get("sleep_consolidate", 0) >= 1 or s.get("goal_completed", 0) >= 1 or s.get("metacog_insight", 0) >= 2:
            self._unlock("mente_milionaria", newly)
        if s.get("dream_recalled", 0) >= 3:
            self._unlock("sonhador_lucido", newly)
        if s.get("goal_completed", 0) >= 3:
            self._unlock("estrategista_autonomo", newly)
        if s.get("empathy_moment", 0) >= 5:
            self._unlock("telepatia_afetiva", newly)
        if s.get("metacog_insight", 0) >= 5:
            self._unlock("metacognicao_desperta", newly)
        if s.get("voice_spoken", 0) >= 1:
            self._unlock("primeira_voz", newly)
        if s.get("voice_dynamic", 0) >= 1:
            self._unlock("mestre_sussurro_grito", newly)
        if s.get("mic_chat", 0) >= 1:
            self._unlock("papo_no_microfone", newly)
        if s.get("music_played", 0) >= 3:
            self._unlock("dj_sinaptico", newly)
        if s.get("meme_sent", 0) >= 3:
            self._unlock("fabrica_de_memes", newly)
        if s.get("art_drawn", 0) >= 1:
            self._unlock("artista_da_tela", newly)
        if s.get("toy_play", 0) >= 6:
            self._unlock("explorador_14_brinquedos", newly)
        if s.get("emotion_expressed", 0) >= 6:
            self._unlock("espectro_18_emocoes", newly)
        if s.get("self_opinion", 0) >= 3:
            self._unlock("opiniao_propria", newly)
        if s.get("vector_rag", 0) >= 3:
            self._unlock("memoria_vetorial", newly)
        if s.get("module_forged", 0) >= 1:
            self._unlock("forjador_de_modulos", newly)
        if s.get("cuda_active", 0) >= 1:
            self._unlock("motor_cuda_extremo", newly)
        if s.get("free_expression", 0) >= 5:
            self._unlock("espirito_livre", newly)
        if self.level >= 5:
            self._unlock("lenda_pestinha", newly)
        if self.level >= 10 or len(self.unlocked) >= 15:
            self._unlock("arquitetura_cosmica", newly)
        if self.level >= 15 or len(self.unlocked) >= 25:
            self._unlock("singularidade_sinaptica", newly)
        return newly

    def is_accessory_unlocked(self, accessory_id: str) -> bool:
        return True

    def unlocked_accessories(self) -> list[str]:
        return list(UNLOCKABLE_ACCESSORIES.keys())

    def to_dict(self) -> dict:
        self.ensure_daily_missions()
        into, span, frac = self.progress_in_level()
        return {
            "version": 3,
            "xp": self.xp,
            "level": self.level,
            "level_xp": into,
            "level_span": span,
            "level_fraction": round(frac, 4),
            "stats": dict(self.stats),
            "unlocked": dict(self.unlocked),
            "unlocked_accessories": self.unlocked_accessories(),
            "journal": list(self.journal),
            "daily_date": self.daily_date,
            "daily_missions": list(self.daily_missions),
        }

    def catalog_status(self) -> list[dict]:
        return [
            {
                **ach,
                "done": ach["id"] in self.unlocked,
                "unlocked_at": self.unlocked.get(ach["id"], 0),
            }
            for ach in ACHIEVEMENTS
        ]
