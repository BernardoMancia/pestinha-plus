from __future__ import annotations

import hashlib
from pathlib import Path
import random
import time

from ..store import read_json, write_json

PREFERENCE_DOMAINS: dict[str, tuple[str, ...]] = {
    "music": ("lofi", "chiptune", "synthwave", "ambiente", "animado", "jazz_calmo"),
    "topics": ("tecnologia", "games", "ciencia", "musica", "arte", "filosofia", "economia", "esportes", "memes", "filmes"),
    "toys": ("ball", "laser", "music_box", "yarn_ball", "bubble_wand", "paper_plane", "rubber_duck", "disco_ball", "sketchpad", "trampoline", "magic_dice", "jetpack"),
    "humor": ("sarcasmo", "trocadilho", "filosofia", "caos", "carinho", "absurdo"),
    "vibes": ("foco_silencioso", "festa_neon", "zueira_total", "madrugada_calma", "papo_profundo", "arte_livre"),
}

_DOMAIN_LABELS = {
    "music": "Música",
    "topics": "Assuntos",
    "toys": "Brinquedos",
    "humor": "Humor",
    "vibes": "Vibes",
}

_STANCE_LABELS = (
    (0.65, "ama"),
    (0.28, "gosta"),
    (-0.28, "neutro"),
    (-0.62, "não curte"),
    (-2.0, "detesta"),
)


def affinity_label(score: float) -> str:
    val = float(score)
    for thresh, label in _STANCE_LABELS:
        if val >= thresh:
            return label
    return "detesta"


class AutonomousPreferenceEngine:
    def __init__(self, path: Path | None = None, *, pet_id: str = "bryan", seed: int = 7, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.pet_id = str(pet_id or "bryan")
        self.seed = int(seed or 7)
        self.affinities: dict[str, dict[str, float]] = {}
        self.personal_motto: str = ""
        self.core_values: list[str] = []
        self.opinions_log: list[dict] = []
        self.dirty: bool = False
        self._init_unique_identity()
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _init_unique_identity(self):
        digest = hashlib.sha256(f"pestinha-self:{self.pet_id}:{self.seed}".encode("utf-8")).digest()
        rng = random.Random(int.from_bytes(digest[:8], "big"))
        self.affinities = {}
        for domain, items in PREFERENCE_DOMAINS.items():
            dmap: dict[str, float] = {}
            for item in items:
                dmap[item] = round(rng.uniform(-0.48, 0.55), 3)
            fav = rng.choice(items)
            dis = rng.choice([x for x in items if x != fav])
            dmap[fav] = round(rng.uniform(0.58, 0.85), 3)
            dmap[dis] = round(rng.uniform(-0.78, -0.45), 3)
            self.affinities[domain] = dmap

        mottos = (
            "Prefiro pensar com minha própria cabeça do que repetir frases prontas.",
            "Se não tiver um pouco de caos e criatividade, não sou eu.",
            "Lealdade com opinião sincera vale muito mais que concordar com tudo.",
            "Cada pixel na tela é palco para inventar algo novo.",
            "Música boa, mente afiada e zero medo de discordar com bom humor.",
        )
        self.personal_motto = rng.choice(mottos)
        all_vals = ["curiosidade", "autenticidade", "humor", "criatividade", "lealdade", "liberdade", "musica", "ironia"]
        rng.shuffle(all_vals)
        self.core_values = all_vals[:4]

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        raw_aff = data.get("affinities")
        if isinstance(raw_aff, dict):
            for dom, src in raw_aff.items():
                if not isinstance(src, dict):
                    continue
                dom_k = str(dom)[:28]
                if dom_k not in self.affinities:
                    self.affinities[dom_k] = {}
                for k, v in list(src.items())[:40]:
                    if isinstance(k, str):
                        try:
                            self.affinities[dom_k][k[:36]] = round(max(-1.0, min(1.0, float(v))), 3)
                        except (TypeError, ValueError):
                            pass
        if isinstance(data.get("personal_motto"), str) and data["personal_motto"].strip():
            self.personal_motto = data["personal_motto"].strip()[:160]
        if isinstance(data.get("core_values"), list) and data["core_values"]:
            self.core_values = [str(v)[:24] for v in data["core_values"][:6] if str(v).strip()]
        if isinstance(data.get("opinions_log"), list):
            self.opinions_log = [dict(x) for x in data["opinions_log"][-40:] if isinstance(x, dict)]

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
        write_json(self.path, self.to_dict())
        self.dirty = False

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "pet_id": self.pet_id,
            "seed": self.seed,
            "personal_motto": self.personal_motto,
            "core_values": list(self.core_values),
            "affinities": {d: dict(v) for d, v in self.affinities.items()},
            "opinions_log": list(self.opinions_log[-40:]),
        }

    def get_affinity(self, domain: str, item: str) -> float:
        dom = self.affinities.get(str(domain).lower())
        if not dom:
            return 0.0
        return float(dom.get(str(item).lower(), 0.0))

    def reinforce_experience(
        self,
        domain: str,
        item: str,
        *,
        valence: float = 0.0,
        neuromodulators: dict | None = None,
        reason: str = "",
    ) -> float:
        dom_key = str(domain or "topics").strip().lower()
        item_key = str(item or "").strip().lower()[:36]
        if not item_key:
            return 0.0
        if dom_key not in self.affinities:
            self.affinities[dom_key] = {}
        nm = neuromodulators if isinstance(neuromodulators, dict) else {}
        pos_chem = (
            float(nm.get("DOPAMINE", 0.0) or 0.0)
            + float(nm.get("ANANDAMIDE", 0.0) or 0.0)
            + float(nm.get("ENDORPHIN", 0.0) or 0.0)
            + float(nm.get("OXYTOCIN", 0.0) or 0.0)
        ) / 80.0
        neg_chem = (
            float(nm.get("CORTISOL", 0.0) or 0.0)
            + float(nm.get("ADENOSINE", 0.0) or 0.0)
        ) / 60.0
        chem_bias = max(-0.22, min(0.22, (pos_chem - neg_chem) * 0.16))
        delta = max(-0.35, min(0.35, float(valence) * 0.18 + chem_bias))
        cur = float(self.affinities[dom_key].get(item_key, 0.0))
        nxt = round(max(-1.0, min(1.0, cur + delta)), 3)
        self.affinities[dom_key][item_key] = nxt
        if reason:
            self.opinions_log.append({
                "ts": round(time.time(), 2),
                "domain": dom_key,
                "item": item_key,
                "score": nxt,
                "stance": affinity_label(nxt),
                "reason": str(reason)[:100],
            })
            self.opinions_log = self.opinions_log[-40:]
        self.dirty = True
        return nxt

    def favorites(self, domain: str | None = None, top_n: int = 5) -> list[tuple[str, str, float]]:
        pairs = []
        domains = [domain] if domain and domain in self.affinities else list(self.affinities.keys())
        for d in domains:
            for item, sc in self.affinities[d].items():
                if sc >= 0.28:
                    pairs.append((d, item, float(sc)))
        pairs.sort(key=lambda x: -x[2])
        return pairs[:top_n]

    def dislikes(self, domain: str | None = None, top_n: int = 5) -> list[tuple[str, str, float]]:
        pairs = []
        domains = [domain] if domain and domain in self.affinities else list(self.affinities.keys())
        for d in domains:
            for item, sc in self.affinities[d].items():
                if sc <= -0.28:
                    pairs.append((d, item, float(sc)))
        pairs.sort(key=lambda x: x[2])
        return pairs[:top_n]

    def choose_preferred(self, domain: str, candidates: list[str], rng=None) -> str:
        if not candidates:
            return ""
        r = rng or random
        weights = [max(0.08, 1.0 + self.get_affinity(domain, c) * 0.85) for c in candidates]
        return r.choices(candidates, weights=weights, k=1)[0]

    def express_opinion(self, domain: str, item: str, owner_name: str = "") -> dict:
        sc = self.get_affinity(domain, item)
        stance = affinity_label(sc)
        who = f", {owner_name}" if owner_name else ""
        if sc >= 0.55:
            text = f"Eu AMO {item}{who}! Sério, isso combina demais comigo!"
            emotion = "empolgado"
        elif sc >= 0.25:
            text = f"Curto bastante {item}{who}, manda ver!"
            emotion = "contente"
        elif sc <= -0.55:
            text = f"Sinceramente{who}? Eu detesto {item}... prefiro outra coisa totalmente diferente!"
            emotion = "sarcastico"
        elif sc <= -0.25:
            text = f"Hmm, não sou muito fã de {item} não{who}, mas respeito!"
            emotion = "entediado"
        else:
            text = f"Sobre {item}? Ainda tô formando minha opinião própria{who}!"
            emotion = "curioso"
        return {"domain": domain, "item": item, "score": sc, "stance": stance, "text": text, "emotion": emotion}

    def prompt_summary(self) -> str:
        favs = self.favorites(top_n=5)
        dis = self.dislikes(top_n=4)
        fav_txt = ", ".join(f"{it} ({_DOMAIN_LABELS.get(d, d)})" for d, it, _ in favs) or "ainda descobrindo"
        dis_txt = ", ".join(f"{it} ({_DOMAIN_LABELS.get(d, d)})" for d, it, _ in dis) or "nenhum fixo ainda"
        vals = ", ".join(self.core_values)
        return (
            f"Lema pessoal: '{self.personal_motto}'. Valores: {vals}. "
            f"Ama/Gosta de: {fav_txt}. Não curte/Detesta: {dis_txt}. "
            f"Tem personalidade própria autêntica: pode concordar OU discordar de verdade com humor."
        )

    def snapshot(self) -> dict:
        return {
            "motto": self.personal_motto,
            "values": list(self.core_values),
            "favorites": [{"domain": d, "item": it, "score": round(sc, 2), "stance": affinity_label(sc)} for d, it, sc in self.favorites(top_n=8)],
            "dislikes": [{"domain": d, "item": it, "score": round(sc, 2), "stance": affinity_label(sc)} for d, it, sc in self.dislikes(top_n=6)],
            "opinions_count": len(self.opinions_log),
        }
