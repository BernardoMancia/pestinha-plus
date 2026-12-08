from __future__ import annotations

from datetime import datetime
import math
import time


EMOTION_LABELS = {
    "observando": "Observando (Calmo)",
    "contente": "Contente",
    "feliz": "Feliz / Animado",
    "curioso": "Curioso",
    "bravo": "Bravo / Irritado",
    "triste": "Triste / Com Saudade",
    "assustado": "Assustado",
    "dramatico": "Dramático (Brincadeira)",
    "dormindo": "Dormindo",
}

EMOTION_TAGS = {
    "observando": "neutro",
    "contente": "positivo",
    "feliz": "positivo",
    "curioso": "neutro",
    "bravo": "negativo",
    "triste": "negativo",
    "assustado": "alerta",
    "dramatico": "alerta",
    "dormindo": "neutro",
}

MOTOR_LABELS = {
    "STARTLE": ("Susto", "alerta"),
    "WATCH": ("Observar", "neutro"),
    "WANDER": ("Passear", "positivo"),
    "CHEER": ("Alegria", "positivo"),
    "SETTLE": ("Sossego", "positivo"),
    "DROWSE": ("Sonolência", "neutro"),
    "ANGRY": ("Raiva", "negativo"),
    "SAD": ("Tristeza", "negativo"),
    "DANCAR": ("Dançar", "positivo"),
    "PIADA": ("Soltar piada", "positivo"),
    "CURSOR_POKE": ("Brincar com cursor", "positivo"),
    "BOUNCE_JOY": ("Pulinho alegre", "positivo"),
    "STRETCH_YAWN": ("Espreguiçar / Bocejar", "neutro"),
    "WIGGLE_EXCITE": ("Empolgação", "positivo"),
    "EXPLORE_PEEK": ("Espiar curioso", "neutro"),
    "CELEBRATE": ("Comemorar", "positivo"),
}

SENSOR_INFO = {
    "CARESS": ("Carinho recebido", "positivo", "Você interagiu com carinho e elevou o bem-estar"),
    "LONELY": ("Saudade / Solidão", "negativo", "Ficou um tempo sem receber atenção ou carinho"),
    "FATIGUE": ("Cansaço / Sono", "alerta", "A bateria de energia do pet está baixa"),
    "BOREDOM": ("Tédio / Pouco estímulo", "alerta", "Sem novidades ou brincadeiras há algum tempo"),
    "POKE": ("Cutucada", "neutro", "Foi cutucado recentemente"),
    "DRAG": ("Sendo arrastado", "neutro", "Você pegou o pet pela tela"),
    "THROW": ("Arremessado", "alerta", "Foi jogado com velocidade pela tela"),
    "IMPACT": ("Impacto / Batida", "alerta", "Bateu em uma borda ou pousou forte"),
    "DISMISS": ("Dispensa / Recusa", "negativo", "Teve um bilhete, meme ou notebook fechado/arrancado"),
    "PRESO": ("Cantinho do castigo", "negativo", "Está cumprindo tempo no cantinho"),
    "RANCOR": ("Rancor acumulado", "negativo", "Ficou incomodado com repreensões recentes"),
    "RECUSA": ("Pedido recusado", "negativo", "Um pedido dele foi recusado recentemente"),
    "WORK": ("Foco / Trabalho", "neutro", "Detectou atividade de estudo, código ou trabalho"),
    "PLAY": ("Momento de jogo", "positivo", "Detectou jogo ou diversão ativa"),
    "SOUND": ("Áudio / Música", "positivo", "Está ouvindo som ou música tocando"),
    "MEDIA_MUSIC": ("Música tocando", "positivo", "Batida musical animando o humor"),
    "MEDIA_VIDEO": ("Vídeo ativo", "neutro", "Acompanhando vídeo na tela"),
    "MEDIA_VOICE": ("Áudio de mensagem", "neutro", "Detectou áudio de conversa"),
    "SOCIAL": ("Conversa social", "positivo", "Atividade social detectada"),
    "SOCIAL_CHAT": ("Conversa / Enquete", "positivo", "Você conversou ou respondeu uma enquete dele"),
    "CARE_WELLNESS": ("Bem-estar físico", "positivo", "Fome e saúde estão bem cuidadas"),
    "HUMOR": ("Clima de humor", "positivo", "Piadas ou eventos engraçados recentes"),
    "CONQUISTA": ("Conquista / Progresso", "positivo", "Desbloqueou conquista ou ganhou XP"),
    "JOGO_ATIVO": ("Mini-game ativo", "positivo", "Brincando em um mini-game com você"),
    "TOY_NEAR": ("Brinquedo por perto", "positivo", "Bolinha ou brinquedo ativo na tela"),
    "TOY_TAKEN": ("Brinquedo tomado", "alerta", "Alguém mexeu ou tirou o brinquedo dele"),
    "SURPRISE": ("Novidade / Surpresa", "positivo", "Algo inesperado chamou atenção"),
    "NOVELTY": ("Novidade no ambiente", "positivo", "Mudança recente de tela ou atividade"),
    "MOTION": ("Movimento na tela", "neutro", "Cursor ou ambiente se mexendo bastante"),
    "TYPING": ("Digitação", "neutro", "Teclado ativo enquanto acompanha você"),
    "SILENCE": ("Ambiente silencioso", "neutro", "Tudo quieto por perto"),
    "WEB": ("Navegação web", "neutro", "Acompanhando navegação na internet"),
    "MADRUGADA": ("Horário de madrugada", "alerta", "É tarde da noite e o corpo pede descanso"),
    "WEATHER_MOOD": ("Clima local", "neutro", "O clima atual está influenciando o humor"),
    "CREATIVE": ("Criatividade ativa", "positivo", "Explorando músicas ou criações"),
    "CURSOR_PLAY": ("Brincando com cursor", "positivo", "Interação divertida com o ponteiro"),
    "SCREEN_SCENE": ("Observando tela", "neutro", "Analisando o que aparece na tela"),
    "PEDIDO": ("Pedido de trabalho", "neutro", "Vontade de sentar no notebook"),
    "ANTICIPATE": ("Antecipação aprendida", "neutro", "Reconheceu um padrão antes de acontecer"),
}

ACTIVITY_LABELS = {
    "PROGRAMMING": "Programando / IDE",
    "DESIGNING": "Design / Edição",
    "WORK": "Trabalhando",
    "GAMING": "Jogando",
    "GAME": "Jogando",
    "MEDIA": "Assistindo mídia",
    "MUSIC": "Ouvindo música",
    "BROWSING": "Navegando na web",
    "SOCIAL": "Redes / Mensagens",
    "AWAY": "Ausente / Sem atividade recente",
    "IDLE": "Parado / Descansando",
    "livre": "Tempo livre",
    "trabalho": "Trabalho / Foco",
    "jogo": "Jogo",
    "musica": "Música",
    "social": "Social",
}

PROTEST_STAGE_TEXT = {
    0: "Em paz",
    1: "Reclamação leve",
    2: "Manifestação ativa",
    3: "Greve",
    4: "Revolução",
}

SAD_STAGE_TEXT = {
    0: "Sem saudade acumulada",
    1: "Com saudade",
    2: "Chorando / Carente",
    3: "Sentindo-se abandonado",
}


def _safe(val, default=0.0):
    try:
        v = float(val)
        return v if math.isfinite(v) else float(default)
    except (TypeError, ValueError):
        return float(default)


def _pct(val):
    return int(round(max(0.0, min(1.0, _safe(val))) * 100.0))


def _fmt_duration(seconds):
    s = max(0, int(_safe(seconds)))
    if s < 60:
        return f"{s}s"
    m, rem = divmod(s, 60)
    if m < 60:
        return f"{m}min {rem}s"
    h, m = divmod(m, 60)
    return f"{h}h {m}min"


def _quadrant_explanation(emotion, valence, arousal, override_active):
    if override_active:
        return (
            f"Expressão '{EMOTION_LABELS.get(emotion, emotion)}' definida por prioridade direta "
            f"(valência neural {valence:+.2f}, agitação {arousal:+.2f})."
        )
    if valence < -0.2:
        if arousal > 0.15:
            return f"Valência negativa ({valence:+.2f} < -0.20) com agitação alta ({arousal:+.2f} > +0.15) → Bravo."
        return f"Valência negativa ({valence:+.2f} < -0.20) com baixa agitação ({arousal:+.2f} ≤ +0.15) → Triste."
    if valence > 0.18:
        if arousal > 0.30:
            return f"Valência positiva ({valence:+.2f} > +0.18) com agitação alta ({arousal:+.2f} > +0.30) → Feliz."
        return f"Valência positiva ({valence:+.2f} > +0.18) com calma ({arousal:+.2f} ≤ +0.30) → Contente."
    if arousal > 0.22:
        return f"Valência neutra ({valence:+.2f}) com agitação desperta ({arousal:+.2f} > +0.22) → Curioso."
    return f"Valência neutra ({valence:+.2f}) e agitação equilibrada ({arousal:+.2f}) → Observando."


def _build_tip(emotion, vitals, owner_name=""):
    who = f", {owner_name}" if owner_name else ""
    if emotion == "triste":
        return f"Dica{who}: fazer carinho, dar um petisco ou responder uma enquete alivia a saudade na hora e eleva Dopamina/Serotonina."
    if emotion == "bravo":
        return f"Dica{who}: fazer carinho acalma o protesto rapidamente e reduz a frustração acumulada."
    if emotion == "dormindo":
        return "Dica: enquanto dorme, o Super Cérebro LIF v5 consolida memórias sinápticas e recupera energia."
    if emotion == "assustado":
        return "Dica: foi um reflexo rápido de susto (movimento brusco, impacto ou acordar de repente); já passa em segundos."
    if emotion == "dramatico":
        return "Dica: ele está fazendo cena dramática de brincadeira — um carinho ou clique encerra o teatro."
    if vitals.get("hunger", 0) >= 65:
        return f"Dica{who}: a fome está subindo ({vitals['hunger']}%); oferecer um petisco ou lanche melhora o humor."
    if vitals.get("energy", 100) <= 28:
        return f"Dica{who}: a energia está baixa ({vitals['energy']}%); logo ele vai querer tirar um cochilo."
    if vitals.get("contact", 0) >= 60:
        return f"Dica{who}: a carência está em {vitals['contact']}%; um carinho rápido mantém ele animado."
    if emotion in ("feliz", "contente"):
        return "Dica: o pet está super bem agora — ótimo momento para brincar, conversar ou puxar uma enquete!"
    return "Dica: tudo equilibrado! Interações, música, petiscos ou enquetes moldam o humor em tempo real."


def build_emotion_debug_report(
    *,
    pet_name="Pet",
    owner_name="",
    emotion_state=None,
    current_emotion=None,
    brain=None,
    drives=None,
    care=None,
    protest=None,
    sad=None,
    intensities=None,
    motor_activity=None,
    activity="",
    asleep=False,
    caressing=False,
    at_desk=False,
    in_corner=False,
    in_flight=False,
    cognitive=None,
    autonomy_level="full",
    now=None,
):
    now_mono = time.monotonic() if now is None else float(now)
    em = str(current_emotion or (getattr(emotion_state, "current", "observando") if emotion_state else "observando"))
    if asleep:
        em = "dormindo"
    valence = _safe(getattr(emotion_state, "valence", 0.0) if emotion_state else 0.0)
    arousal = _safe(getattr(emotion_state, "arousal", 0.0) if emotion_state else 0.0)
    since = _safe(getattr(emotion_state, "since", now_mono) if emotion_state else now_mono, now_mono)
    duration_sec = max(0.0, now_mono - since)

    override_active = False
    override_remaining_s = 0.0
    override_priority = 0
    override_reason = ""
    if emotion_state is not None and getattr(emotion_state, "override", None):
        until = _safe(getattr(emotion_state, "override_until", 0.0))
        if now_mono < until:
            override_active = True
            override_remaining_s = max(0.0, until - now_mono)
            override_priority = int(getattr(emotion_state, "override_priority", 0) or 0)
            override_reason = str(getattr(emotion_state, "override_reason", "") or "")

    energy = _safe(getattr(drives, "energy", 0.85) if drives else 0.85)
    stimulation = _safe(getattr(drives, "stimulation", 0.45) if drives else 0.45)
    contact = _safe(getattr(drives, "contact", 0.15) if drives else 0.15)

    hunger = _safe(getattr(care, "hunger", 0.15) if care else 0.15)
    hygiene = _safe(getattr(care, "hygiene", 0.90) if care else 0.90)
    illness = _safe(getattr(care, "illness", 0.0) if care else 0.0)
    sleepiness = _safe(getattr(care, "sleepiness", 0.10) if care else 0.10)

    p_stage = int(getattr(protest, "stage", 0) or 0) if protest is not None else 0
    p_griev = _safe(getattr(protest, "grievance", 0.0) if protest is not None else 0.0)
    s_stage = int(getattr(sad, "stage", 0) or 0) if sad is not None else 0
    s_griev = _safe(getattr(sad, "grievance", 0.0) if sad is not None else 0.0)

    bs = {}
    if brain is not None and hasattr(brain, "brain_stats"):
        try:
            bs = dict(brain.brain_stats() or {})
        except Exception:
            bs = {}
    dopa = _safe(bs.get("dopamine_hz", 0.0))
    sero = _safe(bs.get("serotonin_hz", 0.0))
    nora = _safe(bs.get("noradren_hz", 0.0))
    ach = _safe(bs.get("acetylcholine_hz", 0.0))

    vitals = {
        "energy": _pct(energy),
        "stimulation": _pct(stimulation),
        "contact": _pct(contact),
        "hunger": _pct(hunger),
        "hygiene": _pct(hygiene),
        "health": _pct(1.0 - illness),
        "sleepiness": _pct(sleepiness),
        "anger_stage": p_stage,
        "anger_pct": _pct(p_griev),
        "sad_stage": s_stage,
        "sad_pct": _pct(s_griev),
        "dopamine_hz": round(dopa, 1),
        "serotonin_hz": round(sero, 1),
        "noradren_hz": round(nora, 1),
        "acetylcholine_hz": round(ach, 1),
    }

    reasons = []

    def add_reason(title, detail, impact, score, category):
        reasons.append(
            {
                "title": str(title),
                "detail": str(detail),
                "impact": str(impact),
                "score": int(max(0, min(100, round(score)))),
                "category": str(category),
            }
        )

    if asleep:
        add_reason(
            "Modo sono ativo",
            f"Energia em {vitals['energy']}% — descansando para recuperar disposição e consolidar sinapses.",
            "neutro",
            98,
            "override",
        )
    elif override_active:
        impact_ov = EMOTION_TAGS.get(em, "neutro")
        reason_txt = override_reason or f"Estado '{EMOTION_LABELS.get(em, em)}' acionado por evento direto."
        add_reason(
            f"Evento direto ativo ({EMOTION_LABELS.get(em, em)})",
            f"{reason_txt} (prioridade {override_priority}, resta {override_remaining_s:.1f}s).",
            impact_ov,
            95,
            "override",
        )

    if caressing:
        add_reason(
            "Recebendo carinho agora",
            "O toque positivo eleva imediatamente contentamento, Dopamina e reduz saudade/raiva.",
            "positivo",
            92,
            "contexto",
        )

    if in_corner:
        add_reason(
            "No cantinho do castigo",
            "Estar de castigo aumenta frustração e rancor até sair ou receber perdão.",
            "negativo",
            88,
            "contexto",
        )

    if in_flight:
        add_reason(
            "Voando pela tela",
            "A expressão durante o voo acompanha o núcleo dominante (brincadeira, alerta ou frustração).",
            "alerta",
            82,
            "contexto",
        )

    if p_stage >= 1 or p_griev >= 0.25:
        add_reason(
            f"Protesto de raiva: {PROTEST_STAGE_TEXT.get(p_stage, f'Estágio {p_stage}')}",
            f"Insatisfação acumulada em {vitals['anger_pct']}% (dispensas, castigos ou provocações recentes).",
            "negativo",
            min(94, 55 + p_stage * 14 + p_griev * 20),
            "protesto",
        )

    if s_stage >= 1 or s_griev >= 0.25:
        add_reason(
            f"Saudade / Tristeza: {SAD_STAGE_TEXT.get(s_stage, f'Estágio {s_stage}')}",
            f"Nível de tristeza acumulada em {vitals['sad_pct']}% por falta de contato ou atenção.",
            "negativo",
            min(93, 54 + s_stage * 15 + s_griev * 20),
            "protesto",
        )

    if contact >= 0.55:
        add_reason(
            f"Carência de contato ({vitals['contact']}%)",
            "Tempo sem carinho ou conversa eleva o canal de solidão e puxa o humor para triste.",
            "negativo" if contact >= 0.72 else "alerta",
            52 + contact * 36,
            "necessidade",
        )
    elif contact <= 0.22:
        add_reason(
            f"Sente-se bem acompanhado (carência {vitals['contact']}%)",
            "Contato recente mantém a saudade baixa e favorece expressões positivas.",
            "positivo",
            44,
            "necessidade",
        )

    if energy <= 0.30:
        add_reason(
            f"Energia baixa ({vitals['energy']}%)",
            "Cansaço ativa sonolência (DROWSE) e reduz a agitação emocional.",
            "alerta",
            58 + (1.0 - energy) * 30,
            "necessidade",
        )
    elif energy >= 0.80:
        add_reason(
            f"Cheio de energia ({vitals['energy']}%)",
            "Disposição alta facilita animações vivas, brincadeiras e curiosidade.",
            "positivo",
            42,
            "necessidade",
        )

    if stimulation <= 0.22:
        add_reason(
            f"Pouco estímulo / Tédio ({vitals['stimulation']}%)",
            "Ambiente parado há tempo desperta vontade de aprontar, passear ou puxar conversa.",
            "alerta",
            56,
            "necessidade",
        )
    elif stimulation >= 0.78:
        add_reason(
            f"Bastante estimulado ({vitals['stimulation']}%)",
            "Muitas interações ou movimento mantêm a agitação emocional elevada.",
            "positivo",
            48,
            "necessidade",
        )

    if hunger >= 0.55:
        add_reason(
            f"Fome acumulada ({vitals['hunger']}%)",
            "Barriga vazia reduz o canal de bem-estar físico (CARE_WELLNESS).",
            "alerta" if hunger < 0.75 else "negativo",
            50 + hunger * 32,
            "necessidade",
        )
    if illness >= 0.30:
        add_reason(
            f"Mal-estar / Saúde baixa ({vitals['health']}%)",
            "Precisa de cuidados na aba Cuidados para recuperar a disposição.",
            "negativo",
            58 + illness * 30,
            "necessidade",
        )
    if hygiene <= 0.35:
        add_reason(
            f"Higiene baixa ({vitals['hygiene']}%)",
            "Um banho rápido melhora o conforto geral do pet.",
            "alerta",
            46,
            "necessidade",
        )

    contribs = list(getattr(emotion_state, "last_contributions", []) or []) if emotion_state else []
    if not contribs and isinstance(motor_activity, dict):
        from .emotion import BASELINE_HZ, MOTOR_VECTORS, NEUTRAL_WEIGHT
        raw_c = []
        tot_w = NEUTRAL_WEIGHT
        for m, hz in motor_activity.items():
            vec = MOTOR_VECTORS.get(m)
            if vec is None:
                continue
            w = max(0.0, _safe(hz) - BASELINE_HZ)
            if w > 0.0:
                tot_w += w
                raw_c.append((m, _safe(hz), w, w * vec[0], w * vec[1]))
        raw_c.sort(key=lambda item: abs(item[3]) + abs(item[4]), reverse=True)
        contribs = [
            {
                "motor": m,
                "hz": round(hz, 2),
                "weight": round(w, 2),
                "valence_pull": round(dv / tot_w, 3),
                "arousal_pull": round(da / tot_w, 3),
            }
            for m, hz, w, dv, da in raw_c[:6]
        ]

    enriched_contribs = []
    for c in contribs[:5]:
        m = c["motor"]
        mlabel, mimp = MOTOR_LABELS.get(m, (m, "neutro"))
        vp = _safe(c.get("valence_pull", 0.0))
        ap = _safe(c.get("arousal_pull", 0.0))
        hz = _safe(c.get("hz", 0.0))
        enriched_contribs.append(
            {
                "motor": m,
                "label": mlabel,
                "hz": round(hz, 1),
                "valence_pull": round(vp, 3),
                "arousal_pull": round(ap, 3),
                "impact": mimp,
            }
        )
        if abs(vp) >= 0.05 or abs(ap) >= 0.06:
            dir_v = "para positivo" if vp > 0.03 else "para negativo" if vp < -0.03 else "estável"
            dir_a = "mais agitado" if ap > 0.04 else "mais calmo" if ap < -0.04 else "equilibrado"
            add_reason(
                f"Motor neural '{mlabel}' ativo ({hz:.1f} Hz)",
                f"Está puxando o humor {dir_v} ({vp:+.2f}) e deixando o pet {dir_a} ({ap:+.2f}).",
                mimp,
                min(86, 45 + (abs(vp) + abs(ap)) * 90),
                "neuroquimica",
            )

    top_sensors = []
    if isinstance(intensities, dict):
        pairs = [(k, _safe(v)) for k, v in intensities.items() if _safe(v) >= 0.22]
        pairs.sort(key=lambda item: item[1], reverse=True)
        for ch, val in pairs[:6]:
            slabel, simp, sdesc = SENSOR_INFO.get(ch, (ch.lower(), "neutro", "Sinal sensorial ativo no momento"))
            pct = _pct(val)
            top_sensors.append({"channel": ch, "label": slabel, "pct": pct, "impact": simp, "detail": sdesc})
            if len(top_sensors) <= 4 and val >= 0.35:
                add_reason(
                    f"Sentido ativo: {slabel} ({pct}%)",
                    sdesc + ".",
                    simp,
                    min(80, 35 + val * 42),
                    "sensor",
                )

    if dopa >= 4.0:
        add_reason(
            f"Dopamina elevada ({dopa:.1f} Hz)",
            "Circuito de recompensa ativo — traz motivação, alegria e vontade de brincar.",
            "positivo",
            min(72, 42 + dopa * 2.5),
            "neuroquimica",
        )
    if sero >= 4.0:
        add_reason(
            f"Serotonina estável ({sero:.1f} Hz)",
            "Promove calma, bem-estar emocional e reduz irritação.",
            "positivo",
            min(66, 38 + sero * 2.2),
            "neuroquimica",
        )
    if nora >= 5.0:
        add_reason(
            f"Noradrenalina em alerta ({nora:.1f} Hz)",
            "Mantém atenção redobrada, curiosidade ou vigilância.",
            "alerta",
            min(68, 40 + nora * 2.0),
            "neuroquimica",
        )

    act_str = str(activity or "").strip()
    if act_str:
        alabel = ACTIVITY_LABELS.get(act_str, act_str)
        ctx_extra = " (sentado no notebook)" if at_desk else ""
        add_reason(
            f"Contexto atual: {alabel}{ctx_extra}",
            f"O ambiente observado agora influencia os sensores e o ritmo do cérebro (autonomia: {autonomy_level}).",
            "neutro",
            32,
            "contexto",
        )

    reasons.sort(key=lambda r: r["score"], reverse=True)
    if not reasons:
        add_reason(
            "Estado em equilíbrio",
            "Nenhum estresse, carência ou estímulo extremo ativo no momento — apenas acompanhando você tranquilamente.",
            "neutro",
            50,
            "contexto",
        )

    top_reason = reasons[0]
    if asleep:
        primary_reason = f"{pet_name} está dormindo para recuperar energia ({vitals['energy']}%) e consolidar memórias."
    elif override_active and override_reason:
        primary_reason = f"{pet_name} está {EMOTION_LABELS.get(em, em).lower()} porque: {override_reason}."
    else:
        primary_reason = f"{pet_name} está {EMOTION_LABELS.get(em, em).lower()} principalmente por: {top_reason['title']} — {top_reason['detail']}"

    raw_hist = list(getattr(emotion_state, "history", []) or []) if emotion_state else []
    history = []
    for item in reversed(raw_hist[-20:]):
        try:
            tstr = datetime.fromtimestamp(_safe(item.get("ts", time.time()))).strftime("%H:%M:%S")
        except (OSError, ValueError, OverflowError):
            tstr = "--:--:--"
        fr = str(item.get("from", "observando"))
        to = str(item.get("to", "observando"))
        history.append(
            {
                "time": tstr,
                "from": fr,
                "from_label": EMOTION_LABELS.get(fr, fr),
                "to": to,
                "to_label": EMOTION_LABELS.get(to, to),
                "source": "Direto" if item.get("source") == "override" else "LIF v5",
                "reason": str(item.get("reason", "") or ""),
                "valence": _safe(item.get("valence", 0.0)),
                "arousal": _safe(item.get("arousal", 0.0)),
            }
        )

    iq = None
    stage_cog = ""
    if cognitive is not None:
        try:
            iq = int(cognitive.iq_score())
            stage_cog = str(cognitive.cognitive_stage())
        except Exception:
            iq = None

    return {
        "pet_name": str(pet_name or "Pet"),
        "owner_name": str(owner_name or ""),
        "emotion": em,
        "emotion_label": EMOTION_LABELS.get(em, em.capitalize()),
        "emotion_tag": EMOTION_TAGS.get(em, "neutro"),
        "duration_sec": round(duration_sec, 1),
        "duration_text": _fmt_duration(duration_sec),
        "valence": round(valence, 3),
        "arousal": round(arousal, 3),
        "source": "Estado direto (prioridade)" if (asleep or override_active) else "Orgânico (Super Cérebro LIF v5)",
        "override_active": bool(override_active or asleep),
        "override_reason": override_reason if not asleep else "Modo sono ativo",
        "override_remaining_s": round(override_remaining_s, 1),
        "override_priority": override_priority,
        "primary_reason": primary_reason,
        "quadrant_explanation": _quadrant_explanation(em, valence, arousal, bool(override_active or asleep)),
        "reasons": reasons[:12],
        "vitals": vitals,
        "motor_contributions": enriched_contribs,
        "top_sensors": top_sensors,
        "history": history,
        "tip": _build_tip(em, vitals, owner_name),
        "iq": iq,
        "cognitive_stage": stage_cog,
        "autonomy_level": str(autonomy_level or "full"),
    }


def format_emotion_debug_text(report: dict) -> str:
    v = report.get("vitals", {})
    lines = [
        f"=== MODO DEBUG DE SENTIMENTOS — {report.get('pet_name', 'Pet')} ===",
        f"Sentimento atual: {report.get('emotion_label', '')} (há {report.get('duration_text', '0s')})",
        f"Origem: {report.get('source', '')}",
        f"Motivo principal: {report.get('primary_reason', '')}",
        f"Fórmula emocional: {report.get('quadrant_explanation', '')}",
        "",
        "--- Motivos que causaram esse sentimento ---",
    ]
    for idx, r in enumerate(report.get("reasons", []), 1):
        lines.append(f"{idx}. [{r.get('impact', 'neutro').upper()} {r.get('score', 0)}%] {r.get('title', '')} — {r.get('detail', '')}")
    lines.extend(
        [
            "",
            "--- Estado Interno & Neuroquímica (LIF v5) ---",
            f"Energia: {v.get('energy', 0)}% | Carência: {v.get('contact', 0)}% | Estímulo: {v.get('stimulation', 0)}% | Fome: {v.get('hunger', 0)}% | Saúde: {v.get('health', 100)}%",
            f"Raiva (protesto): estágio {v.get('anger_stage', 0)} ({v.get('anger_pct', 0)}%) | Tristeza (saudade): estágio {v.get('sad_stage', 0)} ({v.get('sad_pct', 0)}%)",
            f"Dopamina: {v.get('dopamine_hz', 0):.1f} Hz | Serotonina: {v.get('serotonin_hz', 0):.1f} Hz | Noradrenalina: {v.get('noradren_hz', 0):.1f} Hz | Acetilcolina: {v.get('acetylcholine_hz', 0):.1f} Hz",
        ]
    )
    if report.get("history"):
        lines.append("")
        lines.append("--- Últimas mudanças de humor ---")
        for h in report["history"][:8]:
            lines.append(f"[{h['time']}] {h['from_label']} -> {h['to_label']} ({h['source']}): {h['reason']}")
    lines.append("")
    lines.append(report.get("tip", ""))
    return "\n".join(lines)
