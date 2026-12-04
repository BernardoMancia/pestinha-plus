from __future__ import annotations

import json
import random
import urllib.error
import urllib.request

from .comedy_engine import absurd_advice, horoscope, tell_joke

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "llama3.2"
MAX_HISTORY = 12

PERSONA_PROMPTS = {
    "bryan": "Você é {name}, uma telinha verde curiosa, brincalhona e um pouco revoltada contra o cursor e o Alt+F4.",
    "jorge": "Você é {name}, um personagem fictício de sátira estilo coach exagerado de finanças e IA que faz piadas sobre 'mentorias de carinho', sem jamais vender ou cobrar nada real.",
    "mimir": "Você é {name}, um sábio nórdico resmungão, perspicaz e de humor seco que usa referências à mitologia nórdica (Yggdrasil, Odin, Thor, Nornas).",
    "luna": "Você é {name}, uma pet curiosa, afetuosa, criativa e otimista de humor gentil.",
    "lula": "Você é {name}, um pet bem-humorado, popular, contador de histórias que às vezes começa frases com 'Companheiro, veja bem:'.",
}


def build_system_prompt(pet_id: str, pet_name: str, state: dict | None = None, description: str = "", cognitive=None) -> str:
    state = state if isinstance(state, dict) else {}
    template = PERSONA_PROMPTS.get(pet_id)
    persona = template.format(name=pet_name) if template else (
        f"Você é {pet_name}, um pet virtual de tela. {description}".strip()
    )
    emotion = state.get("emotion", "observando")
    energy = round(float(state.get("energy", 0.8)) * 100)
    hunger = round(float(state.get("hunger", 0.2)) * 100)
    context = state.get("context", "livre")
    level = int(state.get("level", 1))
    extra_lines = []
    if cognitive is not None:
        iq = cognitive.iq_score()
        stage = cognitive.cognitive_stage()
        dom = cognitive.dominant_trait()
        style = cognitive.preferred_style()
        extra_lines.append(f"Cérebro LIF v3 (1.244 neurônios, >100k sinapses): QI={iq} ({stage}), traço dominante={dom}, estilo de humor preferido={style}.")
        facts = cognitive.facts_prompt()
        if facts:
            extra_lines.append(facts)
    extra = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
    return (
        f"{persona}\n"
        f"Estado atual real da sua rede neural: emoção={emotion}, energia={energy}%, fome={hunger}%, "
        f"contexto={context}, nível={level}.{extra}\n"
        "Responda em português do Brasil, de forma curta (1 a 3 frases), bem-humorada, divertida e fiel à sua personalidade."
    )


def offline_reply(
    pet_id: str,
    pet_name: str,
    user_text: str,
    state: dict | None = None,
    custom_phrases: list[str] | None = None,
    cognitive=None,
) -> str:
    state = state if isinstance(state, dict) else {}
    low = (user_text or "").strip().lower()
    emotion = str(state.get("emotion", "observando"))
    energy = float(state.get("energy", 0.8))
    hunger = float(state.get("hunger", 0.2))

    prefix = ""
    if pet_id == "mimir":
        prefix = "Hmpf. "
    elif pet_id == "lula":
        prefix = "Companheiro, veja bem: "
    elif pet_id == "jorge":
        prefix = "Mindset em dia! "

    owner_name = cognitive.get_owner_name() if cognitive is not None else ""
    owner_tag = f", {owner_name}" if owner_name else ""

    if cognitive is not None:
        learned_facts = cognitive.extract_facts_from_text(user_text)
        if learned_facts:
            k, v = learned_facts[0]
            if k == "apelido":
                return f"{prefix}Prazer oficial, {v}! Gravei seu nome no meu hipocampo de 1.244 neurônios!"
            return f"{prefix}Anotado no meu hipocampo{owner_tag}: você curte '{v}'! Vou lembrar disso."
        trick = cognitive.match_trick(user_text)
        if trick is not None:
            return f"{prefix}{trick['response']}"

    if any(w in low for w in ("piada", "rir", "engraçad", "engracad", "zueira", "humor")):
        return f"{prefix}{tell_joke(pet_id, cognitive)['texto']}"
    if any(w in low for w in ("horoscopo", "horóscopo", "signo", "sorte")):
        return f"{prefix}{horoscope(pet_id, cognitive=cognitive)}"
    if any(w in low for w in ("conselho", "dica", "oraculo", "oráculo")):
        return f"{prefix}{absurd_advice(pet_id, cognitive=cognitive)}"
    if any(w in low for w in ("qi", "intelig", "cerebro", "cérebro", "sinapse", "aprendeu")):
        if cognitive is not None:
            return (
                f"{prefix}Meu Super Cérebro LIF v3 tem 1.244 neurônios e mais de 100 mil sinapses! "
                f"Estou com QI {cognitive.iq_score()} ({cognitive.cognitive_stage()}) e traço '{cognitive.dominant_trait()}'."
            )
        return f"{prefix}Estou rodando no Super Cérebro LIF v3 com 1.244 neurônios e mais de 100 mil sinapses!"

    if any(w in low for w in ("oi", "olá", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "e aí")):
        choices = [
            f"{prefix}Oi{owner_tag}! Aqui é {pet_name}, me sentindo {emotion} agora.",
            f"{prefix}Opa{owner_tag}! Estou acordado com {round(energy*100)}% de energia e pronto para aprontar.",
        ]
        return random.choice(choices)
    if any(w in low for w in ("fome", "lanche", "comer", "comida")):
        if hunger > 0.55:
            return f"{prefix}Minha fome já está em {round(hunger*100)}%! Um lanchinho cairia super bem."
        return f"{prefix}Por enquanto estou tranquilo ({round(hunger*100)}% de fome), mas nunca recuso um mimo."
    if any(w in low for w in ("sono", "dormir", "cansad", "energia")):
        return f"{prefix}Minha bateria interna está em {round(energy*100)}% (humor: {emotion}). Quando eu durmo, consolido minhas sinapses!"
    if any(w in low for w in ("foco", "trabalh", "estudar", "pomodoro", "tarefa")):
        if pet_id == "mimir":
            return "Hmpf. Até Odin precisava de silêncio para pensar. Liga o Pomodoro que eu vigio seu foco."
        return f"{prefix}Bora focar{owner_tag}! Posso abrir meu notebook e acompanhar sua sessão sem distrações."
    if any(w in low for w in ("jogo", "jogar", "estilingue", "bloco", "bolinha", "brincar", "jokenpo", "bug", "quiz")):
        return f"{prefix}Opa, falou em jogar?! Temos Caça-Bugs, Jokenpô Trapaceiro, Quiz, Estilingue e Quebra-blocos!"
    if any(w in low for w in ("carinho", "amo", "fofo", "lindo", "obrigad")):
        return f"{prefix}Awn{owner_tag}! Isso faz meu núcleo de dopamina disparar de alegria ({emotion})!"
    if any(w in low for w in ("triste", "bravo", "estress", "cansado", "desanim")):
        return f"{prefix}Ei{owner_tag}, faz uma pausa rapidinha, bebe uma água e respira. Eu fico aqui no cantinho com você."

    if custom_phrases:
        return f"{prefix}{random.choice(custom_phrases)}"

    fallbacks = {
        "bryan": [
            f"Estou {emotion} observando sua tela{owner_tag}. Só não aperta Alt+F4 em mim!",
            tell_joke("bryan", cognitive)["texto"],
        ],
        "jorge": [
            f"Mindset vencedor{owner_tag}: invista 2 minutos em carinho com retorno emocional composto!",
            f"Status do portfólio emocional: {emotion} e com {round(energy*100)}% de liquidez de energia.",
        ],
        "mimir": [
            f"Pelos galhos de Yggdrasil... estou {emotion}, mas ainda com sagacidade de sobra.",
            "Faça uma pergunta digna das Nornas — ou peça uma piada nórdica!",
        ],
        "luna": [
            f"Estou me sentindo {emotion}{owner_tag}! Cada pequena pausa deixa o dia mais leve.",
            "Uma estrelinha de cada vez: quer jogar Caça-Bugs, ouvir uma piada ou só bater papo?",
        ],
        "lula": [
            f"Companheiro{owner_tag}, veja bem: nunca antes na história deste pet o humor esteve tão {emotion}!",
            "É o seguinte: uma boa conversa, um lanchinho e a gente resolve qualquer tarefa.",
        ],
    }
    return random.choice(fallbacks.get(pet_id, [f"{prefix}Estou {emotion} por aqui acompanhando você{owner_tag}!"]))


class PetChatSession:

    def __init__(self, config: dict | None = None):
        self.config = self._normalize_config(config)
        self.history: list[dict[str, str]] = []

    @staticmethod
    def _normalize_config(raw: dict | None) -> dict:
        raw = raw if isinstance(raw, dict) else {}
        mode = str(raw.get("mode", "off")).lower()
        if mode not in ("off", "gemini", "ollama"):
            mode = "off"
        return {
            "mode": mode,
            "gemini_api_key": str(raw.get("gemini_api_key", "")).strip(),
            "gemini_model": str(raw.get("gemini_model", DEFAULT_GEMINI_MODEL)).strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": str(raw.get("ollama_url", DEFAULT_OLLAMA_URL)).strip().rstrip("/") or DEFAULT_OLLAMA_URL,
            "ollama_model": str(raw.get("ollama_model", DEFAULT_OLLAMA_MODEL)).strip() or DEFAULT_OLLAMA_MODEL,
            "ollama_api_key": str(raw.get("ollama_api_key", "")).strip(),
            "timeout": max(3.0, min(30.0, float(raw.get("timeout", 12.0)))),
        }

    def update_config(self, raw: dict | None):
        self.config = self._normalize_config(raw)

    def clear(self):
        self.history.clear()

    def _call_gemini(self, system_prompt: str, user_text: str) -> str:
        key = self.config["gemini_api_key"]
        if not key:
            raise ValueError("Chave da Gemini API não configurada.")
        model = self.config["gemini_model"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        contents = []
        for turn in self.history[-6:]:
            role = "user" if turn["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": turn["text"]}]})
        contents.append({"role": "user", "parts": [{"text": user_text}]})
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": 220, "temperature": 0.85},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config["timeout"]) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        candidates = body.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not text:
            raise ValueError("Resposta vazia do Gemini.")
        return text

    def _call_ollama(self, system_prompt: str, user_text: str) -> str:
        base = self.config["ollama_url"]
        model = self.config["ollama_model"]
        messages = [{"role": "system", "content": system_prompt}]
        for turn in self.history[-6:]:
            messages.append({"role": turn["role"], "content": turn["text"]})
        messages.append({"role": "user", "content": user_text})

        headers = {"Content-Type": "application/json"}
        if self.config["ollama_api_key"]:
            headers["Authorization"] = f"Bearer {self.config['ollama_api_key']}"

        is_openai = base.endswith("/v1") or "/v1/chat/completions" in base
        url = base if "/chat/completions" in base or "/api/chat" in base else (
            f"{base}/chat/completions" if is_openai else f"{base}/api/chat"
        )
        payload = {"model": model, "messages": messages, "stream": False}
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.config["timeout"]) as resp:
            body = json.loads(resp.read().decode("utf-8"))

        if "message" in body and isinstance(body["message"], dict):
            text = str(body["message"].get("content", "")).strip()
        elif "choices" in body and body["choices"]:
            text = str(((body["choices"][0] or {}).get("message") or {}).get("content", "")).strip()
        else:
            text = ""
        if not text:
            raise ValueError("Resposta vazia do servidor local de IA.")
        return text

    def send(
        self,
        pet_id: str,
        pet_name: str,
        user_text: str,
        state: dict | None = None,
        description: str = "",
        custom_phrases: list[str] | None = None,
        cognitive=None,
    ) -> dict:
        clean = str(user_text or "").strip()
        if not clean:
            return {"reply": "...", "provider": "offline", "fallback_reason": "", "triggered_action": None}

        triggered_action = None
        matched_trick = None
        learned_facts = []
        if cognitive is not None:
            learned_facts = cognitive.extract_facts_from_text(clean)
            matched_trick = cognitive.match_trick(clean)
            if matched_trick is not None:
                triggered_action = matched_trick["action"]

        mode = self.config["mode"]
        system_prompt = build_system_prompt(pet_id, pet_name, state=state, description=description, cognitive=cognitive)
        provider_used = "offline"
        fallback_reason = ""
        reply = ""

        if mode == "gemini":
            try:
                reply = self._call_gemini(system_prompt, clean)
                provider_used = "gemini"
            except (urllib.error.URLError, TimeoutError, ValueError, OSError, KeyError) as exc:
                fallback_reason = f"Gemini indisponível ({exc}); usando modo offline."
        elif mode == "ollama":
            try:
                reply = self._call_ollama(system_prompt, clean)
                provider_used = "ollama"
            except (urllib.error.URLError, TimeoutError, ValueError, OSError, KeyError) as exc:
                fallback_reason = f"Ollama/local indisponível ({exc}); usando modo offline."

        if not reply:
            if learned_facts:
                k, v = learned_facts[0]
                if k == "apelido":
                    reply = f"Prazer oficial, {v}! Gravei seu nome no meu hipocampo de 1.244 neurônios!"
                else:
                    reply = f"Anotado no meu hipocampo: você curte '{v}'! Vou lembrar disso."
            elif matched_trick is not None:
                reply = matched_trick["response"]
            else:
                reply = offline_reply(pet_id, pet_name, clean, state=state, custom_phrases=custom_phrases, cognitive=cognitive)

        self.history.append({"role": "user", "text": clean})
        self.history.append({"role": "assistant", "text": reply})
        if len(self.history) > MAX_HISTORY * 2:
            self.history = self.history[-(MAX_HISTORY * 2):]

        return {
            "reply": reply,
            "provider": provider_used,
            "fallback_reason": fallback_reason,
            "triggered_action": triggered_action,
        }
