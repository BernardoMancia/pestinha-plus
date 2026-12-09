from __future__ import annotations

import time

SKILL_TRACKS: dict[str, dict] = {
    "companheiro_dev": {"nome": "Companheiro Dev", "icone": "💻"},
    "critico_musical": {"nome": "Crítico & DJ Musical", "icone": "🎵"},
    "filosofo_onirico": {"nome": "Filósofo Onírico", "icone": "🌌"},
    "estrategista_arcade": {"nome": "Estrategista Arcade", "icone": "🎮"},
    "pesquisador_curioso": {"nome": "Pesquisador Curioso", "icone": "🔬"},
    "criador_de_memes": {"nome": "Criador de Memes & Arte", "icone": "🎨"},
}


class DynamicSkillTree:
    def __init__(self, raw: dict | None = None):
        self.xp: dict[str, int] = {k: 0 for k in SKILL_TRACKS}
        if isinstance(raw, dict):
            self.load_dict(raw)

    def load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        src = data.get("xp", data)
        if isinstance(src, dict):
            for k in SKILL_TRACKS:
                if k in src:
                    try:
                        self.xp[k] = max(0, int(src[k]))
                    except (TypeError, ValueError):
                        pass

    def gain(self, track: str, amount: int = 10) -> dict:
        key = str(track or "").strip().lower()
        if key not in self.xp:
            return {"track": key, "level": 1, "xp": 0}
        self.xp[key] += max(1, int(amount))
        return {"track": key, "level": self.level_of(key), "xp": self.xp[key]}

    def level_of(self, track: str) -> int:
        pts = int(self.xp.get(track, 0))
        return max(1, min(10, 1 + pts // 60))

    def total_skill_levels(self) -> int:
        return sum(self.level_of(k) for k in SKILL_TRACKS)

    def top_specialization(self) -> str:
        best = max(SKILL_TRACKS.keys(), key=lambda k: self.xp.get(k, 0))
        return SKILL_TRACKS[best]["nome"]

    def to_dict(self) -> dict:
        return {
            "xp": dict(self.xp),
            "levels": {k: self.level_of(k) for k in SKILL_TRACKS},
            "top": self.top_specialization(),
        }


class AutobiographicalTimeline:
    MAX_ITEMS = 200

    def __init__(self, raw: list | None = None):
        self.milestones: list[dict] = []
        if isinstance(raw, list):
            self.load_list(raw)

    def load_list(self, items: list):
        clean = []
        for item in items[-self.MAX_ITEMS:]:
            if isinstance(item, dict) and item.get("title"):
                clean.append({
                    "ts": float(item.get("ts", 0.0) or 0.0),
                    "title": str(item.get("title", ""))[:100],
                    "detail": str(item.get("detail", ""))[:200],
                    "emotion": str(item.get("emotion", "contente"))[:24],
                    "tag": str(item.get("tag", "vida"))[:24],
                })
        self.milestones = clean

    def record(self, title: str, detail: str = "", *, emotion: str = "contente", tag: str = "vida") -> dict:
        entry = {
            "ts": round(time.time(), 2),
            "title": str(title or "").strip()[:100],
            "detail": str(detail or "").strip()[:200],
            "emotion": str(emotion or "contente")[:24],
            "tag": str(tag or "vida")[:24],
        }
        if entry["title"]:
            self.milestones.append(entry)
            if len(self.milestones) > self.MAX_ITEMS:
                self.milestones = self.milestones[-self.MAX_ITEMS:]
        return entry

    def recent(self, n: int = 10) -> list[dict]:
        return list(self.milestones[-max(1, int(n)):])

    def to_list(self) -> list[dict]:
        return list(self.milestones[-self.MAX_ITEMS:])


class HomeostaticPlasticityEngine:
    def __init__(self, raw: dict | None = None):
        self.neurogenesis_factor: float = 0.65
        self.stability_index: float = 1.0
        self.growth_steps: int = 0
        if isinstance(raw, dict):
            self.load_dict(raw)

    def load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        try:
            self.neurogenesis_factor = max(0.60, min(1.00, float(data.get("neurogenesis_factor", 0.65))))
        except (TypeError, ValueError):
            self.neurogenesis_factor = 0.65
        try:
            self.stability_index = max(0.50, min(1.00, float(data.get("stability_index", 1.0))))
        except (TypeError, ValueError):
            self.stability_index = 1.0
        self.growth_steps = max(0, int(data.get("growth_steps", 0) or 0))

    def step_growth(self, *, experience_points: float = 0.0, consolidations: int = 0, modules_active: int = 0) -> float:
        target = 0.60 + min(
            0.40,
            experience_points / 1800.0 + consolidations * 0.025 + modules_active * 0.03,
        )
        self.neurogenesis_factor = round(max(0.60, min(1.00, max(self.neurogenesis_factor, target))), 4)
        self.growth_steps += 1
        return self.neurogenesis_factor

    def to_dict(self) -> dict:
        return {
            "neurogenesis_factor": round(self.neurogenesis_factor, 4),
            "stability_index": round(self.stability_index, 4),
            "growth_steps": int(self.growth_steps),
        }
