from __future__ import annotations

import math
import re
import time
from datetime import datetime
from pathlib import Path

from ..store import read_json, write_json

COMEDY_STYLES = ("sarcasmo", "trocadilho", "filosofia", "caos", "carinho", "absurdo")
TRAIT_NAMES = ("zueiro", "carinhoso", "nerd", "caotico", "filosofo", "focado")
TRICK_ACTIONS = ("dance", "ninja", "drama", "fireworks", "joke", "note", "spin", "caress")

COGNITIVE_STAGES = (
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
}

PET_DEFAULT_TRAITS = {
    "bryan": {"zueiro": 58.0, "carinhoso": 48.0, "nerd": 62.0, "caotico": 55.0, "filosofo": 35.0, "focado": 45.0},
    "jorge": {"zueiro": 70.0, "carinhoso": 32.0, "nerd": 55.0, "caotico": 64.0, "filosofo": 40.0, "focado": 68.0},
    "mimir": {"zueiro": 48.0, "carinhoso": 38.0, "nerd": 65.0, "caotico": 35.0, "filosofo": 78.0, "focado": 55.0},
    "luna": {"zueiro": 44.0, "carinhoso": 74.0, "nerd": 52.0, "caotico": 38.0, "filosofo": 50.0, "focado": 52.0},
    "lula": {"zueiro": 62.0, "carinhoso": 64.0, "nerd": 40.0, "caotico": 50.0, "filosofo": 62.0, "focado": 48.0},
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
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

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

    def to_dict(self) -> dict:
        return {
            "version": 4,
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

    def shift_trait(self, trait: str, delta: float):
        if trait in self.traits and math.isfinite(delta):
            self.traits[trait] = max(0.0, min(100.0, self.traits[trait] + float(delta)))
            self.dirty = True

    def observe_interaction(self, kind: str, reward: float = 0.0):
        mapping = {
            "caress": (("carinhoso", 1.2), ("caotico", -0.2)),
            "poke": (("caotico", 0.7), ("zueiro", 0.5)),
            "joke_like": (("zueiro", 1.4), ("carinhoso", 0.4)),
            "joke_dislike": (("zueiro", -0.6), ("filosofo", 0.5)),
            "trick": (("nerd", 1.3), ("focado", 0.8), ("zueiro", 0.4)),
            "bughunt": (("caotico", 0.9), ("nerd", 0.9)),
            "jokenpo": (("zueiro", 1.0), ("caotico", 0.8)),
            "quiz": (("nerd", 1.5), ("filosofo", 0.8)),
            "work": (("focado", 1.3), ("nerd", 0.6)),
            "chat": (("filosofo", 0.9), ("carinhoso", 0.7)),
            "dance": (("zueiro", 1.0), ("carinhoso", 0.5)),
            "ninja": (("caotico", 1.2), ("zueiro", 0.8)),
            "drama": (("zueiro", 1.1), ("caotico", 0.6)),
            "music": (("carinhoso", 0.8), ("zueiro", 0.5)),
            "video": (("nerd", 0.7), ("filosofo", 0.4)),
            "voice_msg": (("zueiro", 0.7), ("carinhoso", 0.5)),
            "screen_seen": (("nerd", 0.6), ("filosofo", 0.6)),
            "cursor_play": (("caotico", 0.8), ("zueiro", 0.8)),
            "hide_behind": (("filosofo", 0.6), ("carinhoso", 0.3)),
        }
        for trait, delta in mapping.get(kind, ()):
            self.shift_trait(trait, delta)
        self.cognitive_xp += 1.5 + max(0.0, float(reward)) * 2.0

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
            label = f"{clean_title} ({clean_artist})" if clean_artist else clean_title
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
        if dom_habit == "musical":
            self.shift_trait("carinhoso", 0.35)
        elif dom_habit == "cacador_cursor":
            self.shift_trait("caotico", 0.35)
        elif dom_habit == "observador":
            self.shift_trait("nerd", 0.35)
        elif dom_habit == "timido_janelas":
            self.shift_trait("filosofo", 0.35)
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
        for rx in _NAME_PATTERNS:
            m = rx.search(raw)
            if m:
                val = m.group(1).strip(" .,!?")
                if len(val) >= 2:
                    self.remember_fact("apelido", val)
                    found.append(("apelido", val))
                    break
        for rx in _LIKE_PATTERNS:
            m = rx.search(raw)
            if m:
                val = m.group(1).strip(" .,!?")
                if len(val) >= 3:
                    self.remember_fact("gosta_de", val)
                    found.append(("gosta_de", val))
                    break
        return found

    def get_owner_name(self) -> str:
        return self.owner_facts.get("apelido") or self.owner_facts.get("nome") or ""

    def facts_prompt(self) -> str:
        parts = []
        if self.owner_facts:
            items = [f"{k}={v}" for k, v in list(self.owner_facts.items())[:8]]
            parts.append("Fatos sobre o humano: " + "; ".join(items))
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
        parts.append(f"DNA único: {self.personality_dna()} (hábito principal: {self.dominant_habit()}, evoluções: {self.evolution_cycles})")
        return ". ".join(parts) + "."

    def consolidate_sleep(self, neural_brain=None) -> dict:
        self.sleep_consolidations += 1
        self.cognitive_xp += 5.0
        for s, rec in self.bandit.items():
            if rec["n"] >= 3.0 and abs(rec["mean"]) >= 0.25:
                rec["mean"] = max(-1.0, min(1.0, rec["mean"] * 1.06))
            elif rec["n"] < 2.0:
                rec["mean"] *= 0.85
        syn_info = {}
        if neural_brain is not None and hasattr(neural_brain, "consolidate_synapses"):
            syn_info = neural_brain.consolidate_synapses()
        self.recent_notes.append(f"Sono #{self.sleep_consolidations}: memórias consolidadas (QI {self.iq_score()})")
        self.recent_notes = self.recent_notes[-24:]
        self.save()
        return {
            "consolidations": self.sleep_consolidations,
            "iq": self.iq_score(),
            "stage": self.cognitive_stage(),
            "synapses": syn_info,
        }

    def iq_score(self) -> int:
        slots = len(self.routine_grid)
        learned_styles = sum(1 for v in self.bandit.values() if v.get("n", 0) >= 2)
        custom_tricks = max(0, len(self.tricks) - len(DEFAULT_TRICKS))
        facts = len(self.owner_facts)
        tracks = len((self.media_memory.get("tracks") or {}))
        mems = len(self.life_memories)
        raw_iq = (
            84.0
            + min(56.0, math.sqrt(self.cognitive_xp) * 3.8)
            + min(26.0, slots * 1.1)
            + min(24.0, self.sleep_consolidations * 3.0)
            + min(30.0, self.evolution_cycles * 1.6)
            + min(18.0, custom_tricks * 4.0)
            + min(14.0, facts * 3.0)
            + min(10.0, learned_styles * 1.5)
            + min(16.0, tracks * 0.8 + mems * 0.25)
        )
        return int(max(80, round(raw_iq)))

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
        out = {
            "iq": self.iq_score(),
            "stage": self.cognitive_stage(),
            "dominant_trait": self.dominant_trait(),
            "preferred_style": self.preferred_style(),
            "traits": {k: round(v, 1) for k, v in self.traits.items()},
            "routine_slots": len(self.routine_grid),
            "routine_summary": self.routine_summary(),
            "tricks": dict(self.tricks),
            "tricks_count": len(self.tricks),
            "owner_facts": dict(self.owner_facts),
            "sleep_consolidations": self.sleep_consolidations,
            "evolution_cycles": self.evolution_cycles,
            "age_minutes": round(self.age_minutes, 1),
            "dna": self.personality_dna(),
            "dominant_habit": self.dominant_habit(),
            "favorite_tracks": self.favorite_tracks(5),
            "life_memories": list(self.life_memories[-12:]),
            "learned_slang": self.top_slang(8),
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
