from __future__ import annotations

import math
import re
import time
from datetime import datetime
from pathlib import Path

from ..store import read_json, write_json
from .cognitive_v6_layers import (
    DOMAIN_LABELS,
    DreamReplayEngine,
    GoalStackEngine,
    MetacognitionLayer,
    OWNER_STATE_LABELS,
    OwnerMentalModel,
    SemanticHierarchy,
    WorkingMemoryBuffer,
)
from .cognitive_v7_layers import (
    AutobiographicalTimeline,
    DynamicSkillTree,
    HomeostaticPlasticityEngine,
)

COMEDY_STYLES = ("sarcasmo", "trocadilho", "filosofia", "caos", "carinho", "absurdo")
TRAIT_NAMES = (
    "zueiro",
    "carinhoso",
    "nerd",
    "caotico",
    "filosofo",
    "focado",
    "empatico",
    "criativo",
    "estrategista",
    "visionario",
)
TRICK_ACTIONS = ("dance", "ninja", "drama", "fireworks", "joke", "note", "spin", "caress")

COGNITIVE_STAGES = (
    (540, "Singularidade Sináptica"),
    (470, "Orquestrador Galáctico"),
    (410, "Arquiteto Autônomo"),
    (370, "Mente Evolutiva"),
    (340, "Supermente Quântica"),
    (310, "Consciência Cósmica"),
    (285, "Mente Hiperconectada"),
    (260, "Arquitetura Neural Viva"),
    (240, "Consciência Única"),
    (205, "Mente Singular"),
    (175, "Oráculo Pixelado"),
    (150, "Gênio Caótico"),
    (130, "Brilhante"),
    (112, "Malandro"),
    (96, "Esperto"),
    (0, "Curioso"),
)

HABIT_NAMES = (
    "musical",
    "fofoqueiro_audio",
    "timido_janelas",
    "cacador_cursor",
    "cinefilo",
    "observador",
)

_SLANG_STOPWORDS = {
    "para", "com", "sem", "como", "voce", "você", "aqui", "hoje", "agora", "isso", "essa",
    "esse", "mais", "muito", "pouco", "tudo", "nada", "quero", "fazer", "pode", "esta", "está",
    "estou", "estava", "sobre", "entre", "depois", "antes", "ainda", "tambem", "também", "quando",
    "onde", "porque", "porquê", "entao", "então", "assim", "olhar", "ver", "ouvir", "tela",
    "pela", "pelo", "pelos", "pelas", "numa", "num", "cada", "mesmo", "mesma", "sobre",
    "eles", "elas", "nosso", "nossa", "dele", "dela", "disse", "apos", "após", "contra",
    "novo", "nova", "novos", "novas", "brasil", "mundo", "noticia", "notícia", "matéria",
}

PET_DEFAULT_TRAITS = {
    "bryan": {"zueiro": 58.0, "carinhoso": 48.0, "nerd": 62.0, "caotico": 55.0, "filosofo": 35.0, "focado": 45.0, "empatico": 56.0, "criativo": 64.0, "estrategista": 54.0, "visionario": 60.0},
    "jorge": {"zueiro": 70.0, "carinhoso": 32.0, "nerd": 55.0, "caotico": 64.0, "filosofo": 40.0, "focado": 68.0, "empatico": 42.0, "criativo": 58.0, "estrategista": 72.0, "visionario": 66.0},
    "mimir": {"zueiro": 48.0, "carinhoso": 38.0, "nerd": 65.0, "caotico": 35.0, "filosofo": 78.0, "focado": 55.0, "empatico": 60.0, "criativo": 72.0, "estrategista": 74.0, "visionario": 76.0},
    "luna": {"zueiro": 44.0, "carinhoso": 74.0, "nerd": 52.0, "caotico": 38.0, "filosofo": 50.0, "focado": 52.0, "empatico": 78.0, "criativo": 66.0, "estrategista": 48.0, "visionario": 68.0},
    "lula": {"zueiro": 62.0, "carinhoso": 64.0, "nerd": 40.0, "caotico": 50.0, "filosofo": 62.0, "focado": 48.0, "empatico": 68.0, "criativo": 60.0, "estrategista": 64.0, "visionario": 58.0},
    "palacio": {"zueiro": 76.0, "carinhoso": 74.0, "nerd": 68.0, "caotico": 62.0, "filosofo": 52.0, "focado": 42.0, "empatico": 82.0, "criativo": 66.0, "estrategista": 58.0, "visionario": 56.0},
    "lupy": {"zueiro": 60.0, "carinhoso": 62.0, "nerd": 70.0, "caotico": 66.0, "filosofo": 48.0, "focado": 68.0, "empatico": 64.0, "criativo": 88.0, "estrategista": 62.0, "visionario": 82.0},
    "dokkie": {"zueiro": 68.0, "carinhoso": 90.0, "nerd": 46.0, "caotico": 64.0, "filosofo": 40.0, "focado": 50.0, "empatico": 86.0, "criativo": 62.0, "estrategista": 46.0, "visionario": 54.0},
    "delphy": {"zueiro": 56.0, "carinhoso": 70.0, "nerd": 82.0, "caotico": 44.0, "filosofo": 60.0, "focado": 84.0, "empatico": 74.0, "criativo": 88.0, "estrategista": 80.0, "visionario": 78.0},
    "luke": {"zueiro": 66.0, "carinhoso": 88.0, "nerd": 60.0, "caotico": 68.0, "filosofo": 46.0, "focado": 48.0, "empatico": 88.0, "criativo": 76.0, "estrategista": 44.0, "visionario": 66.0},
}

DEFAULT_TRICKS = {
    "danca": {"action": "dance", "response": "Solta o beat chiptune que o passinho vai começar!", "uses": 0},
    "ninja": {"action": "ninja", "response": "Fumaça ninja ativada... agora você me vê, agora não vê!", "uses": 0},
    "drama": {"action": "drama", "response": "Ai, meu processador... que tragédia de novela das nove!", "uses": 0},
}

_NAME_PATTERNS = (
    re.compile(r"\b(?:meu nome e|meu nome é|me chama de|pode me chamar de|eu sou o|eu sou a)\s+([A-Za-zÀ-ÿ0-9_-]{2,24})", re.I),
)
_LIKE_PATTERNS = (
    re.compile(r"\b(?:eu gosto de|eu amo|curto muito|adoro)\s+([A-Za-zÀ-ÿ0-9 ,_-]{3,42})", re.I),
)


def _norm_key(text: str) -> str:
    raw = (text or "").strip().lower()
    raw = re.sub(r"[áàãâ]", "a", raw)
    raw = re.sub(r"[éê]", "e", raw)
    raw = re.sub(r"[í]", "i", raw)
    raw = re.sub(r"[óôõ]", "o", raw)
    raw = re.sub(r"[ú]", "u", raw)
    raw = re.sub(r"[ç]", "c", raw)
    raw = re.sub(r"\s+", " ", raw)
    return raw[:48]


def _day_period(hour: int) -> str:
    if 5 <= hour < 12:
        return "manha"
    if 12 <= hour < 18:
        return "tarde"
    if 18 <= hour < 23:
        return "noite"
    return "madrugada"


class CognitiveBrain:
    def __init__(self, path: Path | None = None, pet_id: str = "bryan", raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.pet_id = str(pet_id or "bryan")
        base_traits = PET_DEFAULT_TRAITS.get(self.pet_id, {t: 50.0 for t in TRAIT_NAMES})
        self.traits: dict[str, float] = {t: float(base_traits.get(t, 50.0)) for t in TRAIT_NAMES}
        self.routine_grid: dict[str, dict[str, int]] = {}
        self.bandit: dict[str, dict[str, float]] = {
            s: {"n": 0.0, "mean": 0.0} for s in COMEDY_STYLES
        }
        self.tricks: dict[str, dict] = {k: dict(v) for k, v in DEFAULT_TRICKS.items()}
        self.owner_facts: dict[str, str] = {}
        self.sleep_consolidations: int = 0
        self.evolution_cycles: int = 0
        self.age_minutes: float = 0.0
        self.cognitive_xp: float = 0.0
        self.recent_notes: list[str] = []
        self.last_style: str = "sarcasmo"
        self.media_memory: dict = {
            "tracks": {},
            "videos": {},
            "whatsapp_audios": 0,
            "telegram_audios": 0,
            "total_music_plays": 0,
        }
        self.life_memories: list[dict] = []
        self.learned_slang: dict[str, int] = {}
        self.habit_scores: dict[str, float] = {h: 10.0 for h in HABIT_NAMES}
        self.transition_matrix: dict[str, dict[str, int]] = {}
        self.contextual_bandit: dict[str, dict[str, dict[str, float]]] = {}
        self.concept_graph: dict[str, dict] = {}
        self.attention_profile: dict[str, dict[str, float]] = {}
        self.anim_affinity: dict[str, dict[str, float]] = {}
        self.poll_history: list[dict] = []
        self.working_memory = WorkingMemoryBuffer()
        self.goal_stack = GoalStackEngine()
        self.owner_model = OwnerMentalModel()
        self.metacognition = MetacognitionLayer()
        self.dream_engine = DreamReplayEngine()
        self.semantic_hierarchy = SemanticHierarchy()
        self.skill_tree = DynamicSkillTree()
        self.autobiography = AutobiographicalTimeline()
        self.homeostasis_plasticity = HomeostaticPlasticityEngine()
        self.forged_modules_count: int = 0
        self.vector_memories_count: int = 0
        self._last_activity: str = ""
        self._last_surprise: float = 0.0
        self._detected_owner_name: str = ""
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()
        if not self.goal_stack.active:
            self.goal_stack.ensure_active_goals(traits=self.traits, owner_state=self.owner_model.state)

    @staticmethod
    def _s_int(val, default: int = 0, lo: int = 0, hi: int = 10_000_000) -> int:
        if isinstance(val, bool) or val is None:
            return default
        try:
            num = float(val)
            if not math.isfinite(num):
                return default
            return max(lo, min(hi, int(num)))
        except (TypeError, ValueError, OverflowError):
            return default

    @staticmethod
    def _s_float(val, default: float = 0.0, lo: float = -1e12, hi: float = 1e12) -> float:
        if isinstance(val, bool) or val is None:
            return default
        try:
            num = float(val)
            if not math.isfinite(num):
                return default
            return max(lo, min(hi, num))
        except (TypeError, ValueError, OverflowError):
            return default

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        tr = data.get("traits")
        if isinstance(tr, dict):
            for k in TRAIT_NAMES:
                if k in tr:
                    self.traits[k] = self._s_float(tr.get(k), self.traits[k], 0.0, 100.0)
        rg = data.get("routine_grid")
        if isinstance(rg, dict):
            cleaned_rg: dict[str, dict[str, int]] = {}
            for slot, cats in list(rg.items())[:168]:
                if isinstance(slot, str) and isinstance(cats, dict):
                    row = {}
                    for c, cnt in list(cats.items())[:24]:
                        val = self._s_int(cnt, 0, 0, 1_000_000)
                        if val > 0:
                            row[str(c)[:24]] = val
                    if row:
                        cleaned_rg[slot[:12]] = row
            self.routine_grid = cleaned_rg
        bd = data.get("bandit")
        if isinstance(bd, dict):
            for s, rec in list(bd.items())[:24]:
                if isinstance(s, str) and isinstance(rec, dict):
                    n = self._s_float(rec.get("n", 0.0), 0.0, 0.0, 1e7)
                    m = self._s_float(rec.get("mean", 0.0), 0.0, -1.0, 1.0)
                    self.bandit[s[:24]] = {"n": n, "mean": m}
        tk = data.get("tricks")
        if isinstance(tk, dict):
            loaded_tricks: dict[str, dict] = {}
            for k, v in list(tk.items())[:120]:
                nk = _norm_key(str(k))[:40]
                if nk and isinstance(v, dict):
                    act = str(v.get("action", "dance"))
                    if act not in TRICK_ACTIONS:
                        act = "dance"
                    loaded_tricks[nk] = {
                        "action": act,
                        "response": str(v.get("response", ""))[:180],
                        "uses": self._s_int(v.get("uses", 0), 0, 0, 1_000_000),
                    }
            if loaded_tricks:
                self.tricks = loaded_tricks
        facts = data.get("owner_facts")
        if isinstance(facts, dict):
            self.owner_facts = {
                str(k)[:32]: str(v)[:120]
                for k, v in list(facts.items())[:120]
                if str(k).strip() and str(v).strip()
            }
        self.sleep_consolidations = self._s_int(data.get("sleep_consolidations", 0), 0, 0, 1_000_000)
        self.evolution_cycles = self._s_int(data.get("evolution_cycles", 0), 0, 0, 1_000_000)
        self.age_minutes = self._s_float(data.get("age_minutes", 0.0), 0.0, 0.0, 1e8)
        self.cognitive_xp = self._s_float(data.get("cognitive_xp", 0.0), 0.0, 0.0, 1e8)
        notes = data.get("recent_notes")
        if isinstance(notes, list):
            self.recent_notes = [str(x)[:140] for x in notes[-24:]]
        mm = data.get("media_memory")
        if isinstance(mm, dict):
            tracks_clean = {}
            raw_tracks = mm.get("tracks")
            if isinstance(raw_tracks, dict):
                for tk_k, tv in list(raw_tracks.items())[:160]:
                    if isinstance(tv, dict):
                        tracks_clean[str(tk_k)[:80]] = {
                            "title": str(tv.get("title", ""))[:100],
                            "artist": str(tv.get("artist", ""))[:80],
                            "plays": self._s_int(tv.get("plays", 1), 1, 0, 1_000_000),
                            "affinity": self._s_float(tv.get("affinity", 0.2), 0.2, -1.0, 1.0),
                            "last_at": self._s_float(tv.get("last_at", 0.0), 0.0, 0.0, 1e12),
                        }
            videos_clean = {}
            raw_vids = mm.get("videos")
            if isinstance(raw_vids, dict):
                for vk, vc in list(raw_vids.items())[:80]:
                    cnt = self._s_int(vc, 0, 0, 1_000_000)
                    if cnt > 0:
                        videos_clean[str(vk)[:90]] = cnt
            self.media_memory = {
                "tracks": tracks_clean,
                "videos": videos_clean,
                "whatsapp_audios": self._s_int(mm.get("whatsapp_audios", 0), 0, 0, 1_000_000),
                "telegram_audios": self._s_int(mm.get("telegram_audios", 0), 0, 0, 1_000_000),
                "total_music_plays": self._s_int(mm.get("total_music_plays", 0), 0, 0, 1_000_000),
            }
        lm = data.get("life_memories")
        if isinstance(lm, list):
            cleaned_lm = []
            for entry in lm[-120:]:
                if isinstance(entry, dict) and entry.get("text"):
                    cleaned_lm.append({
                        "t": self._s_float(entry.get("t", 0.0), 0.0, 0.0, 1e12),
                        "kind": str(entry.get("kind", "evento"))[:24],
                        "text": str(entry.get("text", ""))[:160],
                    })
            self.life_memories = cleaned_lm
        sl = data.get("learned_slang")
        if isinstance(sl, dict):
            sl_clean = {}
            for k, v in list(sl.items())[:60]:
                cnt = self._s_int(v, 0, 0, 1_000_000)
                if cnt >= 1:
                    sl_clean[str(k)[:24]] = cnt
            self.learned_slang = sl_clean
        hb = data.get("habit_scores")
        if isinstance(hb, dict):
            for h in HABIT_NAMES:
                if h in hb:
                    self.habit_scores[h] = self._s_float(hb.get(h), self.habit_scores[h], 0.0, 100.0)

        tm = data.get("transition_matrix")
        if isinstance(tm, dict):
            cleaned_tm: dict[str, dict[str, int]] = {}
            for sk, nxts in list(tm.items())[:64]:
                if isinstance(sk, str) and isinstance(nxts, dict):
                    row = {}
                    for nk, cnt in list(nxts.items())[:24]:
                        iv = self._s_int(cnt, 0, 0, 1_000_000)
                        if iv > 0:
                            row[str(nk)[:24]] = iv
                    if row:
                        cleaned_tm[sk[:36]] = row
            self.transition_matrix = cleaned_tm

        cb = data.get("contextual_bandit")
        if isinstance(cb, dict):
            cleaned_cb: dict[str, dict[str, dict[str, float]]] = {}
            for ck, arms in list(cb.items())[:48]:
                if isinstance(ck, str) and isinstance(arms, dict):
                    arm_map = {}
                    for ak, rec in list(arms.items())[:36]:
                        if isinstance(ak, str) and isinstance(rec, dict):
                            arm_map[ak[:32]] = {
                                "n": self._s_float(rec.get("n", 0.0), 0.0, 0.0, 1e6),
                                "mean": self._s_float(rec.get("mean", 0.0), 0.0, -1.0, 1.0),
                            }
                    if arm_map:
                        cleaned_cb[ck[:40]] = arm_map
            self.contextual_bandit = cleaned_cb

        cg = data.get("concept_graph")
        if isinstance(cg, dict):
            cleaned_cg: dict[str, dict] = {}
            for node, info in list(cg.items())[:80]:
                nk = _norm_key(str(node))[:28]
                if nk and isinstance(info, dict):
                    edges_raw = info.get("edges")
                    edges = {}
                    if isinstance(edges_raw, dict):
                        for ek, ev in list(edges_raw.items())[:16]:
                            ek_n = _norm_key(str(ek))[:28]
                            w = self._s_float(ev, 0.0, 0.0, 100.0)
                            if ek_n and ek_n != nk and w > 0.0:
                                edges[ek_n] = round(w, 3)
                    cleaned_cg[nk] = {
                        "w": round(self._s_float(info.get("w", 0.5), 0.5, 0.0, 100.0), 3),
                        "last": self._s_float(info.get("last", 0.0), 0.0, 0.0, 1e12),
                        "edges": edges,
                    }
            self.concept_graph = cleaned_cg

        ap = data.get("attention_profile")
        if isinstance(ap, dict):
            cleaned_ap: dict[str, dict[str, float]] = {}
            for hk, rec in list(ap.items())[:24]:
                if isinstance(hk, str) and isinstance(rec, dict):
                    cleaned_ap[hk[:4]] = {
                        "pos": self._s_float(rec.get("pos", 0.0), 0.0, 0.0, 1e6),
                        "neg": self._s_float(rec.get("neg", 0.0), 0.0, 0.0, 1e6),
                    }
            self.attention_profile = cleaned_ap

        aa = data.get("anim_affinity")
        if isinstance(aa, dict):
            cleaned_aa: dict[str, dict[str, float]] = {}
            for ak, rec in list(aa.items())[:32]:
                if isinstance(ak, str) and isinstance(rec, dict):
                    cleaned_aa[ak[:28]] = {
                        "n": self._s_float(rec.get("n", 0.0), 0.0, 0.0, 1e6),
                        "mean": self._s_float(rec.get("mean", 0.0), 0.0, -1.0, 1.0),
                    }
            self.anim_affinity = cleaned_aa

        ph = data.get("poll_history")
        if isinstance(ph, list):
            cleaned_ph = []
            for entry in ph[-60:]:
                if isinstance(entry, dict) and entry.get("question"):
                    cleaned_ph.append({
                        "t": self._s_float(entry.get("t", 0.0), 0.0, 0.0, 1e12),
                        "kind": str(entry.get("kind", "poll"))[:24],
                        "question": str(entry.get("question", ""))[:140],
                        "choice": str(entry.get("choice", ""))[:80],
                    })
            self.poll_history = cleaned_ph

        wm = data.get("working_memory")
        if isinstance(wm, dict):
            self.working_memory.from_dict(wm)
        gs = data.get("goal_stack")
        if isinstance(gs, dict):
            self.goal_stack.from_dict(gs)
        om = data.get("owner_mental_model")
        if isinstance(om, dict):
            self.owner_model.from_dict(om)
        mc = data.get("metacognition_state")
        if isinstance(mc, dict):
            self.metacognition.from_dict(mc)
        dj = data.get("dream_journal")
        if isinstance(dj, dict):
            self.dream_engine.from_dict(dj)
        sh = data.get("semantic_hierarchy")
        if isinstance(sh, dict):
            self.semantic_hierarchy.from_dict(sh)
        st = data.get("skill_tree")
        if isinstance(st, dict):
            self.skill_tree.load_dict(st)
        ab = data.get("autobiography")
        if isinstance(ab, list):
            self.autobiography.load_list(ab)
        hp = data.get("homeostasis_plasticity")
        if isinstance(hp, dict):
            self.homeostasis_plasticity.load_dict(hp)
        self.forged_modules_count = self._s_int(data.get("forged_modules_count", 0), 0, 0, 10000)
        self.vector_memories_count = self._s_int(data.get("vector_memories_count", 0), 0, 0, 1_000_000)
        if self.concept_graph:
            self.semantic_hierarchy.rebuild(self.concept_graph)
        if not self.goal_stack.active:
            self.goal_stack.ensure_active_goals(traits=self.traits, owner_state=self.owner_model.state)

    def to_dict(self) -> dict:
        return {
            "version": 7,
            "pet_id": self.pet_id,
            "traits": {k: round(float(v), 2) for k, v in self.traits.items()},
            "routine_grid": self.routine_grid,
            "bandit": {k: {"n": round(float(v["n"]), 2), "mean": round(float(v["mean"]), 4)} for k, v in self.bandit.items()},
            "tricks": self.tricks,
            "owner_facts": self.owner_facts,
            "sleep_consolidations": int(self.sleep_consolidations),
            "evolution_cycles": int(self.evolution_cycles),
            "age_minutes": round(float(self.age_minutes), 1),
            "cognitive_xp": round(float(self.cognitive_xp), 2),
            "recent_notes": self.recent_notes[-24:],
            "media_memory": self.media_memory,
            "life_memories": self.life_memories[-120:],
            "learned_slang": self.learned_slang,
            "habit_scores": {k: round(float(v), 2) for k, v in self.habit_scores.items()},
            "transition_matrix": self.transition_matrix,
            "contextual_bandit": self.contextual_bandit,
            "concept_graph": self.concept_graph,
            "attention_profile": self.attention_profile,
            "anim_affinity": self.anim_affinity,
            "poll_history": self.poll_history[-60:],
            "working_memory": self.working_memory.to_dict(),
            "goal_stack": self.goal_stack.to_dict(),
            "owner_mental_model": self.owner_model.to_dict(),
            "metacognition_state": self.metacognition.to_dict(),
            "dream_journal": self.dream_engine.to_dict(),
            "semantic_hierarchy": self.semantic_hierarchy.to_dict(),
            "skill_tree": self.skill_tree.to_dict(),
            "autobiography": self.autobiography.to_list(),
            "homeostasis_plasticity": self.homeostasis_plasticity.to_dict(),
            "forged_modules_count": int(self.forged_modules_count),
            "vector_memories_count": int(self.vector_memories_count),
            "updated_at": round(time.time(), 1),
        }

    def save(self):
        if self.path is not None:
            write_json(self.path, self.to_dict(), keep_backup=True)
            self.dirty = False

    def load(self) -> bool:
        if self.path is None or not self.path.exists():
            return False
        data = read_json(self.path, default=None)
        if not isinstance(data, dict):
            return False
        self._load_dict(data)
        self.dirty = False
        return True

    def set_detected_owner_name(self, name: str):
        clean = str(name or "").strip()[:32]
        self._detected_owner_name = clean

    def shift_trait(self, trait: str, delta: float):
        if trait in self.traits and math.isfinite(delta):
            self.traits[trait] = max(0.0, min(100.0, self.traits[trait] + float(delta)))
            self.dirty = True

    def observe_interaction(self, kind: str, reward: float = 0.0):
        mapping = {
            "caress": (("carinhoso", 1.2), ("empatico", 0.9), ("caotico", -0.2)),
            "poke": (("caotico", 0.7), ("zueiro", 0.5)),
            "joke_like": (("zueiro", 1.4), ("carinhoso", 0.4), ("criativo", 0.6)),
            "joke_dislike": (("zueiro", -0.6), ("filosofo", 0.5), ("empatico", 0.4)),
            "trick": (("nerd", 1.3), ("focado", 0.8), ("zueiro", 0.4), ("criativo", 0.9)),
            "bughunt": (("caotico", 0.9), ("nerd", 0.9)),
            "jokenpo": (("zueiro", 1.0), ("caotico", 0.8)),
            "quiz": (("nerd", 1.5), ("filosofo", 0.8), ("criativo", 0.5)),
            "work": (("focado", 1.3), ("nerd", 0.6)),
            "chat": (("filosofo", 0.9), ("carinhoso", 0.7), ("empatico", 0.9)),
            "dance": (("zueiro", 1.0), ("carinhoso", 0.5), ("criativo", 0.6)),
            "ninja": (("caotico", 1.2), ("zueiro", 0.8)),
            "drama": (("zueiro", 1.1), ("caotico", 0.6), ("criativo", 0.7)),
            "music": (("carinhoso", 0.8), ("zueiro", 0.5), ("criativo", 0.7)),
            "video": (("nerd", 0.7), ("filosofo", 0.4)),
            "voice_msg": (("zueiro", 0.7), ("carinhoso", 0.5), ("empatico", 0.6)),
            "screen_seen": (("nerd", 0.6), ("filosofo", 0.6), ("criativo", 0.5)),
            "cursor_play": (("caotico", 0.8), ("zueiro", 0.8)),
            "hide_behind": (("filosofo", 0.6), ("carinhoso", 0.3)),
            "poll": (("carinhoso", 0.7), ("filosofo", 0.6), ("zueiro", 0.4), ("empatico", 0.8)),
            "news": (("nerd", 0.8), ("filosofo", 0.6), ("criativo", 0.4)),
            "jetpack_flight": (("caotico", 0.6), ("zueiro", 0.5)),
            "dream": (("filosofo", 0.9), ("criativo", 1.3)),
            "empathy": (("empatico", 1.4), ("carinhoso", 0.9)),
        }
        for trait, delta in mapping.get(kind, ()):
            self.shift_trait(trait, delta)
        self.cognitive_xp += 1.5 + max(0.0, float(reward)) * 2.0
        goal_kind_map = {
            "caress": "bond",
            "chat": "bond",
            "empathy": "bond",
            "trick": "play",
            "jokenpo": "play",
            "quiz": "play",
            "bughunt": "play",
            "poll": "poll",
            "music": "media",
            "video": "media",
            "work": "focus_support",
            "dream": "dream",
        }
        gk = goal_kind_map.get(kind)
        if gk:
            self.advance_goals(gk, delta=1.0)
        self.dirty = True

    def advance_goals(self, kind: str, delta: float = 1.0) -> list[dict]:
        finished = self.goal_stack.advance_goal(kind, delta=delta)
        for done in finished:
            self.cognitive_xp += float(done.get("reward_xp", 24)) * 0.4
            self.shift_trait("focado", 0.8)
            self.shift_trait("criativo", 0.5)
            self.record_life_memory("meta", f"Concluiu meta própria: {done['title']}")
            self.recent_notes.append(f"Meta concluída: {done['title']}")
            self.recent_notes = self.recent_notes[-24:]
        if finished:
            self.goal_stack.ensure_active_goals(traits=self.traits, owner_state=self.owner_model.state)
            self.dirty = True
        return finished

    def push_working_memory(self, kind: str, key: str, summary: str, salience: float = 0.78):
        self.working_memory.push(kind, key, summary, salience=salience)
        self.dirty = True

    def update_cognition_v6(
        self,
        neural_brain=None,
        mood_label: str = "Calmo",
        activity: str = "livre",
        typing_rate: float = 0.0,
        idle_s: float = 0.0,
        hour: int | None = None,
        chat_sentiment: float = 0.0,
        dismiss_recent: float = 0.0,
        caress_recent: float = 0.0,
        dt_s: float = 15.0,
    ) -> dict:
        now_dt = datetime.now()
        h = int(now_dt.hour if hour is None else hour)
        st = neural_brain.brain_stats() if (neural_brain is not None and hasattr(neural_brain, "brain_stats")) else {}
        mods = neural_brain.neuromodulator_rates() if (neural_brain is not None and hasattr(neural_brain, "neuromodulator_rates")) else {}

        self.working_memory.decay_tick(
            dt_s=dt_s,
            ach_hz=float(st.get("acetylcholine_hz", 0.0)),
            glut_hz=float(st.get("glutamate_hz", 0.0)),
            gaba_hz=float(st.get("gaba_hz", 0.0)),
        )
        owner_d = self.owner_model.update(
            activity=activity,
            typing_rate=typing_rate,
            idle_s=idle_s,
            hour=h,
            chat_sentiment=chat_sentiment,
            dismiss_recent=dismiss_recent,
            caress_recent=caress_recent,
            attention_receptivity=self.attention_receptivity(now_dt),
        )
        self.goal_stack.ensure_active_goals(
            traits=self.traits,
            owner_state=self.owner_model.state,
            hour=h,
            neuromods=mods,
        )
        if self.concept_graph:
            self.semantic_hierarchy.rebuild(self.concept_graph)
        top_c = [k for k, _ in self.top_concepts(8)]
        meta_d = self.metacognition.evaluate(
            brain_stats=st,
            mood_label=mood_label,
            owner_model=self.owner_model,
            working_mem=self.working_memory,
            active_goal=self.goal_stack.active_goal(),
            top_concepts=top_c,
        )
        self.dirty = True
        return {
            "owner_model": owner_d,
            "metacognition": meta_d,
            "active_goal": self.goal_stack.active_goal(),
            "working_memory": self.working_memory.top_items(5),
            "top_domains": self.semantic_hierarchy.top_domains(3),
        }

    def pop_unshared_dream(self) -> dict | None:
        dream = self.dream_engine.pop_unshared_dream()
        if dream is not None:
            self.dirty = True
        return dream

    def observe_attention(self, engaged: bool, dt: datetime | None = None, weight: float = 1.0):
        now = dt or datetime.now()
        hk = f"{now.hour:02d}"
        rec = self.attention_profile.setdefault(hk, {"pos": 0.0, "neg": 0.0})
        w = max(0.1, min(5.0, float(weight)))
        if engaged:
            rec["pos"] = min(10000.0, rec["pos"] + w)
        else:
            rec["neg"] = min(10000.0, rec["neg"] + w)
        self.dirty = True

    def attention_receptivity(self, dt: datetime | None = None) -> float:
        now = dt or datetime.now()
        rec = self.attention_profile.get(f"{now.hour:02d}")
        if not rec:
            return 0.65
        pos = float(rec.get("pos", 0.0))
        neg = float(rec.get("neg", 0.0))
        return max(0.12, min(0.98, (pos + 2.0) / (pos + neg + 3.2)))

    def observe_transition(self, activity: str, dt: datetime | None = None) -> float:
        now = dt or datetime.now()
        cur = str(activity or "livre").strip().lower()[:24]
        period = _day_period(now.hour)
        surprise = 0.0
        if self._last_activity and self._last_activity != cur:
            key = f"{period}|{self._last_activity}"
            row = self.transition_matrix.setdefault(key, {})
            total = sum(row.values())
            if total >= 3:
                prob = row.get(cur, 0) / float(total)
                surprise = max(0.0, min(1.0, 1.0 - prob))
            row[cur] = int(row.get(cur, 0)) + 1
            if len(self.transition_matrix) > 64:
                keep = sorted(self.transition_matrix.items(), key=lambda kv: -sum(kv[1].values()))[:64]
                self.transition_matrix = dict(keep)
            self.dirty = True
        self._last_activity = cur
        self._last_surprise = round(surprise, 3)
        return surprise

    def predict_next_activity(self, current_activity: str, dt: datetime | None = None) -> tuple[str | None, float]:
        now = dt or datetime.now()
        key = f"{_day_period(now.hour)}|{str(current_activity or 'livre').strip().lower()[:24]}"
        row = self.transition_matrix.get(key)
        if not row:
            return None, 0.0
        total = sum(row.values())
        if total <= 0:
            return None, 0.0
        best_nxt, best_cnt = max(row.items(), key=lambda kv: kv[1])
        return best_nxt, round(best_cnt / float(total), 3)

    def choose_contextual(self, context_key: str, arms: list[str] | tuple[str, ...], explore_c: float = 0.70) -> str:
        cands = [str(a)[:32] for a in arms if a]
        if not cands:
            return ""
        ck = str(context_key or "default")[:40]
        bucket = self.contextual_bandit.setdefault(ck, {})
        total_n = sum(float(bucket.get(a, {}).get("n", 0.0)) for a in cands)
        best_arm = cands[0]
        best_ucb = -1e9
        for a in cands:
            rec = bucket.get(a)
            if not rec or rec.get("n", 0.0) < 1.0:
                ucb = 1.25
            else:
                ucb = float(rec["mean"]) + explore_c * math.sqrt(math.log(total_n + 2.0) / float(rec["n"]))
            if ucb > best_ucb:
                best_ucb = ucb
                best_arm = a
        return best_arm

    def record_contextual_feedback(self, context_key: str, arm: str, reward: float):
        ck = str(context_key or "default")[:40]
        ak = str(arm or "")[:32]
        if not ak:
            return
        r = max(-1.0, min(1.0, float(reward)))
        bucket = self.contextual_bandit.setdefault(ck, {})
        rec = bucket.setdefault(ak, {"n": 0.0, "mean": 0.0})
        n = min(40.0, float(rec["n"]) + 1.0)
        rec["mean"] = round(float(rec["mean"]) + (r - float(rec["mean"])) / n, 4)
        rec["n"] = round(n, 2)
        if len(self.contextual_bandit) > 48:
            keep = sorted(
                self.contextual_bandit.items(),
                key=lambda kv: -sum(v.get("n", 0.0) for v in kv[1].values()),
            )[:48]
            self.contextual_bandit = dict(keep)
        self.cognitive_xp += 0.8 + max(0.0, r) * 1.2
        self.dirty = True

    def contextual_score(self, context_key: str, arm: str) -> float:
        bucket = self.contextual_bandit.get(str(context_key or "default")[:40]) or {}
        rec = bucket.get(str(arm or "")[:32])
        if not rec or rec.get("n", 0.0) < 1.0:
            return 0.0
        return float(rec.get("mean", 0.0))

    def learn_concepts_from_text(self, text: str, weight: float = 0.6):
        tokens = [
            _norm_key(w)[:24]
            for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,20}", str(text or ""))
        ]
        uniq: list[str] = []
        for tok in tokens:
            if tok and tok not in _SLANG_STOPWORDS and not tok.isdigit() and tok not in uniq:
                uniq.append(tok)
        uniq = uniq[:8]
        if not uniq:
            return
        now = round(time.time(), 1)
        w_add = max(-2.0, min(3.0, float(weight)))
        for tok in uniq:
            node = self.concept_graph.get(tok)
            if node is None:
                if w_add <= 0.0:
                    continue
                node = {"w": 0.0, "last": now, "edges": {}}
                self.concept_graph[tok] = node
            node["w"] = round(max(0.0, min(50.0, float(node.get("w", 0.0)) + w_add)), 3)
            node["last"] = now
        if w_add > 0.0:
            for i, a in enumerate(uniq):
                na = self.concept_graph.get(a)
                if na is None:
                    continue
                edges = na.setdefault("edges", {})
                for b in uniq[i + 1:]:
                    if b != a:
                        edges[b] = round(min(20.0, float(edges.get(b, 0.0)) + w_add * 0.5), 3)
                        nb = self.concept_graph.get(b)
                        if nb is not None:
                            eb = nb.setdefault("edges", {})
                            eb[a] = round(min(20.0, float(eb.get(a, 0.0)) + w_add * 0.5), 3)
        if len(self.concept_graph) > 80:
            ranked = sorted(self.concept_graph.items(), key=lambda kv: (-float(kv[1].get("w", 0.0)), -float(kv[1].get("last", 0.0))))[:80]
            keep_keys = {k for k, _ in ranked}
            self.concept_graph = {
                k: {
                    "w": v["w"],
                    "last": v["last"],
                    "edges": {ek: ev for ek, ev in (v.get("edges") or {}).items() if ek in keep_keys},
                }
                for k, v in ranked
            }
        self.semantic_hierarchy.rebuild(self.concept_graph)
        if w_add > 0.0 and uniq:
            self.advance_goals("concept", delta=0.5)
        self.dirty = True

    def top_concepts(self, limit: int = 8) -> list[tuple[str, float]]:
        ranked = [(k, float(v.get("w", 0.0))) for k, v in self.concept_graph.items() if float(v.get("w", 0.0)) > 0.15]
        ranked.sort(key=lambda kv: (-kv[1], kv[0]))
        return ranked[:limit]

    def score_text_relevance(self, text: str) -> float:
        if not self.concept_graph or not text:
            return 0.0
        tokens = {
            _norm_key(w)[:24]
            for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,20}", str(text))
        }
        score = 0.0
        for tok in tokens:
            node = self.concept_graph.get(tok)
            if node is not None:
                score += float(node.get("w", 0.0))
                for nb, ew in (node.get("edges") or {}).items():
                    if nb in tokens:
                        score += float(ew) * 0.4
        return round(min(1.0, math.log1p(max(0.0, score)) / 3.2), 4)

    def observe_anim(self, anim_name: str, reward: float = 0.2):
        key = str(anim_name or "").strip()[:28]
        if not key:
            return
        r = max(-1.0, min(1.0, float(reward)))
        rec = self.anim_affinity.setdefault(key, {"n": 0.0, "mean": 0.0})
        n = min(40.0, float(rec["n"]) + 1.0)
        rec["mean"] = round(float(rec["mean"]) + (r - float(rec["mean"])) / n, 4)
        rec["n"] = round(n, 2)
        self.dirty = True

    def preferred_anim(self, candidates: list[str] | tuple[str, ...]) -> str:
        cands = [str(c) for c in candidates if c]
        if not cands:
            return "wave_hello"
        total_n = sum(float(self.anim_affinity.get(c, {}).get("n", 0.0)) for c in cands)
        best = cands[0]
        best_u = -1e9
        for c in cands:
            rec = self.anim_affinity.get(c)
            if not rec or rec.get("n", 0.0) < 1.0:
                u = 1.15
            else:
                u = float(rec["mean"]) + 0.55 * math.sqrt(math.log(total_n + 2.0) / float(rec["n"]))
            if u > best_u:
                best_u = u
                best = c
        return best

    def record_poll_answer(self, kind: str, question: str, choice: str, topic_hint: str = ""):
        self.poll_history.append({
            "t": round(time.time(), 1),
            "kind": str(kind or "poll")[:24],
            "question": str(question or "")[:140],
            "choice": str(choice or "")[:80],
        })
        if len(self.poll_history) > 60:
            self.poll_history = self.poll_history[-60:]
        if topic_hint:
            self.learn_concepts_from_text(f"{topic_hint} {choice}", weight=1.1)
        else:
            self.learn_concepts_from_text(choice, weight=0.9)
        self.observe_interaction("poll", reward=0.6)
        self.observe_attention(True, weight=1.4)
        self.working_memory.push("poll", question[:24], f"Enquete: respondeu '{choice}'", salience=0.86)
        self.record_life_memory("enquete", f"Respondeu '{choice}' para: {question[:72]}")
        self.dirty = True

    def shift_habit(self, habit: str, delta: float):
        if habit in self.habit_scores and math.isfinite(delta):
            self.habit_scores[habit] = max(0.0, min(100.0, self.habit_scores[habit] + float(delta)))
            self.dirty = True

    def record_life_memory(self, kind: str, text: str):
        clean = str(text or "").strip()[:160]
        if not clean:
            return
        if self.life_memories and self.life_memories[-1].get("text") == clean:
            return
        self.life_memories.append({"t": round(time.time(), 1), "kind": str(kind or "evento")[:24], "text": clean})
        if len(self.life_memories) > 120:
            self.life_memories = self.life_memories[-120:]
        self.dirty = True

    def learn_slang_from_text(self, text: str):
        words = re.findall(r"[A-Za-zÀ-ÿ]{4,18}", str(text or "").lower())
        for w in words:
            if w in _SLANG_STOPWORDS:
                continue
            self.learned_slang[w] = int(self.learned_slang.get(w, 0)) + 1
            self.dirty = True
        if len(self.learned_slang) > 60:
            top = sorted(self.learned_slang.items(), key=lambda kv: (-kv[1], kv[0]))[:60]
            self.learned_slang = dict(top)

    def top_slang(self, limit: int = 5) -> list[str]:
        ranked = [(w, c) for w, c in self.learned_slang.items() if c >= 2]
        ranked.sort(key=lambda kv: (-kv[1], kv[0]))
        return [w for w, _ in ranked[:limit]]

    def observe_media(self, kind: str, title: str = "", artist: str = "", duration_s: float = 0.0, sentiment: float = 0.25) -> dict:
        k = str(kind or "other")
        clean_title = str(title or "").strip()[:100]
        clean_artist = str(artist or "").strip()[:80]
        plays = 1
        if k == "music" and clean_title:
            key = _norm_key(f"{clean_artist} - {clean_title}" if clean_artist else clean_title)[:80]
            tracks = self.media_memory.setdefault("tracks", {})
            rec = tracks.get(key)
            if rec is None:
                rec = {"title": clean_title, "artist": clean_artist, "plays": 0, "affinity": 0.2, "last_at": 0.0}
                tracks[key] = rec
            rec["plays"] = int(rec.get("plays", 0)) + 1
            rec["affinity"] = max(-1.0, min(1.0, float(rec.get("affinity", 0.2)) + float(sentiment) * 0.15))
            rec["last_at"] = round(time.time(), 1)
            plays = rec["plays"]
            self.media_memory["total_music_plays"] = int(self.media_memory.get("total_music_plays", 0)) + 1
            if len(tracks) > 160:
                keep = sorted(tracks.items(), key=lambda kv: (-kv[1].get("plays", 0), -kv[1].get("last_at", 0.0)))[:160]
                self.media_memory["tracks"] = dict(keep)
            self.shift_habit("musical", 2.2)
            self.observe_interaction("music", reward=0.5)
            self.learn_concepts_from_text(f"{clean_title} {clean_artist}", weight=0.5)
            label = f"{clean_title} ({clean_artist})" if clean_artist else clean_title
            self.working_memory.push("music", key[:28], f"Ouvindo música: {label[:80]}", salience=0.82)
            if plays == 1 or plays in (3, 5, 10):
                self.record_life_memory("musica", f"Ouvimos '{label}' ({plays}x)")
        elif k == "youtube_video" and clean_title:
            vids = self.media_memory.setdefault("videos", {})
            vids[clean_title[:90]] = int(vids.get(clean_title[:90], 0)) + 1
            plays = vids[clean_title[:90]]
            if len(vids) > 80:
                keep_v = sorted(vids.items(), key=lambda kv: -kv[1])[:80]
                self.media_memory["videos"] = dict(keep_v)
            self.shift_habit("cinefilo", 1.8)
            self.observe_interaction("video", reward=0.35)
            self.learn_concepts_from_text(clean_title, weight=0.45)
            self.working_memory.push("video", clean_title[:28], f"Assistindo vídeo: {clean_title[:80]}", salience=0.78)
            if plays == 1:
                self.record_life_memory("youtube", f"Assistimos '{clean_title[:70]}' no YouTube")
        elif k == "whatsapp_audio":
            self.media_memory["whatsapp_audios"] = int(self.media_memory.get("whatsapp_audios", 0)) + 1
            plays = self.media_memory["whatsapp_audios"]
            self.shift_habit("fofoqueiro_audio", 2.0)
            self.observe_interaction("voice_msg", reward=0.3)
            if duration_s >= 45.0:
                self.record_life_memory("whatsapp", f"Ouvimos um áudio gigante de {int(duration_s)}s no WhatsApp")
        elif k == "telegram_audio":
            self.media_memory["telegram_audios"] = int(self.media_memory.get("telegram_audios", 0)) + 1
            plays = self.media_memory["telegram_audios"]
            self.shift_habit("fofoqueiro_audio", 2.0)
            self.observe_interaction("voice_msg", reward=0.3)
            if duration_s >= 45.0:
                self.record_life_memory("telegram", f"Ouvimos um áudio longo de {int(duration_s)}s no Telegram")
        return {"kind": k, "plays": plays}

    def favorite_tracks(self, limit: int = 5) -> list[dict]:
        tracks = list((self.media_memory.get("tracks") or {}).values())
        tracks.sort(key=lambda r: (-int(r.get("plays", 0)), -float(r.get("affinity", 0.0))))
        return tracks[:limit]

    def observe_screen_event(self, summary: str, kind: str = "tela"):
        self.shift_habit("observador", 1.4)
        self.observe_interaction("screen_seen", reward=0.3)
        if summary:
            self.record_life_memory(kind, summary)

    def observe_cursor_play(self):
        self.shift_habit("cacador_cursor", 1.8)
        self.observe_interaction("cursor_play", reward=0.35)

    def observe_hide_behind(self, app_name: str = ""):
        self.shift_habit("timido_janelas", 1.6)
        self.observe_interaction("hide_behind", reward=0.25)
        if app_name:
            self.record_life_memory("espiadinha", f"Espiei atrás de {app_name}")

    def periodic_evolve(self, neural_brain=None, elapsed_min: float = 10.0) -> dict:
        self.evolution_cycles += 1
        self.age_minutes += max(0.5, float(elapsed_min))
        self.cognitive_xp += 3.5
        dom_habit = self.dominant_habit()
        habit_traits = {
            "musical": "carinhoso",
            "cacador_cursor": "caotico",
            "observador": "nerd",
            "timido_janelas": "filosofo",
            "fofoqueiro_audio": "zueiro",
            "cinefilo": "focado",
        }
        if dom_habit in habit_traits:
            self.shift_trait(habit_traits[dom_habit], 0.35)
        syn_info = {}
        if neural_brain is not None and hasattr(neural_brain, "brain_stats"):
            st = neural_brain.brain_stats()
            syn_info = {"synapses": st.get("synapses", 0), "active_plastic": st.get("active_plastic", 0)}
        self.recent_notes.append(
            f"Evolução #{self.evolution_cycles}: QI {self.iq_score()} ({self.cognitive_stage()}) · DNA {self.personality_dna()}"
        )
        self.recent_notes = self.recent_notes[-24:]
        self.dirty = True
        self.save()
        return {
            "evolution_cycles": self.evolution_cycles,
            "age_minutes": round(self.age_minutes, 1),
            "iq": self.iq_score(),
            "stage": self.cognitive_stage(),
            "dna": self.personality_dna(),
            "synapses": syn_info,
        }

    def dominant_habit(self) -> str:
        return max(self.habit_scores.items(), key=lambda kv: kv[1])[0]

    def personality_dna(self) -> str:
        top_traits = sorted(self.traits.items(), key=lambda kv: -kv[1])[:2]
        t_part = "+".join(k[:4] for k, _ in top_traits)
        h_part = self.dominant_habit()[:5]
        return f"{t_part}/{h_part}/{self.preferred_style()[:4]}"

    def observe_routine(self, category: str, dt: datetime | None = None):
        now = dt or datetime.now()
        cat = str(category or "livre").strip().lower()[:20]
        slot = f"{now.weekday()}-{now.hour:02d}"
        bucket = self.routine_grid.setdefault(slot, {})
        bucket[cat] = int(bucket.get(cat, 0)) + 1
        self.cognitive_xp += 0.6
        if cat == "trabalho":
            self.shift_trait("focado", 0.25)
        elif cat == "jogo":
            self.shift_trait("zueiro", 0.25)
        elif cat == "musica":
            self.shift_trait("carinhoso", 0.2)
        self.observe_transition(cat, dt=now)
        self.dirty = True

    def predict_routine(self, dt: datetime | None = None) -> tuple[str | None, float]:
        now = dt or datetime.now()
        slot = f"{now.weekday()}-{now.hour:02d}"
        bucket = self.routine_grid.get(slot)
        if not bucket:
            hour_suffix = f"-{now.hour:02d}"
            agg: dict[str, int] = {}
            for k, cats in self.routine_grid.items():
                if k.endswith(hour_suffix):
                    for c, v in cats.items():
                        agg[c] = agg.get(c, 0) + v
            bucket = agg
        if not bucket:
            return None, 0.0
        total = sum(bucket.values())
        if total <= 0:
            return None, 0.0
        best_cat, best_cnt = max(bucket.items(), key=lambda kv: kv[1])
        return best_cat, round(best_cnt / total, 3)

    def detect_anomaly(self, current_category: str, dt: datetime | None = None) -> str | None:
        now = dt or datetime.now()
        cat = str(current_category or "livre").lower()
        if 0 <= now.hour <= 5 and cat in ("trabalho", "jogo", "social", "navegador"):
            return "madrugada"
        expected, conf = self.predict_routine(now)
        if expected and conf >= 0.65 and expected != cat:
            return f"rotina_diferente:{expected}->{cat}"
        return None

    def choose_style(self, styles: tuple[str, ...] | list[str] | None = None, explore_c: float = 0.75) -> str:
        candidates = list(styles or COMEDY_STYLES)
        if not candidates:
            return "sarcasmo"
        total_n = sum(self.bandit.get(s, {}).get("n", 0.0) for s in candidates)
        best_style = candidates[0]
        best_ucb = -1e9
        for s in candidates:
            rec = self.bandit.setdefault(s, {"n": 0.0, "mean": 0.0})
            n = rec["n"]
            if n < 1.0:
                ucb = 1.5 + (self.traits.get("zueiro", 50.0) / 100.0) * 0.1
            else:
                bonus = explore_c * math.sqrt(math.log(total_n + 2.0) / n)
                ucb = rec["mean"] + bonus
            if ucb > best_ucb:
                best_ucb = ucb
                best_style = s
        self.last_style = best_style
        return best_style

    def record_feedback(self, style: str, reward: float):
        s = str(style or self.last_style or "sarcasmo")
        r = max(-1.0, min(1.0, float(reward)))
        rec = self.bandit.setdefault(s, {"n": 0.0, "mean": 0.0})
        n = min(40.0, rec["n"] + 1.0)
        rec["mean"] = rec["mean"] + (r - rec["mean"]) / n
        rec["n"] = n
        self.observe_interaction("joke_like" if r >= 0 else "joke_dislike", reward=max(0.0, r))

    def preferred_style(self) -> str:
        ranked = sorted(
            self.bandit.items(),
            key=lambda kv: (kv[1]["mean"] if kv[1]["n"] > 0 else -0.5, kv[1]["n"]),
            reverse=True,
        )
        return ranked[0][0] if ranked else "sarcasmo"

    def teach_trick(self, trigger: str, action: str, response: str) -> tuple[bool, str]:
        key = _norm_key(trigger)[:40]
        if len(key) < 2:
            return False, "Digite um comando com pelo menos 2 letras."
        act = action if action in TRICK_ACTIONS else "dance"
        resp = (response or "").strip()[:180] or f"Truque '{trigger.strip()}' executado com sucesso!"
        if key not in self.tricks and len(self.tricks) >= 120:
            oldest = min(self.tricks.items(), key=lambda kv: int(kv[1].get("uses", 0)))[0]
            del self.tricks[oldest]
        self.tricks[key] = {"action": act, "response": resp, "uses": 0}
        self.observe_interaction("trick", reward=0.8)
        self.recent_notes.append(f"Aprendeu truque '{key}' -> {act}")
        self.recent_notes = self.recent_notes[-24:]
        self.dirty = True
        self.save()
        return True, key

    def remove_trick(self, trigger: str) -> bool:
        key = _norm_key(trigger)
        if key in self.tricks:
            del self.tricks[key]
            self.dirty = True
            self.save()
            return True
        return False

    def match_trick(self, text: str) -> dict | None:
        norm = _norm_key(text)
        if not norm:
            return None
        for key, info in sorted(self.tricks.items(), key=lambda kv: -len(kv[0])):
            if key == norm or re.search(rf"(?:^|\b){re.escape(key)}(?:\b|$)", norm):
                info["uses"] = int(info.get("uses", 0)) + 1
                self.observe_interaction("trick", reward=0.4)
                self.dirty = True
                return {"trigger": key, "action": info["action"], "response": info["response"], "uses": info["uses"]}
        return None

    def remember_fact(self, key: str, value: str) -> bool:
        k = _norm_key(key)[:32]
        v = (value or "").strip()[:120]
        if not k or not v:
            return False
        if k not in self.owner_facts and len(self.owner_facts) >= 120:
            first_key = next(iter(self.owner_facts))
            del self.owner_facts[first_key]
        self.owner_facts[k] = v
        self.cognitive_xp += 4.0
        self.shift_trait("carinhoso", 0.8)
        self.recent_notes.append(f"Lembrou {k}: {v}")
        self.recent_notes = self.recent_notes[-24:]
        self.dirty = True
        self.save()
        return True

    def extract_facts_from_text(self, text: str) -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        raw = (text or "").strip()
        self.learn_slang_from_text(raw)
        self.learn_concepts_from_text(raw, weight=0.65)
        for rx in _NAME_PATTERNS:
            m = rx.search(raw)
            if m:
                val = m.group(1).strip(" .,!?")
                if len(val) >= 2 and val.lower() not in {"aqui", "bem", "mal", "feliz", "triste", "novo", "nova"}:
                    self.remember_fact("apelido", val)
                    found.append(("apelido", val))
                    break
        for rx in _LIKE_PATTERNS:
            m = rx.search(raw)
            if m:
                val = m.group(1).strip(" .,!?")
                if len(val) >= 3:
                    existing = self.owner_facts.get("gosta_de", "")
                    if existing and val.lower() not in existing.lower():
                        merged = f"{existing}, {val}"[:115]
                    else:
                        merged = val
                    self.remember_fact("gosta_de", merged)
                    self.learn_concepts_from_text(val, weight=1.3)
                    found.append(("gosta_de", val))
                    break
        return found

    def get_owner_name(self) -> str:
        return (
            self.owner_facts.get("apelido")
            or self.owner_facts.get("nome")
            or self._detected_owner_name
            or self.owner_facts.get("nome_pc")
            or ""
        )

    def facts_prompt(self) -> str:
        parts = []
        owner = self.get_owner_name()
        if owner:
            parts.append(f"Nome do humano: {owner}")
        if self.owner_facts:
            items = [f"{k}={v}" for k, v in list(self.owner_facts.items())[:8]]
            parts.append("Fatos sobre o humano: " + "; ".join(items))
        top_c = [k for k, _w in self.top_concepts(6)]
        if top_c:
            parts.append("Assuntos de interesse aprendidos: " + ", ".join(top_c))
        favs = self.favorite_tracks(3)
        if favs:
            m_txt = ", ".join(f"{r['title']}" + (f" ({r['artist']})" if r.get("artist") else "") for r in favs)
            parts.append(f"Músicas favoritas juntos: {m_txt}")
        slang = self.top_slang(4)
        if slang:
            parts.append("Expressões do humano: " + ", ".join(slang))
        if self.life_memories:
            mems = "; ".join(m["text"] for m in self.life_memories[-3:])
            parts.append(f"Memórias recentes: {mems}")
        wm_txt = self.working_memory.context_text(3)
        if wm_txt:
            parts.append(f"Memória de trabalho ativa: {wm_txt}")
        parts.append(f"Estado percebido do humano (Teoria da Mente): {self.owner_model.describe_pt()} — tom sugerido: {self.owner_model.recommended_tone()}")
        act_goal = self.goal_stack.active_goal()
        if act_goal:
            parts.append(f"Meta própria atual: {act_goal['title']}")
        top_doms = self.semantic_hierarchy.top_domains(3)
        if top_doms:
            dom_txt = ", ".join(DOMAIN_LABELS.get(d, d) for d, _ in top_doms)
            parts.append(f"Domínios de interesse: {dom_txt}")
        latest_dream = self.dream_engine.latest_dream()
        if latest_dream:
            parts.append(f"Último sonho: {latest_dream['title']} — {latest_dream['story'][:90]}")
        parts.append(f"Pensamento interno: {self.metacognition.inner_thought}")
        parts.append(f"DNA único: {self.personality_dna()} (hábito principal: {self.dominant_habit()}, evoluções: {self.evolution_cycles})")
        return ". ".join(parts) + "."

    def consolidate_sleep(self, neural_brain=None, mood_label: str = "Calmo") -> dict:
        self.sleep_consolidations += 1
        self.cognitive_xp += 5.0
        for s, rec in self.bandit.items():
            if rec["n"] >= 3.0 and abs(rec["mean"]) >= 0.25:
                rec["mean"] = max(-1.0, min(1.0, rec["mean"] * 1.06))
            elif rec["n"] < 2.0:
                rec["mean"] *= 0.85
        pruned_nodes = []
        for k, node in list(self.concept_graph.items()):
            node["w"] = round(float(node.get("w", 0.0)) * 0.94, 3)
            if node["w"] < 0.08:
                pruned_nodes.append(k)
        for k in pruned_nodes:
            self.concept_graph.pop(k, None)
        if self.concept_graph:
            self.semantic_hierarchy.rebuild(self.concept_graph)
        syn_info = {}
        mela_hz = 0.0
        dream_hz = 0.0
        if neural_brain is not None:
            if hasattr(neural_brain, "brain_stats"):
                st = neural_brain.brain_stats()
                mela_hz = float(st.get("melatonin_hz", 0.0))
                dream_hz = float(st.get("dream_gen_hz", 0.0))
            if hasattr(neural_brain, "consolidate_synapses"):
                syn_info = neural_brain.consolidate_synapses()
        dream_entry = self.dream_engine.generate_dream(
            owner_name=self.get_owner_name(),
            concepts=[k for k, _ in self.top_concepts(6)],
            life_memories=self.life_memories,
            tracks=self.favorite_tracks(3),
            working_mem=self.working_memory,
            mood_label=mood_label,
            melatonin_hz=mela_hz,
            dream_hz=dream_hz,
        )
        self.observe_interaction("dream", reward=0.6)
        self.skill_tree.gain("filosofo_onirico", 12)
        ng = self.homeostasis_plasticity.step_growth(
            experience_points=self.cognitive_xp,
            consolidations=self.sleep_consolidations,
            modules_active=self.forged_modules_count,
        )
        if neural_brain is not None and hasattr(neural_brain, "set_neurogenesis_factor"):
            neural_brain.set_neurogenesis_factor(ng)
        self.autobiography.record(
            f"Sonho #{self.sleep_consolidations}: {dream_entry['title']}",
            dream_entry["story"][:140],
            emotion="inspirado",
            tag="sonho",
        )
        self.record_life_memory("sonho", f"Sonhei '{dream_entry['title']}': {dream_entry['story'][:90]}")
        self.recent_notes.append(f"Sono #{self.sleep_consolidations}: sonhou '{dream_entry['title']}' (QI {self.iq_score()})")
        self.recent_notes = self.recent_notes[-24:]
        self.save()
        return {
            "consolidations": self.sleep_consolidations,
            "iq": self.iq_score(),
            "stage": self.cognitive_stage(),
            "synapses": syn_info,
            "dream": dream_entry,
        }

    def iq_score(self) -> int:
        slots = len(self.routine_grid)
        learned_styles = sum(1 for v in self.bandit.values() if v.get("n", 0) >= 2)
        custom_tricks = max(0, len(self.tricks) - len(DEFAULT_TRICKS))
        facts = len(self.owner_facts)
        tracks = len((self.media_memory.get("tracks") or {}))
        mems = len(self.life_memories)
        concepts = len(self.concept_graph)
        polls = len(self.poll_history)
        goals_done = self.goal_stack.completed_count()
        dreams_n = self.dream_engine.count()
        domains_n = len(self.semantic_hierarchy.top_domains(8))
        insights_n = int(self.metacognition.insight_count)
        skill_lvls = max(0, self.skill_tree.total_skill_levels() - 6)
        bio_n = len(self.autobiography.milestones)
        raw_iq = (
            84.0
            + min(110.0, math.sqrt(self.cognitive_xp) * 5.0)
            + min(36.0, slots * 1.2)
            + min(40.0, self.sleep_consolidations * 3.2)
            + min(48.0, self.evolution_cycles * 1.8)
            + min(28.0, custom_tricks * 4.5)
            + min(22.0, facts * 3.0)
            + min(14.0, learned_styles * 1.8)
            + min(24.0, tracks * 0.9 + mems * 0.30)
            + min(24.0, concepts * 0.45 + polls * 0.6)
            + min(26.0, goals_done * 2.4)
            + min(18.0, dreams_n * 1.6)
            + min(16.0, domains_n * 1.5)
            + min(18.0, insights_n * 0.9)
            + min(38.0, skill_lvls * 1.4)
            + min(24.0, bio_n * 0.6)
            + min(32.0, self.forged_modules_count * 6.0)
            + min(24.0, math.sqrt(max(0, self.vector_memories_count)) * 1.6)
        )
        return int(max(80, min(600, round(raw_iq))))

    def cognitive_stage(self) -> str:
        iq = self.iq_score()
        for minimum, label in COGNITIVE_STAGES:
            if iq >= minimum:
                return label
        return "Curioso"

    def dominant_trait(self) -> str:
        return max(self.traits.items(), key=lambda kv: kv[1])[0]

    def routine_summary(self) -> str:
        if not self.routine_grid:
            return "Ainda observando seus horários de rotina."
        totals: dict[str, int] = {}
        for cats in self.routine_grid.values():
            for c, n in cats.items():
                totals[c] = totals.get(c, 0) + n
        if not totals:
            return "Ainda observando seus horários de rotina."
        top_cat = max(totals.items(), key=lambda kv: kv[1])[0]
        return f"{len(self.routine_grid)} faixas horárias mapeadas · foco principal: {top_cat}"

    def summary(self, neural_brain=None) -> dict:
        pred_nxt, pred_conf = self.predict_next_activity(self._last_activity or "livre")
        top_doms = [
            {"id": d, "label": DOMAIN_LABELS.get(d, d), "score": sc}
            for d, sc in self.semantic_hierarchy.top_domains(5)
        ]
        out = {
            "version": 7,
            "iq": self.iq_score(),
            "iq_max": 600,
            "stage": self.cognitive_stage(),
            "dominant_trait": self.dominant_trait(),
            "preferred_style": self.preferred_style(),
            "traits": {k: round(v, 1) for k, v in self.traits.items()},
            "skill_tree": self.skill_tree.to_dict(),
            "autobiography": self.autobiography.recent(10),
            "autobiography_count": len(self.autobiography.milestones),
            "homeostasis_plasticity": self.homeostasis_plasticity.to_dict(),
            "forged_modules_count": int(self.forged_modules_count),
            "vector_memories_count": int(self.vector_memories_count),
            "routine_slots": len(self.routine_grid),
            "routine_summary": self.routine_summary(),
            "tricks": dict(self.tricks),
            "tricks_count": len(self.tricks),
            "owner_facts": dict(self.owner_facts),
            "owner_name": self.get_owner_name(),
            "sleep_consolidations": self.sleep_consolidations,
            "evolution_cycles": self.evolution_cycles,
            "age_minutes": round(self.age_minutes, 1),
            "dna": self.personality_dna(),
            "dominant_habit": self.dominant_habit(),
            "favorite_tracks": self.favorite_tracks(5),
            "life_memories": list(self.life_memories[-12:]),
            "learned_slang": self.top_slang(8),
            "top_concepts": [k for k, _w in self.top_concepts(10)],
            "concepts_count": len(self.concept_graph),
            "markov_next": pred_nxt or "",
            "markov_conf": pred_conf,
            "last_surprise": self._last_surprise,
            "attention_now": round(self.attention_receptivity(), 2),
            "poll_count": len(self.poll_history),
            "recent_polls": list(self.poll_history[-6:]),
            "working_memory": self.working_memory.top_items(6),
            "working_memory_load": self.working_memory.load_factor(),
            "active_goals": self.goal_stack.active_goals(),
            "active_goal": self.goal_stack.active_goal(),
            "goals_completed": self.goal_stack.completed_count(),
            "owner_model": self.owner_model.to_dict(),
            "owner_state_label": OWNER_STATE_LABELS.get(self.owner_model.state, self.owner_model.state.title()),
            "metacognition": self.metacognition.to_dict(),
            "dream_journal": list(self.dream_engine.dreams[-8:]),
            "latest_dream": self.dream_engine.latest_dream(),
            "dreams_count": self.dream_engine.count(),
            "semantic_hierarchy": self.semantic_hierarchy.to_dict(),
            "top_domains": top_doms,
            "media_counts": {
                "music": int(self.media_memory.get("total_music_plays", 0)),
                "videos": len(self.media_memory.get("videos") or {}),
                "whatsapp": int(self.media_memory.get("whatsapp_audios", 0)),
                "telegram": int(self.media_memory.get("telegram_audios", 0)),
            },
            "recent_notes": list(self.recent_notes[-10:]),
            "bandit": {k: {"n": int(v["n"]), "mean": round(v["mean"], 2)} for k, v in self.bandit.items()},
        }
        if neural_brain is not None and hasattr(neural_brain, "brain_stats"):
            out["brain_stats"] = neural_brain.brain_stats()
        return out
