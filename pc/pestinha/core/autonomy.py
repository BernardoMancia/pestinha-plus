from __future__ import annotations

import random
from datetime import datetime

_PROTECTED_ACCESSORIES = frozenset({
    "jetpack",
    "gravata",
    "elmo_viking",
    "laco",
    "barba",
    "faixa",
    "colar_pizza",
    "juba_neon",
    "coleira_goodboy",
    "chapeu_chef",
    "chifres_dragao",
})

AUTONOMY_LEVELS = ("full", "balanced", "manual")
AUTONOMY_LABELS = {
    "full": "Autonomia 100% Plena (Padrão)",
    "balanced": "Equilibrada",
    "manual": "Manual",
}


def normalize_autonomy_level(raw: str | None) -> str:
    val = str(raw or "full").strip().lower()
    return val if val in AUTONOMY_LEVELS else "full"


class AutonomyEngine:
    def __init__(self):
        self.last_wardrobe_at: float = 0.0
        self.last_anim_at: float = 0.0
        self.last_card_at: float = 0.0
        self.last_petos_at: float = 0.0
        self.last_suggest_at: float = 0.0
        self.last_free_expr_at: float = 0.0
        self.last_forge_at: float = 0.0
        self._recent_wardrobe_change: tuple[float, str, str] | None = None

    def should_trigger_free_expression(
        self,
        now_mono: float,
        *,
        level: str = "full",
        initiative_mode: str = "equilibrado",
        asleep: bool = False,
        blocked: bool = False,
        focus_active: bool = False,
        agency_hz: float = 0.0,
        rng=None,
    ) -> bool:
        lvl = normalize_autonomy_level(level)
        if lvl == "manual" or asleep or blocked or focus_active:
            return False
        from .expression_planner import INITIATIVE_INTERVAL_S, normalize_initiative_mode
        mode = normalize_initiative_mode(initiative_mode)
        gap = float(INITIATIVE_INTERVAL_S.get(mode, 78.0))
        if lvl == "balanced":
            gap *= 1.65
        if (now_mono - self.last_free_expr_at) < gap:
            return False
        r = rng or random
        chance = 0.45 + min(0.45, max(0.0, float(agency_hz)) / 22.0)
        if mode == "caotico":
            chance = min(0.95, chance + 0.28)
        elif mode == "tagarela":
            chance = min(0.88, chance + 0.16)
        if r.random() < chance:
            self.last_free_expr_at = now_mono
            return True
        return False

    def note_manual_wardrobe_override(self, now_mono: float, cognitive=None, context_key: str = ""):
        if self._recent_wardrobe_change is None:
            return
        changed_at, item_id, prev_ctx = self._recent_wardrobe_change
        if (now_mono - changed_at) <= 45.0 and cognitive is not None and hasattr(cognitive, "record_contextual_feedback"):
            cognitive.record_contextual_feedback(prev_ctx or context_key or "wardrobe", f"acc:{item_id}", -0.75)
        self._recent_wardrobe_change = None

    def decide_wardrobe_action(
        self,
        now_mono: float,
        *,
        level: str = "full",
        wardrobe_locked: bool = False,
        unlocked_accessories: list[str] | tuple[str, ...] = (),
        equipped_accessories: list[str] | tuple[str, ...] = (),
        owned_themes: list[str] | tuple[str, ...] = (),
        current_theme: str = "classic",
        weather_mood: str = "",
        activity: str = "IDLE",
        emotion: str = "observando",
        asleep: bool = False,
        audio_groove: float = 0.0,
        hour: int | None = None,
        cognitive=None,
        min_gap_s: float = 150.0,
        rng=None,
    ) -> dict | None:
        lvl = normalize_autonomy_level(level)
        if lvl != "full" or wardrobe_locked:
            return None
        if now_mono - self.last_wardrobe_at < max(15.0, float(min_gap_s)):
            return None
        r = rng or random
        unlocked = set(unlocked_accessories or ())
        equipped = set(equipped_accessories or ())
        themes = set(owned_themes or ())
        hr = datetime.now().hour if hour is None else int(hour)
        act = str(activity or "IDLE").upper()
        ctx_key = f"wardrobe|{act.lower()}"

        if asleep:
            heavy = [a for a in ("coroa", "elmo_viking", "chapeu_mago", "cartola", "pirata", "oculos_escuros", "fone_gamer", "jetpack") if a in equipped]
            if heavy:
                pick = heavy[0]
                self.last_wardrobe_at = now_mono
                return {"kind": "unequip_accessory", "item": pick, "reason": "sleep_comfort", "comment": ""}
            return None

        desired_acc: list[tuple[str, str]] = []
        desired_theme: str = ""

        if weather_mood in ("hot",) and "oculos_escuros" in unlocked:
            desired_acc.append(("oculos_escuros", "Dia ensolarado! Vou botar meus óculos escuros!"))
        if audio_groove >= 0.30 or act in ("GAMING", "MUSIC"):
            if "fone_gamer" in unlocked:
                desired_acc.append(("fone_gamer", "Bora colocar o fone gamer pra curtir no estilo!"))
        if act in ("PROGRAMMING", "DESIGNING", "WORK"):
            if "oculos_neural" in unlocked:
                desired_acc.append(("oculos_neural", "Modo super foco neural ativado! Óculos Neural equipado!"))
            elif "oculos" in unlocked:
                desired_acc.append(("oculos", "Modo foco ativado! Vou colocar meus óculos."))
            if "retro" in themes and current_theme != "retro":
                desired_theme = "retro"
        if hr >= 21 or hr < 5:
            if "halo_sinaptico" in unlocked:
                desired_acc.append(("halo_sinaptico", "Minhas sinapses brilham à noite! Halo Sináptico ativado!"))
            elif "aura_neon" in unlocked:
                desired_acc.append(("aura_neon", "Clima noturno pede minha aura neon!"))
            elif "chapeu_mago" in unlocked:
                desired_acc.append(("chapeu_mago", "Madrugada mística! Chapéu de mago equipado!"))
            if "cyberpunk" in themes and current_theme != "cyberpunk":
                desired_theme = "cyberpunk"
        if emotion == "feliz":
            if "halo_sinaptico" in unlocked:
                desired_acc.append(("halo_sinaptico", "Tô radiante hoje! Vou acender meu Halo Sináptico!"))
            elif "coroa" in unlocked:
                desired_acc.append(("coroa", "Tô feliz demais hoje, mereço usar minha coroa!"))
            elif "capa" in unlocked:
                desired_acc.append(("capa", "Energia lá em cima! Hora da capa heroica!"))

        if desired_theme and r.random() < 0.55:
            self.last_wardrobe_at = now_mono
            return {
                "kind": "notebook_theme",
                "item": desired_theme,
                "reason": "context_style",
                "comment": f"Troquei o visual do meu Notebook PetOS pro tema {desired_theme}!",
            }

        for acc_id, msg in desired_acc:
            if acc_id in equipped:
                continue
            if cognitive is not None and hasattr(cognitive, "contextual_score"):
                if cognitive.contextual_score(ctx_key, f"acc:{acc_id}") < -0.35:
                    continue
            if len(equipped) >= 4:
                removable = [a for a in equipped if a not in _PROTECTED_ACCESSORIES]
                if removable:
                    self.last_wardrobe_at = now_mono
                    return {"kind": "unequip_accessory", "item": removable[0], "reason": "declutter", "comment": ""}
            self.last_wardrobe_at = now_mono
            self._recent_wardrobe_change = (now_mono, acc_id, ctx_key)
            return {"kind": "equip_accessory", "item": acc_id, "reason": "context_style", "comment": msg}

        if len(equipped) >= 3 and r.random() < 0.25:
            removable = [a for a in equipped if a not in {d[0] for d in desired_acc} and a not in _PROTECTED_ACCESSORIES]
            if removable:
                pick = r.choice(removable)
                self.last_wardrobe_at = now_mono
                return {"kind": "unequip_accessory", "item": pick, "reason": "style_refresh", "comment": ""}
        return None

    def decide_spontaneous_action(
        self,
        now_mono: float,
        *,
        level: str = "full",
        emotion: str = "observando",
        energy: float = 0.8,
        hunger: float = 0.2,
        treats_stock: int = 0,
        treat_locked: bool = False,
        asleep: bool = False,
        blocked: bool = False,
        at_desk: bool = False,
        coins: int = 0,
        receptivity: float = 0.65,
        motor_rates: dict | None = None,
        pool_rates: dict | None = None,
        cards_enabled: bool = True,
        card_active: bool = False,
        cognitive=None,
        anim_gap_s: float = 42.0,
        card_gap_s: float = 720.0,
        petos_gap_s: float = 420.0,
        rng=None,
    ) -> dict | None:
        lvl = normalize_autonomy_level(level)
        if lvl == "manual" or asleep or blocked:
            return None
        r = rng or random
        motors = motor_rates or {}
        pools = pool_rates or {}

        if hunger >= 0.65 and treats_stock > 0 and not treat_locked:
            return {"kind": "eat_treat", "reason": "hungry_self_care"}

        if cognitive is not None and hasattr(cognitive, "pop_unshared_dream") and not at_desk and energy >= 0.45:
            de = getattr(cognitive, "dream_engine", None)
            has_unshared = bool(de and any(not d.get("shared", False) for d in de.dreams))
            if has_unshared and (now_mono - self.last_anim_at >= 12.0):
                dream = cognitive.pop_unshared_dream()
                if dream:
                    self.last_anim_at = now_mono
                    return {"kind": "share_dream", "dream": dream, "reason": "wake_dream_replay"}

        owner_budget = 1.0
        owner_state = "relaxado"
        if cognitive is not None and getattr(cognitive, "owner_model", None) is not None:
            owner_budget = float(getattr(cognitive.owner_model, "intrusion_budget", 0.72))
            owner_state = str(getattr(cognitive.owner_model, "state", "relaxado"))

        if energy < 0.28 and (now_mono - self.last_anim_at >= 22.0):
            self.last_anim_at = now_mono
            return {"kind": "living_anim", "anim": "nod_off", "duration": 2.4, "reason": "drowsy"}

        effective_card_gap = float(card_gap_s) * (1.0 if lvl == "full" else 1.55)
        if owner_state in ("focado", "estressado"):
            effective_card_gap *= 1.6
        if (
            cards_enabled
            and not card_active
            and not at_desk
            and energy >= 0.35
            and receptivity >= 0.32
            and owner_budget >= 0.28
            and emotion not in ("triste", "bravo", "assustado", "dramatico")
            and (now_mono - self.last_card_at) >= effective_card_gap
        ):
            curiosity_drive = (
                float(pools.get("CURIOSITY_NET", 0.0))
                + float(pools.get("SEMANTIC", 0.0))
                + float(pools.get("DOPAMINE", 0.0))
                + float(pools.get("OXYTOCIN", 0.0)) * 0.6
                + float(pools.get("GOAL_EXEC", 0.0)) * 0.5
            ) / 55.0
            prob = min(0.65, (0.18 + 0.30 * receptivity + 0.18 * curiosity_drive) * owner_budget * (1.15 if lvl == "full" else 0.7))
            if r.random() < prob:
                self.last_card_at = now_mono
                return {"kind": "interactive_card", "reason": "autonomous_social"}

        if (now_mono - self.last_anim_at) >= float(anim_gap_s) and not at_desk:
            candidates = ["wave_hello", "wiggle_excite", "curious_tilt", "joy_bounce", "stretch_yawn"]
            if emotion == "feliz" or float(motors.get("CELEBRATE", 0.0)) >= 4.0 or float(motors.get("IDEA_SPARK", 0.0)) >= 4.5:
                candidates.append("celebrate")
            if float(motors.get("SOOTHE_CALM", 0.0)) >= 4.5 or owner_state == "estressado" or float(pools.get("MELATONIN", 0.0)) >= 6.0:
                chosen = "stretch_yawn"
            elif float(motors.get("STRETCH_YAWN", 0.0)) >= 3.5 or energy < 0.45:
                chosen = "stretch_yawn"
            elif float(motors.get("EXPLORE_PEEK", 0.0)) >= 4.5 or float(motors.get("THINK_DEEP", 0.0)) >= 4.5 or emotion == "curioso":
                chosen = "curious_tilt"
            elif float(motors.get("BOUNCE_JOY", 0.0)) >= 4.5 or float(motors.get("BOND_NUZZLE", 0.0)) >= 4.5 or emotion == "feliz":
                chosen = cognitive.preferred_anim(["joy_bounce", "celebrate", "wiggle_excite"]) if cognitive is not None and hasattr(cognitive, "preferred_anim") else "joy_bounce"
            else:
                chosen = cognitive.preferred_anim(candidates) if cognitive is not None and hasattr(cognitive, "preferred_anim") else r.choice(candidates)
            if r.random() < ((0.45 if lvl == "full" else 0.28) * max(0.45, owner_budget)):
                self.last_anim_at = now_mono
                return {"kind": "living_anim", "anim": chosen, "duration": 1.8, "reason": "expressive_life"}

        if (
            lvl == "full"
            and not at_desk
            and energy >= 0.45
            and receptivity >= 0.40
            and (now_mono - self.last_petos_at) >= float(petos_gap_s)
        ):
            if r.random() < 0.28:
                self.last_petos_at = now_mono
                app_choice = r.choice(("weather", "health", "studio", "markets"))
                return {"kind": "petos_check", "app": app_choice, "reason": "autonomous_curiosity"}

        if lvl == "full" and coins >= 60 and (now_mono - self.last_suggest_at) >= 1800.0 and receptivity >= 0.5:
            if r.random() < 0.12:
                self.last_suggest_at = now_mono
                return {"kind": "shop_suggestion", "coins": coins, "reason": "friendly_hint"}

        return None
