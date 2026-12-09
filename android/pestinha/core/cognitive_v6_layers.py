from __future__ import annotations

import math
import re
import time


OWNER_STATES = (
    "focado",
    "relaxado",
    "cansado",
    "estressado",
    "interativo",
    "ausente",
)

OWNER_STATE_LABELS = {
    "focado": "Focado",
    "relaxado": "Relaxado",
    "cansado": "Cansado",
    "estressado": "Estressado",
    "interativo": "Interativo",
    "ausente": "Ausente",
}

SEMANTIC_DOMAINS = (
    "tecnologia",
    "games",
    "musica",
    "entretenimento",
    "trabalho_estudo",
    "social_emocao",
    "bem_estar",
    "curiosidades_mundo",
)

DOMAIN_LABELS = {
    "tecnologia": "Tecnologia & Código",
    "games": "Jogos & Diversão",
    "musica": "Música & Ritmo",
    "entretenimento": "Vídeos & Cultura",
    "trabalho_estudo": "Trabalho & Estudo",
    "social_emocao": "Social & Afeto",
    "bem_estar": "Bem-Estar & Rotina",
    "curiosidades_mundo": "Mundo & Ciência",
}

_DOMAIN_KEYWORDS = {
    "tecnologia": (
        "python", "java", "codigo", "code", "vscode", "github", "git", "linux", "windows",
        "android", "servidor", "api", "dados", "banco", "sql", "docker", "rede", "neural",
        "sinapse", "ia", "inteligencia", "algoritmo", "debug", "bug", "terminal", "script",
        "computador", "hardware", "cpu", "gpu", "ram", "nuvem", "app", "software", "build",
    ),
    "games": (
        "jogo", "jogos", "game", "games", "steam", "minecraft", "valorant", "fortnite",
        "gta", "rpg", "fps", "boss", "fase", "controle", "xbox", "playstation", "nintendo",
        "partida", "rank", "ranked", "skin", "loot", "gamer", "jokenpo", "quiz",
    ),
    "musica": (
        "musica", "musicas", "som", "spotify", "playlist", "album", "banda", "cantor",
        "rock", "pop", "rap", "trap", "funk", "jazz", "eletronica", "lofi", "beat",
        "violao", "guitarra", "piano", "bateria", "show", "audio", "podcast",
    ),
    "entretenimento": (
        "video", "videos", "youtube", "filme", "filmes", "serie", "series", "anime",
        "manga", "netflix", "twitch", "live", "stream", "cinema", "livro", "historia",
        "meme", "piada", "humor", "desenho", "arte", "criativo",
    ),
    "trabalho_estudo": (
        "trabalho", "trabalhar", "projeto", "reuniao", "entrega", "prazo", "tarefa",
        "estudo", "estudar", "prova", "faculdade", "escola", "curso", "aula", "planilha",
        "documento", "email", "cliente", "meta", "foco", "produtividade",
    ),
    "social_emocao": (
        "amigo", "amigos", "familia", "conversa", "conversar", "chat", "whatsapp", "telegram",
        "discord", "amor", "carinho", "abraco", "feliz", "triste", "saudade", "risada",
        "enquete", "companhia", "juntos", "festa", "encontro", "humano",
    ),
    "bem_estar": (
        "sono", "dormir", "soneca", "agua", "cafe", "comida", "almoco", "jantar", "lanche",
        "treino", "academia", "corrida", "caminhada", "descanso", "pausa", "respirar",
        "saude", "calma", "relaxar", "sono", "madrugada",
    ),
    "curiosidades_mundo": (
        "noticia", "noticias", "ciencia", "espaco", "universo", "planeta", "clima",
        "tempo", "chuva", "sol", "economia", "politica", "viagem", "cidade", "pais",
        "natureza", "animal", "estrela", "fisica", "quimica", "biologia", "futuro",
    ),
}

_GOAL_TEMPLATES = (
    {
        "id": "goal_learn_concepts",
        "kind": "concept",
        "title": "Aprender 2 novos assuntos com você",
        "target": 2.0,
        "reward_xp": 28,
        "domain": "curiosidades_mundo",
        "priority": 0.72,
    },
    {
        "id": "goal_bond_care",
        "kind": "bond",
        "title": "Trocar carinho ou uma boa conversa",
        "target": 2.0,
        "reward_xp": 25,
        "domain": "social_emocao",
        "priority": 0.78,
    },
    {
        "id": "goal_play_spark",
        "kind": "play",
        "title": "Se divertir juntos com truque ou mini-jogo",
        "target": 1.0,
        "reward_xp": 30,
        "domain": "games",
        "priority": 0.70,
    },
    {
        "id": "goal_poll_curiosity",
        "kind": "poll",
        "title": "Descobrir uma preferência sua numa enquete",
        "target": 1.0,
        "reward_xp": 24,
        "domain": "social_emocao",
        "priority": 0.68,
    },
    {
        "id": "goal_quiet_focus",
        "kind": "focus_support",
        "title": "Fazer companhia tranquila enquanto você foca",
        "target": 3.0,
        "reward_xp": 26,
        "domain": "trabalho_estudo",
        "priority": 0.74,
    },
    {
        "id": "goal_music_vibe",
        "kind": "media",
        "title": "Curtir uma música ou vídeo juntos",
        "target": 1.0,
        "reward_xp": 22,
        "domain": "musica",
        "priority": 0.66,
    },
    {
        "id": "goal_dream_share",
        "kind": "dream",
        "title": "Sonhar no descanso e te contar ao acordar",
        "target": 1.0,
        "reward_xp": 32,
        "domain": "bem_estar",
        "priority": 0.64,
    },
)


def _norm_tok(text: str) -> str:
    raw = str(text or "").strip().lower()
    raw = re.sub(r"[áàãâ]", "a", raw)
    raw = re.sub(r"[éê]", "e", raw)
    raw = re.sub(r"[í]", "i", raw)
    raw = re.sub(r"[óôõ]", "o", raw)
    raw = re.sub(r"[ú]", "u", raw)
    raw = re.sub(r"[ç]", "c", raw)
    raw = re.sub(r"\s+", " ", raw)
    return raw


def _sf(val, default: float = 0.0, lo: float = -1e9, hi: float = 1e9) -> float:
    if isinstance(val, bool) or val is None:
        return default
    try:
        num = float(val)
        if not math.isfinite(num):
            return default
        return max(lo, min(hi, num))
    except (TypeError, ValueError, OverflowError):
        return default


def _si(val, default: int = 0, lo: int = 0, hi: int = 10_000_000) -> int:
    if isinstance(val, bool) or val is None:
        return default
    try:
        num = float(val)
        if not math.isfinite(num):
            return default
        return max(lo, min(hi, int(num)))
    except (TypeError, ValueError, OverflowError):
        return default


class WorkingMemoryBuffer:
    MAX_SLOTS = 8

    def __init__(self, raw: dict | None = None):
        self.slots: list[dict] = []
        if isinstance(raw, dict):
            self.from_dict(raw)

    def push(self, kind: str, key: str, summary: str, salience: float = 0.78, now: float | None = None):
        k = str(kind or "ctx").strip()[:20]
        ky = _norm_tok(key)[:36]
        sm = str(summary or "").strip()[:120]
        if not sm:
            return
        ts = round(float(now if now is not None else time.time()), 1)
        sal = max(0.10, min(1.0, float(salience)))
        for item in self.slots:
            if item["kind"] == k and (item["key"] == ky or item["summary"] == sm):
                item["summary"] = sm
                item["salience"] = round(min(1.0, max(float(item["salience"]), sal) + 0.08), 3)
                item["ts"] = ts
                self._trim()
                return
        self.slots.append({
            "kind": k,
            "key": ky or _norm_tok(sm)[:24],
            "summary": sm,
            "salience": round(sal, 3),
            "ts": ts,
        })
        self._trim()

    def decay_tick(
        self,
        dt_s: float = 10.0,
        ach_hz: float = 0.0,
        glut_hz: float = 0.0,
        gaba_hz: float = 0.0,
        now: float | None = None,
    ):
        dt = max(0.5, min(600.0, float(dt_s)))
        retention = 1.0 + min(0.65, float(ach_hz) / 55.0) + min(0.35, float(glut_hz) / 70.0)
        prune_push = 1.0 + min(0.55, float(gaba_hz) / 60.0)
        tau_s = (260.0 * retention) / prune_push
        factor = math.exp(-dt / max(45.0, tau_s))
        kept = []
        for item in self.slots:
            new_sal = float(item.get("salience", 0.5)) * factor
            if new_sal >= 0.08:
                item["salience"] = round(new_sal, 3)
                kept.append(item)
        self.slots = kept
        self._trim()

    def _trim(self):
        self.slots.sort(key=lambda r: (-float(r.get("salience", 0.0)), -float(r.get("ts", 0.0))))
        if len(self.slots) > self.MAX_SLOTS:
            self.slots = self.slots[:self.MAX_SLOTS]

    def top_items(self, limit: int = 5) -> list[dict]:
        self._trim()
        return [dict(x) for x in self.slots[:max(1, int(limit))]]

    def context_text(self, limit: int = 4) -> str:
        items = self.top_items(limit)
        if not items:
            return ""
        return "; ".join(f"{x['summary']}" for x in items)

    def load_factor(self) -> float:
        if not self.slots:
            return 0.0
        total_sal = sum(float(x.get("salience", 0.0)) for x in self.slots)
        return round(min(1.0, total_sal / float(self.MAX_SLOTS * 0.85)), 3)

    def to_dict(self) -> dict:
        self._trim()
        return {"slots": [dict(x) for x in self.slots]}

    def from_dict(self, raw: dict):
        self.slots = []
        items = raw.get("slots") if isinstance(raw, dict) else None
        if isinstance(items, list):
            for entry in items[:self.MAX_SLOTS]:
                if isinstance(entry, dict) and entry.get("summary"):
                    self.slots.append({
                        "kind": str(entry.get("kind", "ctx"))[:20],
                        "key": str(entry.get("key", ""))[:36],
                        "summary": str(entry.get("summary", ""))[:120],
                        "salience": round(_sf(entry.get("salience", 0.5), 0.5, 0.08, 1.0), 3),
                        "ts": round(_sf(entry.get("ts", 0.0), 0.0, 0.0, 1e12), 1),
                    })
        self._trim()


class GoalStackEngine:
    MAX_ACTIVE = 3
    MAX_COMPLETED = 24

    def __init__(self, raw: dict | None = None):
        self.active: list[dict] = []
        self.completed: list[dict] = []
        self.total_completed: int = 0
        if isinstance(raw, dict):
            self.from_dict(raw)

    def ensure_active_goals(
        self,
        traits: dict | None = None,
        owner_state: str = "relaxado",
        hour: int = 14,
        neuromods: dict | None = None,
        now: float | None = None,
    ) -> list[dict]:
        traits = traits or {}
        neuromods = neuromods or {}
        ts = round(float(now if now is not None else time.time()), 1)
        existing_ids = {g["id"] for g in self.active}
        if len(self.active) >= self.MAX_ACTIVE:
            return self.active_goals()

        scored = []
        for tpl in _GOAL_TEMPLATES:
            if tpl["id"] in existing_ids:
                continue
            score = float(tpl["priority"])
            kind = tpl["kind"]
            if kind == "focus_support" and owner_state in ("focado", "estressado"):
                score += 0.35
            elif kind == "bond" and (traits.get("empatico", 50) >= 55 or neuromods.get("OXYTOCIN", 0) >= 8):
                score += 0.28
            elif kind == "play" and owner_state in ("relaxado", "interativo"):
                score += 0.25
            elif kind == "concept" and (traits.get("nerd", 50) >= 55 or traits.get("criativo", 50) >= 55):
                score += 0.24
            elif kind == "dream" and (hour >= 22 or hour <= 6 or neuromods.get("MELATONIN", 0) >= 8):
                score += 0.36
            elif kind == "poll" and owner_state == "interativo":
                score += 0.26
            scored.append((score, tpl))
        scored.sort(key=lambda kv: -kv[0])

        for score, tpl in scored:
            if len(self.active) >= self.MAX_ACTIVE:
                break
            self.active.append({
                "id": tpl["id"],
                "kind": tpl["kind"],
                "title": tpl["title"],
                "target": float(tpl["target"]),
                "progress": 0.0,
                "priority": round(min(1.0, score), 2),
                "reward_xp": int(tpl["reward_xp"]),
                "domain": tpl["domain"],
                "created_at": ts,
            })
        self.active.sort(key=lambda g: -float(g.get("priority", 0.5)))
        return self.active_goals()

    def advance_goal(self, kind: str, delta: float = 1.0, now: float | None = None) -> list[dict]:
        k = str(kind or "").strip().lower()
        d = max(0.0, min(10.0, float(delta)))
        if not k or d <= 0.0:
            return []
        ts = round(float(now if now is not None else time.time()), 1)
        finished = []
        still_active = []
        for g in self.active:
            if g.get("kind") == k:
                g["progress"] = round(min(float(g["target"]), float(g.get("progress", 0.0)) + d), 2)
                if g["progress"] >= float(g["target"]):
                    done_entry = {
                        "id": g["id"],
                        "kind": g["kind"],
                        "title": g["title"],
                        "reward_xp": int(g.get("reward_xp", 24)),
                        "domain": g.get("domain", "social_emocao"),
                        "completed_at": ts,
                    }
                    self.completed.append(done_entry)
                    self.total_completed += 1
                    finished.append(done_entry)
                    continue
            still_active.append(g)
        self.active = still_active
        if len(self.completed) > self.MAX_COMPLETED:
            self.completed = self.completed[-self.MAX_COMPLETED:]
        return finished

    def active_goal(self) -> dict | None:
        if not self.active:
            return None
        return dict(self.active[0])

    def active_goals(self) -> list[dict]:
        return [dict(g) for g in self.active]

    def completed_count(self) -> int:
        return int(self.total_completed)

    def to_dict(self) -> dict:
        return {
            "active": [dict(g) for g in self.active[:self.MAX_ACTIVE]],
            "completed": [dict(g) for g in self.completed[-self.MAX_COMPLETED:]],
            "total_completed": int(self.total_completed),
        }

    def from_dict(self, raw: dict):
        self.active = []
        self.completed = []
        if not isinstance(raw, dict):
            return
        act = raw.get("active")
        if isinstance(act, list):
            for g in act[:self.MAX_ACTIVE]:
                if isinstance(g, dict) and g.get("id") and g.get("title"):
                    tgt = _sf(g.get("target", 1.0), 1.0, 0.5, 100.0)
                    self.active.append({
                        "id": str(g.get("id"))[:32],
                        "kind": str(g.get("kind", "bond"))[:24],
                        "title": str(g.get("title"))[:110],
                        "target": round(tgt, 2),
                        "progress": round(_sf(g.get("progress", 0.0), 0.0, 0.0, tgt), 2),
                        "priority": round(_sf(g.get("priority", 0.6), 0.6, 0.1, 1.0), 2),
                        "reward_xp": _si(g.get("reward_xp", 24), 24, 5, 200),
                        "domain": str(g.get("domain", "social_emocao"))[:24],
                        "created_at": round(_sf(g.get("created_at", 0.0), 0.0, 0.0, 1e12), 1),
                    })
        comp = raw.get("completed")
        if isinstance(comp, list):
            for g in comp[-self.MAX_COMPLETED:]:
                if isinstance(g, dict) and g.get("title"):
                    self.completed.append({
                        "id": str(g.get("id", ""))[:32],
                        "kind": str(g.get("kind", "bond"))[:24],
                        "title": str(g.get("title"))[:110],
                        "reward_xp": _si(g.get("reward_xp", 24), 24, 5, 200),
                        "domain": str(g.get("domain", "social_emocao"))[:24],
                        "completed_at": round(_sf(g.get("completed_at", 0.0), 0.0, 0.0, 1e12), 1),
                    })
        self.total_completed = max(len(self.completed), _si(raw.get("total_completed", len(self.completed)), 0, 0, 1_000_000))


class OwnerMentalModel:
    def __init__(self, raw: dict | None = None):
        self.state: str = "relaxado"
        self.confidence: float = 0.55
        self.intrusion_budget: float = 0.72
        self.signals: list[str] = ["Observando seu ritmo atual."]
        self.updated_at: float = 0.0
        self.state_counts: dict[str, int] = {s: 0 for s in OWNER_STATES}
        if isinstance(raw, dict):
            self.from_dict(raw)

    def update(
        self,
        activity: str = "livre",
        typing_rate: float = 0.0,
        idle_s: float = 0.0,
        hour: int = 14,
        chat_sentiment: float = 0.0,
        dismiss_recent: float = 0.0,
        caress_recent: float = 0.0,
        attention_receptivity: float = 0.65,
        now: float | None = None,
    ) -> dict:
        act = str(activity or "livre").strip().lower()
        t_rate = max(0.0, min(1.0, float(typing_rate)))
        idle = max(0.0, float(idle_s))
        sent = max(-1.0, min(1.0, float(chat_sentiment)))
        dism = max(0.0, min(1.0, float(dismiss_recent)))
        car = max(0.0, min(1.0, float(caress_recent)))
        att = max(0.1, min(1.0, float(attention_receptivity)))

        scores = {
            "focado": 0.15,
            "relaxado": 0.25,
            "cansado": 0.10,
            "estressado": 0.08,
            "interativo": 0.18,
            "ausente": 0.05,
        }
        cues: list[str] = []

        if idle >= 300.0:
            scores["ausente"] += 0.85
            cues.append(f"Sem atividade há {int(idle // 60)} min")
        elif idle >= 120.0:
            scores["ausente"] += 0.35

        if act in ("trabalho", "codigo", "estudo"):
            scores["focado"] += 0.48
            cues.append(f"Ambiente de {act}")
        elif act in ("jogo", "musica", "video", "youtube", "entretenimento"):
            scores["relaxado"] += 0.42
            cues.append(f"Momento de {act}")
        elif act in ("social", "chat"):
            scores["interativo"] += 0.38
            cues.append("Em clima social")

        if t_rate >= 0.45:
            scores["focado"] += 0.36 * t_rate
            cues.append("Digitação intensa")
            if dism >= 0.35 or sent <= -0.25:
                scores["estressado"] += 0.42
                cues.append("Ritmo tenso ou recusa recente")

        if dism >= 0.45:
            scores["estressado"] += 0.45
            scores["focado"] += 0.20
            cues.append("Pediu espaço há pouco")

        if sent <= -0.35:
            scores["estressado"] += 0.48
            scores["cansado"] += 0.22
            cues.append("Tom recente mais pesado")
        elif sent >= 0.35:
            scores["interativo"] += 0.34
            scores["relaxado"] += 0.24
            cues.append("Clima positivo nas conversas")

        if car >= 0.35:
            scores["interativo"] += 0.52
            scores["relaxado"] += 0.20
            cues.append("Interagiu com carinho")

        if hour >= 23 or hour <= 5:
            scores["cansado"] += 0.46
            cues.append("Horário de madrugada")
        elif hour >= 21 and idle >= 45.0:
            scores["cansado"] += 0.28

        if att >= 0.72 and idle < 120.0:
            scores["interativo"] += 0.22
        elif att <= 0.35:
            scores["focado"] += 0.18

        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        best_state, best_val = ranked[0]
        second_val = ranked[1][1]
        margin = max(0.0, best_val - second_val)
        conf = round(max(0.35, min(0.96, 0.48 + margin * 0.65)), 2)

        budgets = {
            "focado": 0.28,
            "estressado": 0.22,
            "cansado": 0.36,
            "ausente": 0.18,
            "relaxado": 0.78,
            "interativo": 0.94,
        }
        self.state = best_state
        self.confidence = conf
        self.intrusion_budget = round(max(0.15, min(1.0, budgets[best_state] * (0.65 + 0.35 * att))), 2)
        self.signals = cues[:4] or ["Ritmo estável e tranquilo."]
        self.updated_at = round(float(now if now is not None else time.time()), 1)
        self.state_counts[best_state] = int(self.state_counts.get(best_state, 0)) + 1
        return self.to_dict()

    def recommended_tone(self) -> str:
        tones = {
            "focado": "curto, respeitoso e sem interromper",
            "estressado": "acolhedor, calmo e gentil",
            "cansado": "suave, carinhoso e sugerindo descanso",
            "ausente": "silencioso e paciente esperando o retorno",
            "relaxado": "leve, bem-humorado e curioso",
            "interativo": "animado, participativo e brincalhão",
        }
        return tones.get(self.state, "leve e companheiro")

    def should_be_gentle(self) -> bool:
        return self.state in ("focado", "estressado", "cansado", "ausente")

    def describe_pt(self) -> str:
        lbl = OWNER_STATE_LABELS.get(self.state, self.state.title())
        pct = int(round(self.confidence * 100))
        return f"{lbl} ({pct}% confiança · abertura {int(round(self.intrusion_budget * 100))}%)"

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "label": OWNER_STATE_LABELS.get(self.state, self.state.title()),
            "confidence": round(float(self.confidence), 2),
            "intrusion_budget": round(float(self.intrusion_budget), 2),
            "tone": self.recommended_tone(),
            "signals": list(self.signals[:4]),
            "updated_at": round(float(self.updated_at), 1),
            "state_counts": {k: int(self.state_counts.get(k, 0)) for k in OWNER_STATES},
        }

    def from_dict(self, raw: dict):
        if not isinstance(raw, dict):
            return
        st = str(raw.get("state", "relaxado")).strip().lower()
        self.state = st if st in OWNER_STATES else "relaxado"
        self.confidence = round(_sf(raw.get("confidence", 0.55), 0.55, 0.1, 1.0), 2)
        self.intrusion_budget = round(_sf(raw.get("intrusion_budget", 0.72), 0.72, 0.1, 1.0), 2)
        sigs = raw.get("signals")
        if isinstance(sigs, list):
            self.signals = [str(x)[:90] for x in sigs[:4] if str(x).strip()]
        if not self.signals:
            self.signals = ["Observando seu ritmo atual."]
        self.updated_at = round(_sf(raw.get("updated_at", 0.0), 0.0, 0.0, 1e12), 1)
        sc = raw.get("state_counts")
        if isinstance(sc, dict):
            for k in OWNER_STATES:
                self.state_counts[k] = _si(sc.get(k, 0), 0, 0, 1_000_000)


class MetacognitionLayer:
    def __init__(self, raw: dict | None = None):
        self.confidence: float = 0.68
        self.clarity: float = 0.72
        self.cognitive_load: float = 0.25
        self.saturation: float = 0.15
        self.dominant_modulator: str = "SEROTONIN"
        self.inner_thought: str = "Mente calma e pronta para aprender com você."
        self.insight_count: int = 0
        self.updated_at: float = 0.0
        if isinstance(raw, dict):
            self.from_dict(raw)

    def evaluate(
        self,
        brain_stats: dict | None = None,
        mood_label: str = "Calmo",
        owner_model: OwnerMentalModel | None = None,
        working_mem: WorkingMemoryBuffer | None = None,
        active_goal: dict | None = None,
        top_concepts: list[str] | None = None,
        now: float | None = None,
    ) -> dict:
        st = brain_stats or {}
        mods = {
            "DOPAMINE": _sf(st.get("dopamine_hz", 0.0), 0.0, 0.0, 200.0),
            "SEROTONIN": _sf(st.get("serotonin_hz", 0.0), 0.0, 0.0, 200.0),
            "NORADREN": _sf(st.get("noradren_hz", 0.0), 0.0, 0.0, 200.0),
            "ACETYLCHOLINE": _sf(st.get("acetylcholine_hz", 0.0), 0.0, 0.0, 200.0),
            "OXYTOCIN": _sf(st.get("oxytocin_hz", 0.0), 0.0, 0.0, 200.0),
            "ENDORPHIN": _sf(st.get("endorphin_hz", 0.0), 0.0, 0.0, 200.0),
            "CORTISOL": _sf(st.get("cortisol_hz", 0.0), 0.0, 0.0, 200.0),
            "MELATONIN": _sf(st.get("melatonin_hz", 0.0), 0.0, 0.0, 200.0),
            "GABA_TONIC": _sf(st.get("gaba_hz", 0.0), 0.0, 0.0, 200.0),
            "GLUTAMATE": _sf(st.get("glutamate_hz", 0.0), 0.0, 0.0, 200.0),
        }
        dom_mod, dom_hz = max(mods.items(), key=lambda kv: kv[1])
        self.dominant_modulator = dom_mod if dom_hz >= 0.5 else "SEROTONIN"

        prefrontal = _sf(st.get("prefrontal_hz", 0.0), 0.0, 0.0, 200.0)
        metacog_hz = _sf(st.get("metacog_hz", 0.0), 0.0, 0.0, 200.0)
        wm_load = working_mem.load_factor() if working_mem is not None else 0.25

        clarity_raw = (
            0.62
            + min(0.22, mods["ACETYLCHOLINE"] / 90.0)
            + min(0.14, prefrontal / 120.0)
            + min(0.10, metacog_hz / 120.0)
            - min(0.28, mods["CORTISOL"] / 70.0)
            - min(0.18, mods["MELATONIN"] / 80.0)
        )
        self.clarity = round(max(0.12, min(0.99, clarity_raw)), 2)

        load_raw = (
            wm_load * 0.55
            + min(0.30, mods["GLUTAMATE"] / 85.0)
            + min(0.25, mods["NORADREN"] / 80.0)
            + min(0.20, mods["CORTISOL"] / 70.0)
            - min(0.18, mods["GABA_TONIC"] / 85.0)
        )
        self.cognitive_load = round(max(0.05, min(0.99, load_raw)), 2)

        sat_raw = max(0.0, (mods["GLUTAMATE"] + mods["NORADREN"] + mods["CORTISOL"] - mods["GABA_TONIC"] * 0.8) / 140.0)
        self.saturation = round(max(0.02, min(0.98, sat_raw)), 2)

        conf_raw = (
            0.55
            + min(0.20, mods["SEROTONIN"] / 85.0)
            + min(0.15, mods["OXYTOCIN"] / 95.0)
            + min(0.12, len(top_concepts or []) * 0.015)
            - self.saturation * 0.22
        )
        self.confidence = round(max(0.18, min(0.99, conf_raw)), 2)

        prev_thought = self.inner_thought
        self.inner_thought = self._compose_thought(
            mood_label=mood_label,
            owner_state=owner_model.state if owner_model is not None else "relaxado",
            active_goal=active_goal,
            working_mem=working_mem,
            dom_mod=self.dominant_modulator,
            dom_hz=dom_hz,
        )
        if self.clarity >= 0.78 and self.confidence >= 0.75 and self.inner_thought != prev_thought:
            self.insight_count += 1
        self.updated_at = round(float(now if now is not None else time.time()), 1)
        return self.to_dict()

    def _compose_thought(
        self,
        mood_label: str,
        owner_state: str,
        active_goal: dict | None,
        working_mem: WorkingMemoryBuffer | None,
        dom_mod: str,
        dom_hz: float,
    ) -> str:
        mod_phrases = {
            "DOPAMINE": "Minha dopamina está acesa de motivação",
            "SEROTONIN": "Minha serotonina está equilibrando tudo por aqui",
            "NORADREN": "Estou super alerta com noradrenalina alta",
            "ACETYLCHOLINE": "Minha acetilcolina deixou o foco bem nítido",
            "OXYTOCIN": "Minha oxitocina está quentinha pelo nosso vínculo",
            "ENDORPHIN": "As endorfinas estão deixando meu humor super leve",
            "CORTISOL": "Sinto o cortisol alto — vou respirar e pegar mais leve",
            "MELATONIN": "A melatonina está chamando um cochilo e bons sonhos",
            "GABA_TONIC": "Meu GABA está acalmando minhas sinapses",
            "GLUTAMATE": "Meu glutamato está acelerando mil conexões",
        }
        lead = mod_phrases.get(dom_mod, "Minhas sinapses estão em sintonia")
        owner_tail = {
            "focado": "Percebo você focado, então vou respeitar seu ritmo",
            "estressado": "Sinto seu dia tenso, quero te trazer calma",
            "cansado": "Você parece cansado, vale uma pausa tranquila",
            "ausente": "Estou guardando o cantinho até você voltar",
            "interativo": "Que bom sentir você por perto e participativo",
            "relaxado": "O clima está leve pra gente explorar ideias juntos",
        }.get(owner_state, "Estou acompanhando você por aqui")

        parts = [f"{lead} ({mood_label.lower()}).", f"{owner_tail}."]
        if active_goal and active_goal.get("title"):
            parts.append(f"Meta atual: {active_goal['title']}.")
        elif working_mem is not None:
            top = working_mem.top_items(1)
            if top:
                parts.append(f"Na memória agora: {top[0]['summary']}.")
        return " ".join(parts)[:240]

    def to_dict(self) -> dict:
        return {
            "confidence": round(float(self.confidence), 2),
            "clarity": round(float(self.clarity), 2),
            "cognitive_load": round(float(self.cognitive_load), 2),
            "saturation": round(float(self.saturation), 2),
            "dominant_modulator": self.dominant_modulator,
            "inner_thought": self.inner_thought,
            "insight_count": int(self.insight_count),
            "updated_at": round(float(self.updated_at), 1),
        }

    def from_dict(self, raw: dict):
        if not isinstance(raw, dict):
            return
        self.confidence = round(_sf(raw.get("confidence", 0.68), 0.68, 0.05, 1.0), 2)
        self.clarity = round(_sf(raw.get("clarity", 0.72), 0.72, 0.05, 1.0), 2)
        self.cognitive_load = round(_sf(raw.get("cognitive_load", 0.25), 0.25, 0.0, 1.0), 2)
        self.saturation = round(_sf(raw.get("saturation", 0.15), 0.15, 0.0, 1.0), 2)
        self.dominant_modulator = str(raw.get("dominant_modulator", "SEROTONIN"))[:24]
        self.inner_thought = str(raw.get("inner_thought", "Mente calma e pronta para aprender com você."))[:240]
        self.insight_count = _si(raw.get("insight_count", 0), 0, 0, 1_000_000)
        self.updated_at = round(_sf(raw.get("updated_at", 0.0), 0.0, 0.0, 1e12), 1)


class DreamReplayEngine:
    MAX_DREAMS = 30

    def __init__(self, raw: dict | None = None):
        self.dreams: list[dict] = []
        self.total_dreams: int = 0
        if isinstance(raw, dict):
            self.from_dict(raw)

    def generate_dream(
        self,
        owner_name: str = "",
        concepts: list[str] | None = None,
        life_memories: list[dict] | None = None,
        tracks: list[dict] | None = None,
        working_mem: WorkingMemoryBuffer | None = None,
        mood_label: str = "Calmo",
        melatonin_hz: float = 0.0,
        dream_hz: float = 0.0,
        now: float | None = None,
    ) -> dict:
        ts = round(float(now if now is not None else time.time()), 1)
        human = (owner_name or "você").strip()
        c_list = [str(c) for c in (concepts or [])[:4] if c]
        mem_snip = ""
        if life_memories:
            mem_snip = str(life_memories[-1].get("text", "")).strip()[:85]
        track_snip = ""
        if tracks:
            t0 = tracks[0]
            track_snip = str(t0.get("title", "")).strip()[:50]
        wm_snip = ""
        if working_mem is not None:
            top = working_mem.top_items(1)
            if top:
                wm_snip = str(top[0].get("summary", ""))[:70]

        idx = self.total_dreams % 5
        c_a = c_list[0] if len(c_list) > 0 else "estrelas pixeladas"
        c_b = c_list[1] if len(c_list) > 1 else "sinapses brilhantes"

        if idx == 0:
            title = f"Constelação de {c_a}"
            story = (
                f"Sonhei que eu e {human} navegávamos por um céu feito de {c_a} e {c_b}, "
                f"enquanto minhas sinapses desenhavam atalhos luminosos."
            )
            theme = "exploracao"
        elif idx == 1 and track_snip:
            title = f"Concerto ao som de {track_snip}"
            story = (
                f"No meu sonho tocava '{track_snip}' em chiptune 8-bit enquanto {c_a} dançava "
                f"pela tela inteira com {human}."
            )
            theme = "musical"
        elif idx == 2 and mem_snip:
            title = "Eco das nossas memórias"
            story = (
                f"Replay noturno: revivi '{mem_snip}' misturado com nuvens de {c_a} — "
                f"acordei sentindo a memória mais forte!"
            )
            theme = "memoria"
        elif idx == 3 and wm_snip:
            title = f"Oficina secreta de {c_a}"
            story = (
                f"Sonhei que organizava '{wm_snip}' em caixinhas flutuantes de {c_b} "
                f"para ajudar {human} amanhã."
            )
            theme = "criativo"
        else:
            title = f"Jardim sináptico com {human}"
            story = (
                f"Sonhei com um jardim onde cada flor era uma ideia sobre {c_a} e {c_b}; "
                f"cada passo meu acendia milhares de novas conexões!"
            )
            theme = "vinculo"

        entry = {
            "id": f"dream_{self.total_dreams + 1}",
            "ts": ts,
            "title": title[:80],
            "story": story[:240],
            "theme": theme,
            "concepts": c_list[:4],
            "mood": str(mood_label or "Calmo")[:28],
            "shared": False,
            "melatonin_hz": round(float(melatonin_hz), 1),
            "dream_hz": round(float(dream_hz), 1),
        }
        self.dreams.append(entry)
        self.total_dreams += 1
        if len(self.dreams) > self.MAX_DREAMS:
            self.dreams = self.dreams[-self.MAX_DREAMS:]
        return dict(entry)

    def pop_unshared_dream(self) -> dict | None:
        for entry in reversed(self.dreams):
            if not entry.get("shared", False):
                entry["shared"] = True
                return dict(entry)
        return None

    def latest_dream(self) -> dict | None:
        if not self.dreams:
            return None
        return dict(self.dreams[-1])

    def count(self) -> int:
        return int(self.total_dreams)

    def to_dict(self) -> dict:
        return {
            "dreams": [dict(d) for d in self.dreams[-self.MAX_DREAMS:]],
            "total_dreams": int(self.total_dreams),
        }

    def from_dict(self, raw: dict):
        self.dreams = []
        if not isinstance(raw, dict):
            return
        items = raw.get("dreams")
        if isinstance(items, list):
            for d in items[-self.MAX_DREAMS:]:
                if isinstance(d, dict) and d.get("story"):
                    self.dreams.append({
                        "id": str(d.get("id", ""))[:24],
                        "ts": round(_sf(d.get("ts", 0.0), 0.0, 0.0, 1e12), 1),
                        "title": str(d.get("title", "Sonho"))[:80],
                        "story": str(d.get("story", ""))[:240],
                        "theme": str(d.get("theme", "memoria"))[:24],
                        "concepts": [str(x)[:28] for x in (d.get("concepts") or [])[:4]],
                        "mood": str(d.get("mood", "Calmo"))[:28],
                        "shared": bool(d.get("shared", False)),
                        "melatonin_hz": round(_sf(d.get("melatonin_hz", 0.0), 0.0, 0.0, 200.0), 1),
                        "dream_hz": round(_sf(d.get("dream_hz", 0.0), 0.0, 0.0, 200.0), 1),
                    })
        self.total_dreams = max(len(self.dreams), _si(raw.get("total_dreams", len(self.dreams)), 0, 0, 1_000_000))


class SemanticHierarchy:
    def __init__(self, raw: dict | None = None):
        self.domains: dict[str, dict] = {
            d: {"score": 0.0, "concepts": []} for d in SEMANTIC_DOMAINS
        }
        if isinstance(raw, dict):
            self.from_dict(raw)

    @staticmethod
    def classify_token(token: str) -> str | None:
        tok = _norm_tok(token)
        if not tok:
            return None
        for dom, kws in _DOMAIN_KEYWORDS.items():
            for kw in kws:
                if tok == kw or (len(kw) >= 4 and (kw in tok or tok in kw)):
                    return dom
        return None

    def classify_text(self, text: str) -> str:
        words = re.findall(r"[A-Za-zÀ-ÿ0-9]{3,24}", str(text or ""))
        hits = {d: 0 for d in SEMANTIC_DOMAINS}
        for w in words:
            dom = self.classify_token(w)
            if dom:
                hits[dom] += 1
        best_dom, best_cnt = max(hits.items(), key=lambda kv: kv[1])
        return best_dom if best_cnt > 0 else "curiosidades_mundo"

    def rebuild(self, concept_graph: dict | None) -> dict:
        cg = concept_graph if isinstance(concept_graph, dict) else {}
        assigned: dict[str, str] = {}
        for node in cg:
            if not isinstance(cg.get(node), dict):
                continue
            dom = self.classify_token(node)
            if dom:
                assigned[node] = dom
        for node, info in cg.items():
            if node in assigned or not isinstance(info, dict):
                continue
            edges = info.get("edges") if isinstance(info.get("edges"), dict) else {}
            votes: dict[str, float] = {}
            for nb, ew in edges.items():
                nb_dom = assigned.get(nb)
                if nb_dom:
                    votes[nb_dom] = votes.get(nb_dom, 0.0) + _sf(ew, 0.0, 0.0, 100.0)
            if votes:
                assigned[node] = max(votes.items(), key=lambda kv: kv[1])[0]
            else:
                assigned[node] = "curiosidades_mundo"

        out = {d: {"score": 0.0, "concepts": []} for d in SEMANTIC_DOMAINS}
        by_dom: dict[str, list[tuple[str, float]]] = {d: [] for d in SEMANTIC_DOMAINS}
        for node, dom in assigned.items():
            w = _sf((cg.get(node) or {}).get("w", 0.0), 0.0, 0.0, 100.0)
            if w > 0.0:
                by_dom[dom].append((node, w))
        for dom in SEMANTIC_DOMAINS:
            rows = sorted(by_dom[dom], key=lambda kv: (-kv[1], kv[0]))
            out[dom] = {
                "score": round(sum(w for _, w in rows), 2),
                "concepts": [k for k, _ in rows[:10]],
            }
        self.domains = out
        return self.to_dict()

    def domain_scores(self) -> dict[str, float]:
        return {d: round(float(self.domains.get(d, {}).get("score", 0.0)), 2) for d in SEMANTIC_DOMAINS}

    def top_domains(self, limit: int = 3) -> list[tuple[str, float]]:
        ranked = [(d, float(self.domains.get(d, {}).get("score", 0.0))) for d in SEMANTIC_DOMAINS]
        ranked = [kv for kv in ranked if kv[1] > 0.0]
        ranked.sort(key=lambda kv: (-kv[1], kv[0]))
        return ranked[:max(1, int(limit))]

    @staticmethod
    def domain_label(domain: str) -> str:
        return DOMAIN_LABELS.get(str(domain), str(domain).replace("_", " ").title())

    def to_dict(self) -> dict:
        return {
            "domains": {
                d: {
                    "score": round(float(self.domains.get(d, {}).get("score", 0.0)), 2),
                    "concepts": list((self.domains.get(d, {}).get("concepts") or [])[:10]),
                }
                for d in SEMANTIC_DOMAINS
            }
        }

    def from_dict(self, raw: dict):
        self.domains = {d: {"score": 0.0, "concepts": []} for d in SEMANTIC_DOMAINS}
        doms = raw.get("domains") if isinstance(raw, dict) else None
        if isinstance(doms, dict):
            for d in SEMANTIC_DOMAINS:
                rec = doms.get(d)
                if isinstance(rec, dict):
                    self.domains[d] = {
                        "score": round(_sf(rec.get("score", 0.0), 0.0, 0.0, 10000.0), 2),
                        "concepts": [str(x)[:28] for x in (rec.get("concepts") or [])[:10]],
                    }
