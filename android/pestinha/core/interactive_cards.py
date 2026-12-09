from __future__ import annotations

import random
import time

CARD_KINDS = ("poll", "quiz", "rps", "mystery_box", "checkin", "quick_reply", "free_story", "truth_or_dare", "debate")

_PREF_POLLS = [
    {
        "question": "Qual combustível salva o seu dia{name_tag}?",
        "topic": "bebida",
        "fact_key": "bebida_favorita",
        "options": [
            {"id": "cafe", "label": "Café ☕"},
            {"id": "agua", "label": "Água 💧"},
            {"id": "cha", "label": "Chá 🍵"},
            {"id": "energetico", "label": "Energético ⚡"},
        ],
    },
    {
        "question": "Qual assunto você curte mais ver por aqui{name_tag}?",
        "topic": "interesses",
        "fact_key": "assunto_favorito",
        "options": [
            {"id": "tecnologia", "label": "Tecnologia 💻"},
            {"id": "games", "label": "Games 🎮"},
            {"id": "ciencia", "label": "Ciência 🔬"},
            {"id": "musica", "label": "Música 🎵"},
        ],
    },
    {
        "question": "Como está sendo seu dia até agora{name_tag}?",
        "topic": "humor_dia",
        "fact_key": "clima_dia",
        "options": [
            {"id": "otimo", "label": "Ótimo! 😄"},
            {"id": "corrido", "label": "Corrido 😅"},
            {"id": "cansado", "label": "Cansado 😴"},
        ],
    },
    {
        "question": "Qual vibe combina mais com agora{name_tag}?",
        "topic": "vibe",
        "fact_key": "vibe_atual",
        "options": [
            {"id": "foco", "label": "Foco total 🎯"},
            {"id": "zueira", "label": "Zueira leve 😜"},
            {"id": "relax", "label": "De boa 🌿"},
        ],
    },
]

_QUIZ_BANK = [
    {
        "question": "Mini-Quiz relâmpago{name_tag}! Quantos bits tem 1 byte?",
        "correct": "8",
        "topic": "tecnologia",
        "options": [
            {"id": "4", "label": "4 bits"},
            {"id": "8", "label": "8 bits"},
            {"id": "16", "label": "16 bits"},
        ],
    },
    {
        "question": "Mini-Quiz{name_tag}! Qual planeta é o Planeta Vermelho?",
        "correct": "marte",
        "topic": "ciencia",
        "options": [
            {"id": "venus", "label": "Vênus"},
            {"id": "marte", "label": "Marte"},
            {"id": "jupiter", "label": "Júpiter"},
        ],
    },
    {
        "question": "Mini-Quiz{name_tag}! Em Python, qual palavra cria uma função?",
        "correct": "def",
        "topic": "programacao",
        "options": [
            {"id": "func", "label": "func"},
            {"id": "def", "label": "def"},
            {"id": "fn", "label": "fn"},
        ],
    },
    {
        "question": "Mini-Quiz{name_tag}! Qual animal dorme até 20 horas por dia?",
        "correct": "coala",
        "topic": "ciencia",
        "options": [
            {"id": "coala", "label": "Coala"},
            {"id": "golfinho", "label": "Golfinho"},
            {"id": "coruja", "label": "Coruja"},
        ],
    },
    {
        "question": "Mini-Quiz{name_tag}! Qual tecla costuma atualizar uma página?",
        "correct": "f5",
        "topic": "tecnologia",
        "options": [
            {"id": "f2", "label": "F2"},
            {"id": "f5", "label": "F5"},
            {"id": "f9", "label": "F9"},
        ],
    },
]

_ACC_FRIENDLY = {
    "oculos": "Óculos 👓",
    "fone_gamer": "Fone Gamer 🎧",
    "coroa": "Coroa 👑",
    "capa": "Capa 🦸",
    "chapeu_mago": "Chapéu Mago 🧙",
    "oculos_escuros": "Óculos Escuros 🕶️",
    "aura_neon": "Aura Neon ✨",
    "gravata": "Gravata 👔",
    "elmo_viking": "Elmo Viking 🪖",
    "laco": "Laço 🎀",
    "asas": "Asas 🪽",
    "halo_sinaptico": "Halo Sináptico ✨",
    "oculos_neural": "Óculos Neural 🥽",
}


def build_freeform_card(
    title: str,
    question: str,
    options: list[dict | str],
    *,
    kind: str = "free_story",
    topic: str = "livre",
    reactions: dict[str, str] | None = None,
    duration: float = 24.0,
) -> dict | None:
    q = str(question or "").strip()[:180]
    norm_opts: list[dict] = []
    for idx, raw in enumerate(list(options or [])[:4]):
        if isinstance(raw, dict):
            oid = str(raw.get("id") or f"opt_{idx}")[:24]
            lbl = str(raw.get("label") or oid).strip()[:44]
            reply = str(raw.get("reply") or "").strip()[:160]
        else:
            oid = f"opt_{idx}"
            lbl = str(raw or "").strip()[:44]
            reply = ""
        if lbl:
            entry = {"id": oid, "label": lbl}
            if reply:
                entry["reply"] = reply
            norm_opts.append(entry)
    if not q or len(norm_opts) < 2:
        return None
    k = str(kind or "free_story")
    if k not in CARD_KINDS:
        k = "free_story"
    return {
        "id": f"free_{int(time.time() * 1000)}",
        "kind": k,
        "subtype": "freeform",
        "title": str(title or "Invenção do Pet").strip()[:48],
        "question": q,
        "topic": str(topic or "livre")[:32],
        "options": norm_opts,
        "reactions": dict(reactions or {}),
        "duration": max(8.0, min(35.0, float(duration))),
    }


def build_custom_poll(question: str, options: list[str], *, owner_name: str = "") -> dict | None:
    q = str(question or "").strip()[:140]
    clean_opts = [str(o or "").strip()[:36] for o in (options or []) if str(o or "").strip()]
    if not q or len(clean_opts) < 2:
        return None
    return {
        "id": f"custom_{int(time.time() * 1000)}",
        "kind": "poll",
        "subtype": "custom",
        "title": "Enquete",
        "question": q,
        "topic": "enquete",
        "options": [{"id": f"opt_{i}", "label": lbl} for i, lbl in enumerate(clean_opts[:4])],
        "duration": 22.0,
    }


def generate_interactive_card(
    *,
    kind: str | None = None,
    owner_name: str = "",
    unlocked_accessories: list[str] | tuple[str, ...] = (),
    owned_themes: list[str] | tuple[str, ...] = (),
    recent_news_topic: str = "",
    cognitive=None,
    rng=None,
) -> dict:
    r = rng or random
    name_tag = f", {owner_name}" if owner_name else ""
    chosen_kind = kind if kind in CARD_KINDS else None
    if chosen_kind is None:
        if cognitive is not None and hasattr(cognitive, "choose_contextual"):
            chosen_kind = cognitive.choose_contextual("card_kind", CARD_KINDS)
        else:
            chosen_kind = r.choice(CARD_KINDS)

    cid = f"{chosen_kind}_{int(time.time() * 1000)}"

    if chosen_kind == "poll":
        roll = r.random()
        acc_pool = [a for a in unlocked_accessories if a in _ACC_FRIENDLY]
        if not recent_news_topic and cognitive is not None and hasattr(cognitive, "semantic_hierarchy"):
            doms = cognitive.semantic_hierarchy.top_domains(1)
            if doms:
                recent_news_topic = cognitive.semantic_hierarchy.domain_label(doms[0][0])
        if recent_news_topic and roll < 0.25:
            return {
                "id": cid,
                "kind": "poll",
                "subtype": "news_topic",
                "title": "Enquete de Notícias",
                "question": f"Quer que eu acompanhe mais notícias de {recent_news_topic}{name_tag}?",
                "topic": recent_news_topic,
                "options": [
                    {"id": "more", "label": "Sim, adoro! 👍"},
                    {"id": "less", "label": "Nem tanto 👎"},
                ],
                "duration": 18.0,
            }
        if len(acc_pool) >= 2 and roll < 0.52:
            picks = r.sample(acc_pool, min(3, len(acc_pool)))
            return {
                "id": cid,
                "kind": "poll",
                "subtype": "wardrobe",
                "title": "Enquete de Estilo",
                "question": f"Qual acessório eu visto agora{name_tag}?",
                "topic": "estilo",
                "options": [{"id": f"acc:{a}", "label": _ACC_FRIENDLY[a]} for a in picks],
                "duration": 20.0,
            }
        if roll < 0.74:
            return {
                "id": cid,
                "kind": "poll",
                "subtype": "activity",
                "title": "Enquete ao Vivo",
                "question": f"Tô animado{name_tag}! O que a gente faz agora?",
                "topic": "brincadeira",
                "options": [
                    {"id": "act:jetpack_fly", "label": "Voar Jetpack 🚀"},
                    {"id": "act:take_ball", "label": "Bolinha 🎾"},
                    {"id": "act:celebrate", "label": "Backflip 360° 🎉"},
                    {"id": "act:relax", "label": "Ficar de boa 😌"},
                ],
                "duration": 20.0,
            }
        if len(owned_themes) >= 2 and roll < 0.82:
            t_picks = r.sample(list(owned_themes), min(3, len(owned_themes)))
            return {
                "id": cid,
                "kind": "poll",
                "subtype": "theme",
                "title": "Enquete do Notebook",
                "question": f"Qual tema eu boto no meu Notebook PetOS{name_tag}?",
                "topic": "estilo",
                "options": [{"id": f"theme:{t}", "label": t.capitalize()} for t in t_picks],
                "duration": 18.0,
            }
        tmpl = r.choice(_PREF_POLLS)
        return {
            "id": cid,
            "kind": "poll",
            "subtype": "preference",
            "title": "Enquete Rápida",
            "question": tmpl["question"].format(name_tag=name_tag),
            "topic": tmpl["topic"],
            "fact_key": tmpl["fact_key"],
            "options": [dict(o) for o in tmpl["options"]],
            "duration": 20.0,
        }

    if chosen_kind == "quiz":
        q = r.choice(_QUIZ_BANK)
        return {
            "id": cid,
            "kind": "quiz",
            "title": "Mini-Quiz (+10 moedas)",
            "question": q["question"].format(name_tag=name_tag),
            "correct": q["correct"],
            "topic": q["topic"],
            "options": [dict(o) for o in q["options"]],
            "duration": 20.0,
        }

    if chosen_kind == "rps":
        return {
            "id": cid,
            "kind": "rps",
            "title": "Jokenpô Instantâneo",
            "question": f"Desafio relâmpago{name_tag}! Pedra, Papel ou Tesoura?",
            "topic": "jogo",
            "options": [
                {"id": "pedra", "label": "Pedra ✊"},
                {"id": "papel", "label": "Papel ✋"},
                {"id": "tesoura", "label": "Tesoura ✌️"},
            ],
            "duration": 18.0,
        }

    if chosen_kind == "mystery_box":
        prizes = ["coins", "backflip", "confetti"]
        r.shuffle(prizes)
        return {
            "id": cid,
            "kind": "mystery_box",
            "title": "Caixinha Misteriosa",
            "question": f"Escolhe uma caixa surpresa{name_tag}!",
            "topic": "surpresa",
            "prizes": prizes,
            "options": [
                {"id": "box_0", "label": "Caixa 1 🎁"},
                {"id": "box_1", "label": "Caixa 2 🎁"},
                {"id": "box_2", "label": "Caixa 3 🎁"},
            ],
            "duration": 18.0,
        }

    if chosen_kind == "checkin":
        return {
            "id": cid,
            "kind": "checkin",
            "title": "Check-in Rápido",
            "question": f"Ei{name_tag}, já bebeu um copo d'água ou alongou agora?",
            "topic": "saude",
            "options": [
                {"id": "water_done", "label": "Já bebi! 💧"},
                {"id": "stretch_done", "label": "Alonguei! 🙆"},
                {"id": "later", "label": "Daqui a pouco ⏳"},
            ],
            "duration": 18.0,
        }

    return {
        "id": cid,
        "kind": "quick_reply",
        "title": "Oi rapidinho!",
        "question": f"Passando pra saber se tá tudo bem aí{name_tag}!",
        "topic": "conversa",
        "options": [
            {"id": "love", "label": "Valeu! ❤️"},
            {"id": "haha", "label": "Haha 😂"},
            {"id": "chat", "label": "Abrir Chat 💬"},
            {"id": "busy", "label": "Agora não 🤫"},
        ],
        "duration": 16.0,
    }


def resolve_card_choice(card: dict, option_id: str, *, cognitive=None, owner_name: str = "", rng=None) -> dict:
    r = rng or random
    kind = str(card.get("kind", "poll"))
    opt_id = str(option_id or "")
    opts = card.get("options") or []
    opt_label = next((o["label"] for o in opts if o.get("id") == opt_id), opt_id)
    name_tag = f", {owner_name}" if owner_name else ""
    question = str(card.get("question", ""))
    topic = str(card.get("topic", ""))

    res = {
        "ok": True,
        "kind": kind,
        "choice_id": opt_id,
        "choice_label": opt_label,
        "reply": f"Anotado{name_tag}! Gostei da sua escolha!",
        "action": "anim:joy_bounce",
        "coins": 5,
        "xp_event": "poll_answered",
        "reward": 0.6,
        "quiet_mode": False,
    }

    if kind == "poll":
        subtype = str(card.get("subtype", "preference"))
        if subtype == "wardrobe" and opt_id.startswith("acc:"):
            acc = opt_id.split(":", 1)[1]
            res["action"] = f"equip_accessory:{acc}"
            res["reply"] = f"Vestindo {opt_label} agora mesmo{name_tag}!"
        elif subtype == "theme" and opt_id.startswith("theme:"):
            th = opt_id.split(":", 1)[1]
            res["action"] = f"notebook_theme:{th}"
            res["reply"] = f"Tema {opt_label} aplicado no meu Notebook PetOS!"
        elif subtype == "activity" and opt_id.startswith("act:"):
            act_code = opt_id.split(":", 1)[1]
            if act_code == "jetpack_fly":
                res["action"] = "jetpack_fly"
                res["reply"] = f"Decolando de Jetpack{name_tag}!"
            elif act_code == "take_ball":
                res["action"] = "take:ball"
                res["reply"] = "Bolinha na área! Bora jogar!"
            elif act_code == "celebrate":
                res["action"] = "anim:celebrate"
                res["reply"] = "Olha o backflip 360° perfeito!"
            else:
                res["action"] = "anim:stretch_yawn"
                res["reply"] = f"Combinado{name_tag}, vou ficar bem tranquilinho por aqui."
        elif subtype == "news_topic":
            if opt_id == "more":
                res["reply"] = f"Fechado{name_tag}! Vou ficar de olho em mais notícias sobre {topic}!"
                res["reward"] = 0.85
                if cognitive is not None and hasattr(cognitive, "learn_concepts_from_text"):
                    cognitive.learn_concepts_from_text(topic, weight=2.0)
            else:
                res["reply"] = f"Beleza{name_tag}, vou diminuir notícias de {topic}."
                res["action"] = "anim:wave_hello"
                res["reward"] = 0.15
                if cognitive is not None and hasattr(cognitive, "learn_concepts_from_text"):
                    cognitive.learn_concepts_from_text(topic, weight=-1.5)
        elif subtype == "preference":
            fk = str(card.get("fact_key", ""))
            if fk and cognitive is not None and hasattr(cognitive, "remember_fact"):
                cognitive.remember_fact(fk, opt_label)
            if opt_id == "cansado":
                res["reply"] = f"Puxa{name_tag}, descansa um pouco! Vou ficar bem calminho aqui com você."
                res["action"] = "anim:purr_glow"
                res["quiet_mode"] = True
            elif opt_id == "otimo":
                res["reply"] = f"Aí sim{name_tag}! Bora comemorar esse dia bom!"
                res["action"] = "anim:celebrate"
            else:
                res["reply"] = f"Boa escolha{name_tag}! Vou lembrar que você curte {opt_label}!"
        else:
            res["reply"] = f"Voto registrado: {opt_label}!"

    elif kind == "quiz":
        if opt_id == card.get("correct"):
            res["reply"] = f"Acertou em cheio{name_tag}! Mandou muito bem!"
            res["action"] = "anim:celebrate"
            res["coins"] = 0
            res["reward"] = 0.9
        else:
            corr = next((o["label"] for o in opts if o.get("id") == card.get("correct")), card.get("correct", ""))
            res["reply"] = f"Quase{name_tag}! Era {corr} — valeu por jogar!"
            res["action"] = "anim:wiggle_excite"
            res["coins"] = 0
            res["reward"] = 0.45

    elif kind == "rps":
        pet_pick = r.choice(("pedra", "papel", "tesoura"))
        beats = {"pedra": "tesoura", "papel": "pedra", "tesoura": "papel"}
        if opt_id == pet_pick:
            res["reply"] = f"Empate! Eu também joguei {pet_pick}!"
            res["action"] = "anim:wiggle_excite"
        elif beats.get(opt_id) == pet_pick:
            res["reply"] = f"Você venceu{name_tag}! Eu joguei {pet_pick}! Boa!"
            res["action"] = "anim:celebrate"
            res["coins"] = 0
            res["reward"] = 0.85
        else:
            res["reply"] = f"Ganhei dessa vez{name_tag}! {pet_pick.capitalize()} vence {opt_id}! Bora revanche!"
            res["action"] = "anim:joy_bounce"
            res["coins"] = 0

    elif kind == "mystery_box":
        idx = int(opt_id.split("_")[-1]) if "_" in opt_id and opt_id.split("_")[-1].isdigit() else 0
        prizes = card.get("prizes") or ["meme", "backflip", "confetti"]
        prize = prizes[idx % len(prizes)]
        if prize in ("coins", "meme"):
            res["reply"] = f"Caixa surpresa{name_tag}! Destravei inspiração máxima + XP!"
            res["action"] = "anim:celebrate"
            res["coins"] = 0
        elif prize == "backflip":
            res["reply"] = "Caixa acrobática! Toma esse backflip 360°!"
            res["action"] = "anim:celebrate"
            res["coins"] = 0
        else:
            res["reply"] = f"Chuva de confete e alegria pra você{name_tag}!"
            res["action"] = "anim:joy_bounce"
            res["coins"] = 0

    elif kind in ("free_story", "truth_or_dare", "debate"):
        opt_obj = next((o for o in opts if o.get("id") == opt_id), {})
        custom_react = opt_obj.get("reply") or (card.get("reactions") or {}).get(opt_id)
        if custom_react:
            res["reply"] = str(custom_react)
        else:
            res["reply"] = f"Amei sua escolha ('{opt_label}'){name_tag}! Anotei na minha memória!"
        res["action"] = "anim:wiggle_excite"
        res["coins"] = 0
        res["reward"] = 0.85

    elif kind == "checkin":
        if opt_id == "water_done":
            res["reply"] = f"Hidratação em dia{name_tag}! +1 copo no seu registro!"
            res["action"] = "water_done"
            res["coins"] = 6
        elif opt_id == "stretch_done":
            res["reply"] = "Show! Eu vou me espreguiçar junto com você!"
            res["action"] = "anim:stretch_yawn"
            res["coins"] = 6
        else:
            res["reply"] = f"Sem pressão{name_tag}, te lembro mais tarde!"
            res["action"] = "anim:wave_hello"
            res["coins"] = 2
            res["reward"] = 0.2

    elif kind == "quick_reply":
        if opt_id == "love":
            res["reply"] = f"Aww, valeu{name_tag}! Meu coraçãozinho pixelado aqueceu!"
            res["action"] = "anim:purr_glow"
            res["reward"] = 0.9
        elif opt_id == "haha":
            res["reply"] = "Hehe, risada garantida!"
            res["action"] = "anim:wiggle_excite"
            res["reward"] = 0.8
        elif opt_id == "chat":
            res["reply"] = f"Bora papear{name_tag}!"
            res["action"] = "open_chat"
            res["reward"] = 0.9
        else:
            res["reply"] = f"Combinado{name_tag}, fico quietinho aqui!"
            res["action"] = ""
            res["coins"] = 0
            res["reward"] = -0.35
            res["quiet_mode"] = True

    if cognitive is not None:
        if hasattr(cognitive, "record_poll_answer") and not res["quiet_mode"]:
            cognitive.record_poll_answer(kind, question, opt_label, topic_hint=topic)
        elif hasattr(cognitive, "observe_attention") and res["quiet_mode"]:
            cognitive.observe_attention(False, weight=1.5)
        if hasattr(cognitive, "record_contextual_feedback"):
            cognitive.record_contextual_feedback("card_kind", kind, float(res["reward"]))

    return res
