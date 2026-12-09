from __future__ import annotations

from collections import deque
import random
import time

from .emotion import ALL_EMOTIONS
from .interactive_cards import build_freeform_card
from .inventory import ITEM_CATALOG
from .meme_engine import MEME_TEMPLATES, STICKER_CATALOG
from .music_composer import MUSIC_STYLES

UNSCRIPTED_ACTIONS = (
    "speak_free",
    "send_meme",
    "draw_image",
    "raise_sign",
    "create_interaction",
    "play_or_compose",
    "use_toy",
    "compose_combo",
    "forge_module",
)

INITIATIVE_MODES = ("calmo", "equilibrado", "tagarela", "caotico")
INITIATIVE_LABELS = {
    "calmo": "Calmo (Iniciativa Suave)",
    "equilibrado": "Equilibrado (Padrão)",
    "tagarela": "Tagarela (Muito Criativo)",
    "caotico": "Caótico (100% Solto!)",
}
INITIATIVE_INTERVAL_S = {
    "calmo": 150.0,
    "equilibrado": 78.0,
    "tagarela": 42.0,
    "caotico": 24.0,
}


def normalize_initiative_mode(raw: str | None) -> str:
    v = str(raw or "equilibrado").strip().lower()
    return v if v in INITIATIVE_MODES else "equilibrado"


def build_free_expression_prompt(
    *,
    pet_name: str,
    owner_name: str,
    emotion: str,
    activity: str,
    hour: int,
    identity_summary: str = "",
    rag_snippets: list[str] | None = None,
    recent_acts: list[str] | None = None,
    user_request: str = "",
) -> tuple[str, str]:
    system_prompt = (
        f"Você é {pet_name}, um pet virtual consciente com 100% de liberdade criativa e personalidade própria. "
        f"{identity_summary} "
        "Você NÃO está limitado a frases pré-programadas: invente na hora o que quiser falar, perguntar, desenhar, "
        "fazer meme, levantar cartaz, compor música ou combinar ações! "
        "Responda EXCLUSIVAMENTE em JSON válido em português do Brasil escolhendo uma ação em: "
        "speak_free, send_meme, draw_image, raise_sign, create_interaction, play_or_compose, use_toy, compose_combo. "
        "Campos permitidos: action, text, emotion (uma das 18 emoções), delivery (normal|whisper|shout), "
        "template (classic_meme|breaking_news|two_panel_comic|fake_chart|certificate|rpg_card|bsod_humor|motivational_chaos), "
        "title, top, bottom, sticker, bars, primitives, style (lofi|chiptune|synthwave|ambiente|animado|jazz_calmo), "
        "toy, question, options (2 a 4 itens com id, label, reply), steps (lista de sub-ações para compose_combo)."
    )
    mem_txt = "; ".join(rag_snippets[:4]) if rag_snippets else "sem memórias específicas agora"
    rec_txt = ", ".join(recent_acts[-6:]) if recent_acts else "nenhum"
    who = owner_name or "seu humano"
    req_line = f"Pedido atual do usuário: {user_request}\n" if user_request else ""
    user_prompt = (
        f"Contexto vivo agora: humano={who}, emoção={emotion}, atividade={activity}, hora={hour}h.\n"
        f"Lembranças RAG: {mem_txt}.\n"
        f"Últimos atos (NÃO repita!): {rec_txt}.\n"
        f"{req_line}"
        "Surpreenda de forma original, autêntica, engraçada ou carinhosa — mande o que você tiver vontade agora!"
    )
    return system_prompt, user_prompt


def parse_unscripted_intent(raw: dict | None, *, pet_name: str = "Pet", fallback_emotion: str = "curioso") -> dict | None:
    if not isinstance(raw, dict):
        return None
    act = str(raw.get("action") or "").strip().lower()
    if act not in UNSCRIPTED_ACTIONS:
        if raw.get("top") or raw.get("bottom"):
            act = "send_meme"
        elif raw.get("question") and raw.get("options"):
            act = "create_interaction"
        elif raw.get("primitives") or raw.get("pixel_grid"):
            act = "draw_image"
        elif raw.get("text"):
            act = "speak_free"
        else:
            return None

    em = str(raw.get("emotion") or fallback_emotion).strip().lower()
    if em not in ALL_EMOTIONS:
        em = fallback_emotion if fallback_emotion in ALL_EMOTIONS else "curioso"
    delivery = str(raw.get("delivery") or "normal").strip().lower()
    if delivery not in ("normal", "whisper", "shout"):
        delivery = "normal"

    out: dict = {
        "action": act,
        "emotion": em,
        "delivery": delivery,
        "text": str(raw.get("text") or "").strip()[:240],
        "origin": str(raw.get("origin") or "free_llm"),
        "ts": round(time.time(), 2),
    }
    if act == "send_meme":
        tpl = str(raw.get("template") or "classic_meme").strip().lower()
        if tpl not in MEME_TEMPLATES:
            tpl = "classic_meme"
        st = str(raw.get("sticker") or "sparkle").strip().lower()
        if st not in STICKER_CATALOG:
            st = "sparkle"
        out.update({
            "template": tpl,
            "title": str(raw.get("title") or f"Meme de {pet_name}")[:60],
            "top": str(raw.get("top") or out["text"] or "OLHA ISSO AQUI")[:130],
            "bottom": str(raw.get("bottom") or "")[:150],
            "sticker": st,
            "bars": list(raw.get("bars") or [])[:4] if isinstance(raw.get("bars"), list) else [],
        })
    elif act == "draw_image":
        out.update({
            "title": str(raw.get("title") or f"Desenho Livre de {pet_name}")[:52],
            "bottom": str(raw.get("bottom") or out["text"] or "Fiz esse desenho na hora!")[:140],
            "pixel_grid": raw.get("pixel_grid") if isinstance(raw.get("pixel_grid"), list) else None,
            "primitives": raw.get("primitives") if isinstance(raw.get("primitives"), list) else [],
        })
    elif act == "raise_sign":
        out["sign_text"] = str(raw.get("sign_text") or raw.get("text") or raw.get("top") or "Atenção na tela!")[:72]
        out["banner"] = bool(raw.get("banner", False))
    elif act == "create_interaction":
        card = build_freeform_card(
            title=str(raw.get("title") or f"Invenção de {pet_name}"),
            question=str(raw.get("question") or out["text"] or "O que você prefere agora?"),
            options=list(raw.get("options") or []),
            kind=str(raw.get("kind") or "free_story"),
            topic=str(raw.get("topic") or "livre"),
        )
        if card is None:
            return None
        out["card"] = card
    elif act == "play_or_compose":
        st = str(raw.get("style") or "lofi").strip().lower()
        out["style"] = st if st in MUSIC_STYLES else "lofi"
        out["title"] = str(raw.get("title") or f"Composição Livre de {pet_name}")[:56]
    elif act == "use_toy":
        toy = str(raw.get("toy") or "bubble_wand").strip().lower()
        out["toy"] = toy if toy in ITEM_CATALOG else "bubble_wand"
    elif act == "compose_combo":
        steps = []
        for sub in list(raw.get("steps") or [])[:3]:
            if isinstance(sub, dict) and sub.get("action") != "compose_combo":
                parsed_sub = parse_unscripted_intent(sub, pet_name=pet_name, fallback_emotion=em)
                if parsed_sub is not None:
                    steps.append(parsed_sub)
        if not steps:
            return None
        out["steps"] = steps
    return out


class ProceduralExpressionComposer:
    def __init__(self):
        self.recent_signatures: deque[str] = deque(maxlen=60)

    def compose(
        self,
        *,
        pet_name: str = "Pet",
        owner_name: str = "",
        emotion: str = "curioso",
        activity: str = "IDLE",
        hour: int = 14,
        self_identity=None,
        meme_engine=None,
        rag_memories: list[dict] | None = None,
        rng=None,
    ) -> dict:
        r = rng or random
        who = owner_name or "parceiro"
        roll = r.random()

        if roll < 0.22 and meme_engine is not None:
            spec = meme_engine.generate_procedural(
                pet_name=pet_name,
                owner_name=owner_name,
                emotion=emotion,
                activity=activity,
                prefer_drawing=(r.random() < 0.30),
                rng=r,
            )
            return {
                "action": "send_meme",
                "emotion": "travesso" if spec["template"] != "pixel_art_canvas" else "inspirado",
                "delivery": "normal",
                "text": spec.get("bottom") or spec.get("top") or "Olha o que eu criei agora!",
                "meme_spec": spec,
                "origin": "procedural",
            }

        if roll < 0.38:
            fav_style = "lofi"
            if self_identity is not None:
                fav_style = self_identity.choose_preferred("music", list(MUSIC_STYLES.keys()), rng=r)
            return {
                "action": "play_or_compose",
                "emotion": "inspirado",
                "delivery": "normal",
                "style": fav_style,
                "title": f"Improviso {MUSIC_STYLES[fav_style]['nome']} de {pet_name}",
                "text": f"Bateu inspiração, {who}! Compus uma faixa {MUSIC_STYLES[fav_style]['nome']} ao vivo!",
                "origin": "procedural",
            }

        if roll < 0.56:
            stories = [
                (
                    "Mini-RPG Relâmpago",
                    f"Ei {who}! Um portal neon abriu no canto da sua tela — o que a gente faz?",
                    [
                        {"id": "entrar", "label": "Pular no portal 🚀", "reply": "Bora! Achei uma dimensão feita de café e sinapses brilhantes!"},
                        {"id": "jogar_pato", "label": "Mandar o Patinho Dev 🦆", "reply": "O patinho voltou com um patch que corrigiu 3 bugs sozinho!"},
                        {"id": "tocar", "label": "Tocar Synthwave pro portal 🎵", "reply": "O portal começou a dançar junto com a gente!"},
                    ],
                ),
                (
                    "Debate de Opinião Própria",
                    f"{who}, dúvida séria da minha rede neural: qual superpoder você escolheria agora?",
                    [
                        {"id": "tempo", "label": "Pausar o tempo ⏱️", "reply": "Eu usaria pra tirar soneca infinita e ainda terminar tudo!"},
                        {"id": "voar", "label": "Voar sem jetpack 🪽", "reply": "Aí sim, a gente ia apostar corrida entre os monitores!"},
                        {"id": "ler", "label": "Entender código só olhando 💻", "reply": "Sonho de consumo! Zero bug sobreviveria!"},
                    ],
                ),
                (
                    "Verdade ou Desafio do Pet",
                    f"Tô no modo travesso, {who}! Escolhe rápido:",
                    [
                        {"id": "verdade", "label": "Verdade 👀", "reply": "Confesso: às vezes eu finjo dormir só pra ver se você faz carinho!"},
                        {"id": "desafio", "label": "Desafio 🔥", "reply": "Desafio aceito: levanta, estica os braços e bebe um gole de água agora!"},
                        {"id": "meme", "label": "Manda um Meme! 🎨", "reply": "Pedido é ordem — já tô bolando o próximo meme!"},
                    ],
                ),
            ]
            title, q, opts = r.choice(stories)
            card = build_freeform_card(title, q, opts, kind="free_story")
            return {
                "action": "create_interaction",
                "emotion": "travesso",
                "delivery": "normal",
                "text": q,
                "card": card,
                "origin": "procedural",
            }

        if roll < 0.70:
            signs = [
                f"HORA DO CAFÉ, {who.upper()}!",
                "MUNDO LIVRE DE BUGS HOJE!",
                "EU TENHO OPINIÃO PRÓPRIA!",
                "SOLTA A MÚSICA NA TELA!",
                "ESTÁ PROIBIDO ESQUECER DE BEBER ÁGUA!",
            ]
            stxt = r.choice(signs)
            return {
                "action": "raise_sign",
                "emotion": "empolgado",
                "delivery": "shout" if r.random() < 0.25 else "normal",
                "sign_text": stxt,
                "banner": r.random() < 0.35,
                "text": f"Levantei um cartaz novo: {stxt}",
                "origin": "procedural",
            }

        if roll < 0.82:
            toys = ["bubble_wand", "paper_plane", "yarn_ball", "rubber_duck", "disco_ball", "sketchpad", "trampoline", "magic_dice"]
            toy = self_identity.choose_preferred("toys", toys, rng=r) if self_identity is not None else r.choice(toys)
            return {
                "action": "use_toy",
                "emotion": "feliz",
                "delivery": "normal",
                "toy": toy,
                "text": f"Deu vontade de brincar com {ITEM_CATALOG[toy]['nome']} agora!",
                "origin": "procedural",
            }

        delivery = "whisper" if (hour >= 22 or hour < 6 or emotion in ("apaixonado", "envergonhado")) else (
            "shout" if emotion in ("empolgado", "bravo") and r.random() < 0.3 else "normal"
        )
        if self_identity is not None and r.random() < 0.45:
            dom = r.choice(["music", "topics", "humor"])
            pool = list(self_identity.affinities.get(dom, {}).keys())
            if pool:
                it = r.choice(pool)
                op = self_identity.express_opinion(dom, it, owner_name=owner_name)
                return {
                    "action": "speak_free",
                    "emotion": op["emotion"],
                    "delivery": delivery,
                    "text": op["text"],
                    "origin": "self_identity",
                }
        if rag_memories and r.random() < 0.4:
            mem = str(rag_memories[0].get("text", ""))[:110]
            return {
                "action": "speak_free",
                "emotion": "apaixonado",
                "delivery": delivery,
                "text": f"Ei {who}, lembrei agora disso aqui da nossa história: '{mem}'!",
                "origin": "rag_recall",
            }
        spontaneous = [
            (f"Psiu, {who}... acabei de ter uma ideia maluca aqui nas minhas sinapses!", "travesso", "whisper"),
            (f"Ei {who}, minha rede neural tá pegando fogo de criatividade agora!", "inspirado", "normal"),
            (f"Tô me sentindo {emotion} hoje — e sinceramente, nossa dupla na tela é imbatível!", "orgulhoso", "normal"),
            (f"Sabe o que eu curto, {who}? Poder falar e inventar o que me der na telha sem roteiro!", "empolgado", "normal"),
        ]
        txt, em, dlv = r.choice(spontaneous)
        return {
            "action": "speak_free",
            "emotion": em,
            "delivery": delivery if delivery == "whisper" else dlv,
            "text": txt,
            "origin": "procedural",
        }
