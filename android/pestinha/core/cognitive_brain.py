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
    (175, "Oráculo Pixelado"),
    (150, "Gênio Caótico"),
    (130, "Brilhante"),
    (112, "Malandro"),
    (96, "Esperto"),
    (0, "Curioso"),
)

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
        self.cognitive_xp: float = 0.0
        self.recent_notes: list[str] = []
        self.last_style: str = "sarcasmo"
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        tr = data.get("traits")
        if isinstance(tr, dict):
            for k in TRAIT_NAMES:
                v = tr.get(k)
                if isinstance(v, (int, float)) and math.isfinite(v):
                    self.traits[k] = max(0.0, min(100.0, float(v)))
        rg = data.get("routine_grid")
        if isinstance(rg, dict):
            cleaned_rg: dict[str, dict[str, int]] = {}
            for slot, cats in rg.items():
                if isinstance(slot, str) and isinstance(cats, dict):
                    cleaned_rg[slot] = {
                        str(c): max(0, int(cnt))
                        for c, cnt in cats.items()
                        if isinstance(cnt, (int, float)) and cnt > 0
                    }
            self.routine_grid = cleaned_rg
        bd = data.get("bandit")
        if isinstance(bd, dict):
            for s, rec in bd.items():
                if isinstance(s, str) and isinstance(rec, dict):
                    n = float(rec.get("n", 0.0))
                    m = float(rec.get("mean", 0.0))
                    if math.isfinite(n) and math.isfinite(m):
                        self.bandit[s] = {"n": max(0.0, n), "mean": max(-1.0, min(1.0, m))}
        tk = data.get("tricks")
        if isinstance(tk, dict):
            loaded_tricks: dict[str, dict] = {}
            for k, v in tk.items():
                nk = _norm_key(str(k))
                if nk and isinstance(v, dict):
                    act = str(v.get("action", "dance"))
                    if act not in TRICK_ACTIONS:
                        act = "dance"
                    loaded_tricks[nk] = {
                        "action": act,
                        "response": str(v.get("response", ""))[:180],
                        "uses": max(0, int(v.get("uses", 0))),
                    }
            if loaded_tricks:
                self.tricks = loaded_tricks
        facts = data.get("owner_facts")
        if isinstance(facts, dict):
            self.owner_facts = {
                str(k)[:32]: str(v)[:120]
                for k, v in facts.items()
                if str(k).strip() and str(v).strip()
            }
        self.sleep_consolidations = max(0, int(data.get("sleep_consolidations", 0)))
        cxp = data.get("cognitive_xp", 0.0)
        self.cognitive_xp = max(0.0, float(cxp)) if isinstance(cxp, (int, float)) and math.isfinite(cxp) else 0.0
        notes = data.get("recent_notes")
        if isinstance(notes, list):
            self.recent_notes = [str(x)[:140] for x in notes[-24:]]

    def to_dict(self) -> dict:
        return {
            "version": 3,
            "pet_id": self.pet_id,
            "traits": {k: round(float(v), 2) for k, v in self.traits.items()},
            "routine_grid": self.routine_grid,
            "bandit": {k: {"n": round(float(v["n"]), 2), "mean": round(float(v["mean"]), 4)} for k, v in self.bandit.items()},
            "tricks": self.tricks,
            "owner_facts": self.owner_facts,
            "sleep_consolidations": int(self.sleep_consolidations),
            "cognitive_xp": round(float(self.cognitive_xp), 2),
            "recent_notes": self.recent_notes[-24:],
            "updated_at": round(time.time(), 1),
        }

    def save(self):
        if self.path is not None:
            write_json(self.path, self.to_dict())

    def load(self) -> bool:
        if self.path is None or not self.path.exists():
            return False
        data = read_json(self.path, default=None)
        if not isinstance(data, dict):
            return False
        self._load_dict(data)
        return True

    def shift_trait(self, trait: str, delta: float):
        if trait in self.traits and math.isfinite(delta):
            self.traits[trait] = max(0.0, min(100.0, self.traits[trait] + float(delta)))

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
        }
        for trait, delta in mapping.get(kind, ()):
            self.shift_trait(trait, delta)
        self.cognitive_xp += 1.5 + max(0.0, float(reward)) * 2.0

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
        key = _norm_key(trigger)
        if len(key) < 2:
            return False, "Digite um comando com pelo menos 2 letras."
        act = action if action in TRICK_ACTIONS else "dance"
        resp = (response or "").strip()[:180] or f"Truque '{trigger.strip()}' executado com sucesso!"
        self.tricks[key] = {"action": act, "response": resp, "uses": 0}
        self.observe_interaction("trick", reward=0.8)
        self.recent_notes.append(f"Aprendeu truque '{key}' -> {act}")
        self.recent_notes = self.recent_notes[-24:]
        self.save()
        return True, key

    def remove_trick(self, trigger: str) -> bool:
        key = _norm_key(trigger)
        if key in self.tricks:
            del self.tricks[key]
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
                return {"trigger": key, "action": info["action"], "response": info["response"], "uses": info["uses"]}
        return None

    def remember_fact(self, key: str, value: str) -> bool:
        k = _norm_key(key)[:32]
        v = (value or "").strip()[:120]
        if not k or not v:
            return False
        self.owner_facts[k] = v
        self.cognitive_xp += 4.0
        self.shift_trait("carinhoso", 0.8)
        self.recent_notes.append(f"Lembrou {k}: {v}")
        self.recent_notes = self.recent_notes[-24:]
        self.save()
        return True

    def extract_facts_from_text(self, text: str) -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        raw = (text or "").strip()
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
        if not self.owner_facts:
            return ""
        items = [f"{k}={v}" for k, v in list(self.owner_facts.items())[:8]]
        return "Fatos lembrados sobre o humano: " + "; ".join(items) + "."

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
        raw_iq = (
            84.0
            + min(38.0, math.sqrt(self.cognitive_xp) * 3.6)
            + min(24.0, slots * 1.1)
            + min(18.0, self.sleep_consolidations * 3.0)
            + min(16.0, custom_tricks * 4.0)
            + min(12.0, facts * 3.0)
            + min(8.0, learned_styles * 1.5)
        )
        return int(max(80, min(200, round(raw_iq))))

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
            "recent_notes": list(self.recent_notes[-10:]),
            "bandit": {k: {"n": int(v["n"]), "mean": round(v["mean"], 2)} for k, v in self.bandit.items()},
        }
        if neural_brain is not None and hasattr(neural_brain, "brain_stats"):
            out["brain_stats"] = neural_brain.brain_stats()
        return out
