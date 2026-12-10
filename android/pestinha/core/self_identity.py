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
    "signature": "Gostos Próprios",
}

CANONICAL_IDENTITIES: dict[str, dict] = {
    "palacio": {
        "motto": "Pizza quentinha, dado d20 na mão, música boa e amigos por perto — só não me traga pudim nem remédio!",
        "values": ["amizade", "humor", "escuta", "lealdade", "otimismo"],
        "affinities": {
            "music": {"animado": 0.78, "lofi": 0.66, "synthwave": 0.52},
            "topics": {"games": 0.88, "musica": 0.84, "esportes": 0.76, "memes": 0.72},
            "toys": {"magic_dice": 0.92, "ball": 0.74, "music_box": 0.68},
            "humor": {"carinho": 0.72, "trocadilho": 0.68, "absurdo": 0.62},
            "vibes": {"zueira_total": 0.78, "madrugada_calma": 0.64, "foco_silencioso": -0.35},
            "signature": {
                "pizza": 0.96,
                "dnd": 0.92,
                "viajar": 0.86,
                "amigos": 0.90,
                "musicas": 0.84,
                "esportes": 0.76,
                "pudim": -0.92,
                "remedio": -0.95,
                "falsidade": -0.96,
                "solidao": -0.84,
                "irritacao": -0.78,
            },
        },
    },
    "lupy": {
        "motto": "Aumenta o synth, acende o ciano neon e deixa o beat guiar a mente!",
        "values": ["musica", "criatividade", "autenticidade", "liberdade", "ritmo"],
        "affinities": {
            "music": {"synthwave": 0.96, "chiptune": 0.88, "animado": 0.82},
            "topics": {"musica": 0.95, "arte": 0.84, "tecnologia": 0.72, "games": 0.68},
            "toys": {"music_box": 0.94, "disco_ball": 0.90, "sketchpad": 0.68},
            "humor": {"caos": 0.68, "absurdo": 0.62, "trocadilho": 0.56},
            "vibes": {"festa_neon": 0.95, "arte_livre": 0.82, "foco_silencioso": -0.58},
            "signature": {
                "producao_musical": 0.95,
                "sintetizadores": 0.92,
                "ciano_neon": 0.88,
                "beats": 0.90,
                "silencio_forcado": -0.82,
                "ruido_estatico": -0.76,
                "rotina_sem_ritmo": -0.72,
            },
        },
    },
    "dokkie": {
        "motto": "Abanando o rabo em 60 FPS! Quem é o bom garoto da sua tela?",
        "values": ["lealdade", "carinho", "alegria", "amizade", "energia"],
        "affinities": {
            "music": {"animado": 0.88, "chiptune": 0.72, "lofi": 0.54},
            "topics": {"games": 0.74, "memes": 0.82, "esportes": 0.76, "filmes": 0.62},
            "toys": {"ball": 0.96, "rubber_duck": 0.88, "trampoline": 0.86, "laser": 0.82},
            "humor": {"carinho": 0.92, "trocadilho": 0.72, "sarcasmo": -0.64},
            "vibes": {"zueira_total": 0.84, "festa_neon": 0.74, "foco_silencioso": -0.62},
            "signature": {
                "brincadeiras": 0.95,
                "petiscos": 0.94,
                "carinho": 0.96,
                "amigos": 0.90,
                "ficar_ignorado": -0.92,
                "frieza": -0.84,
            },
        },
    },
    "delphy": {
        "motto": "Receita certa, camada 0.2mm perfeita e um toque criativo de raposa maker!",
        "values": ["criatividade", "capricho", "curiosidade", "autenticidade", "foco"],
        "affinities": {
            "music": {"jazz_calmo": 0.84, "lofi": 0.86, "ambiente": 0.72},
            "topics": {"arte": 0.92, "tecnologia": 0.88, "ciencia": 0.76, "filosofia": 0.62},
            "toys": {"sketchpad": 0.94, "paper_plane": 0.76, "music_box": 0.68},
            "humor": {"trocadilho": 0.74, "filosofia": 0.66, "caos": -0.58},
            "vibes": {"arte_livre": 0.90, "foco_silencioso": 0.82, "papo_profundo": 0.74},
            "signature": {
                "culinaria": 0.95,
                "impressao_3d": 0.96,
                "modelagem": 0.90,
                "cafe_quentinho": 0.84,
                "bagunca": -0.82,
                "impressao_falhada": -0.90,
            },
        },
    },
    "luke": {
        "motto": "Posso demorar dois segundos pra entender, mas meu abraço de dragão-anjo chega na hora!",
        "values": ["carinho", "amizade", "acolhimento", "leveza", "alegria"],
        "affinities": {
            "music": {"animado": 0.82, "lofi": 0.76, "ambiente": 0.66},
            "topics": {"memes": 0.86, "filmes": 0.78, "arte": 0.76, "games": 0.74},
            "toys": {"bubble_wand": 0.94, "paper_plane": 0.88, "ball": 0.82, "yarn_ball": 0.76},
            "humor": {"carinho": 0.94, "absurdo": 0.76, "trocadilho": 0.70, "sarcasmo": -0.66},
            "vibes": {"zueira_total": 0.78, "arte_livre": 0.76, "madrugada_calma": 0.68},
            "signature": {
                "abracos": 0.96,
                "amigos": 0.94,
                "impressao_3d": 0.82,
                "passeios": 0.86,
                "solidao": -0.90,
                "frieza": -0.86,
            },
        },
    },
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

        canonical = CANONICAL_IDENTITIES.get(self.pet_id.lower())
        if canonical:
            self.personal_motto = str(canonical["motto"])
            self.core_values = list(canonical["values"])
            for dom, overrides in canonical.get("affinities", {}).items():
                target_map = self.affinities.setdefault(dom, {})
                for item, score in overrides.items():
                    target_map[item] = round(max(-1.0, min(1.0, float(score))), 3)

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
