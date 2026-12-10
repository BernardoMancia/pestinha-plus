from __future__ import annotations

import random
import time
from pathlib import Path

from ..store import read_json, write_json

ITEM_CATALOG: dict[str, dict] = {
    "ball": {
        "nome": "Bolinha de Tênis",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": True,
        "icone": "ball",
        "descricao": "Bolinha física para chutar, arremessar e guardar na mochila.",
    },
    "notebook": {
        "nome": "Notebook PetOS",
        "categoria": "computador",
        "starter": True,
        "default_out": True,
        "icone": "work",
        "descricao": "Computador pessoal do pet com Jornal PT-BR, Saúde, Clima, Cotações, Foco e Estúdio.",
    },
    "jetpack": {
        "nome": "Jetpack Voador",
        "categoria": "equipamento",
        "starter": True,
        "default_out": False,
        "icone": "jetpack",
        "descricao": "Propulsores duplos para voar pela tela e cruzar monitores.",
    },
    "laser": {
        "nome": "Ponteiro Laser",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "laser",
        "descricao": "Ponto luminoso perseguível que corre pela tela para o pet caçar.",
    },
    "music_box": {
        "nome": "Caixa de Música",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "musicbox",
        "descricao": "Mini caixa portátil que toca melodias polifônicas compostas pelo pet.",
    },
    "treat": {
        "nome": "Petisco Arremessável",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "treat",
        "descricao": "Biscoito físico ilimitado para jogar na tela: o pet corre para pegar e comer.",
    },
    "yarn_ball": {
        "nome": "Novelo de Lã Mágico",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "ball",
        "descricao": "Novelo colorido que desenrola um fio elástico pela tela enquanto o pet empurra e puxa.",
    },
    "bubble_wand": {
        "nome": "Varinha de Bolhas",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "sparkles",
        "descricao": "Sopra bolhas de sabão iridescentes que você e o pet podem estourar na tela.",
    },
    "paper_plane": {
        "nome": "Aviãozinho de Papel",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "jetpack",
        "descricao": "Aviãozinho aerodinâmico que plana fazendo loopings entre monitores.",
    },
    "rubber_duck": {
        "nome": "Patinho de Borracha Dev",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "fun",
        "descricao": "Faz quack sonoro ao apertar e ajuda o pet no modo rubber-duck debugging!",
    },
    "disco_ball": {
        "nome": "Globo de Festa Neon",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "musicbox",
        "descricao": "Desce do topo da tela projetando feixes neon giratórios para festas e danças.",
    },
    "sketchpad": {
        "nome": "Lousa de Desenho",
        "categoria": "criativo",
        "starter": True,
        "default_out": False,
        "icone": "studio",
        "descricao": "Mini lousa onde o pet desenha pixel-art, rabiscos e recados ao vivo com você.",
    },
    "trampoline": {
        "nome": "Cama Elástica",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "fun",
        "descricao": "Trampolim elástico no chão da tela para o pet e os brinquedos darem mortais no ar.",
    },
    "magic_dice": {
        "nome": "Dado Mágico do Destino",
        "categoria": "brinquedo",
        "starter": True,
        "default_out": False,
        "icone": "magic",
        "descricao": "Dado físico arremessável que sorteia desafios, previsões e ideias malucas.",
    },
}

EXTRA_TOY_IDS: tuple[str, ...] = (
    "yarn_ball",
    "bubble_wand",
    "paper_plane",
    "rubber_duck",
    "disco_ball",
    "sketchpad",
    "trampoline",
    "magic_dice",
)

AUTONOMY_MIN_GAP_S = 28.0
BALL_STOW_IDLE_S = 75.0
NOTEBOOK_STOW_IDLE_S = 90.0
TOY_STOW_IDLE_S = 55.0
LASER_MAX_SESSION_S = 26.0
LASER_COOLDOWN_S = 240.0


class PetInventory:
    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.items: dict[str, dict] = {}
        self.last_autonomous_at: float = 0.0
        self._laser_cooldown_until: float = 0.0
        self.total_auto_actions: int = 0
        self.dirty: bool = False
        self._init_defaults()
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _init_defaults(self):
        self.items = {}
        for item_id, meta in ITEM_CATALOG.items():
            self.items[item_id] = {
                "owned": True,
                "out": bool(meta["default_out"]),
                "locked": False,
                "uses": 0,
                "last_changed": 0.0,
            }

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        raw_items = data.get("items")
        if isinstance(raw_items, dict):
            for item_id, meta in ITEM_CATALOG.items():
                rec = raw_items.get(item_id)
                if not isinstance(rec, dict):
                    continue
                raw_lc = rec.get("last_changed")
                self.items[item_id] = {
                    "owned": True,
                    "out": bool(rec.get("out", meta["default_out"])),
                    "locked": bool(rec.get("locked", False)),
                    "uses": max(0, int(rec.get("uses", 0) or 0)),
                    "last_changed": float(raw_lc) if raw_lc is not None else 0.0,
                }
        self.total_auto_actions = max(0, int(data.get("total_auto_actions", 0) or 0))

    def load(self):
        if self.path is None:
            return
        self._init_defaults()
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
            "version": 2,
            "all_unlocked": True,
            "total_auto_actions": self.total_auto_actions,
            "items": {k: dict(v) for k, v in self.items.items()},
        }

    def is_owned(self, item_id: str) -> bool:
        return item_id in self.items

    def is_out(self, item_id: str) -> bool:
        rec = self.items.get(item_id)
        return bool(rec and rec["out"])

    def is_locked(self, item_id: str) -> bool:
        rec = self.items.get(item_id)
        return bool(rec and rec["locked"])

    def grant(self, item_id: str) -> bool:
        if item_id not in self.items:
            return False
        if not self.items[item_id]["owned"]:
            self.items[item_id]["owned"] = True
            self.dirty = True
            return True
        return False

    def set_locked(self, item_id: str, locked: bool) -> bool:
        if item_id not in self.items:
            return False
        flag = bool(locked)
        if self.items[item_id]["locked"] != flag:
            self.items[item_id]["locked"] = flag
            self.dirty = True
        return flag

    def set_out(self, item_id: str, out: bool, now_wall: float | None = None, auto: bool = False) -> bool:
        rec = self.items.get(item_id)
        if rec is None:
            return False
        if auto and rec["locked"]:
            return False
        flag = bool(out)
        ts = round(time.time() if now_wall is None else float(now_wall), 2)
        if rec["out"] != flag:
            rec["out"] = flag
            rec["last_changed"] = ts
            if flag:
                rec["uses"] = int(rec.get("uses", 0)) + 1
            elif item_id == "laser":
                self._laser_cooldown_until = time.monotonic() + LASER_COOLDOWN_S
            if auto:
                self.total_auto_actions += 1
            self.dirty = True
            return True
        if now_wall is not None and ts > float(rec.get("last_changed", 0.0)):
            rec["last_changed"] = ts
            self.dirty = True
        return False

    def catalog_status(self) -> list[dict]:
        rows: list[dict] = []
        for item_id, meta in ITEM_CATALOG.items():
            rec = self.items[item_id]
            rows.append({
                "id": item_id,
                **meta,
                "owned": True,
                "out": bool(rec["out"]),
                "locked": bool(rec["locked"]),
                "uses": int(rec["uses"]),
                "last_changed": float(rec["last_changed"]),
            })
        return rows

    def decide_action(
        self,
        now_mono: float,
        *,
        emotion: str = "observando",
        energy: float = 0.8,
        hunger: float = 0.2,
        treats_stock: int = 99,
        audio_groove: float = 0.0,
        asleep: bool = False,
        at_desk: bool = False,
        focus_active: bool = False,
        ball_idle_s: float = 0.0,
        notebook_idle_s: float = 0.0,
        music_box_idle_s: float = 0.0,
        laser_idle_s: float = 0.0,
        extra_idle_s: dict[str, float] | None = None,
        mischief_count: int = 0,
        notebook_task_pending: bool = False,
        jetpack_equipped: bool = False,
        autonomy_level: str = "full",
        cognitive=None,
        allow_autonomy: bool = True,
        min_gap_s: float = AUTONOMY_MIN_GAP_S,
        rng=None,
    ) -> dict | None:
        if not allow_autonomy or autonomy_level == "manual":
            return None
        if self.is_out("laser") and not self.is_locked("laser") and laser_idle_s >= LASER_MAX_SESSION_S:
            self.last_autonomous_at = now_mono
            self._laser_cooldown_until = now_mono + LASER_COOLDOWN_S
            return {"action": "stow", "item": "laser", "reason": "laser_session_done"}
        if now_mono - self.last_autonomous_at < max(5.0, float(min_gap_s)):
            return None
        r = rng or random

        if hunger >= 0.65 and not asleep and not self.is_out("treat") and not self.is_locked("treat"):
            self.last_autonomous_at = now_mono
            return {"action": "take", "item": "treat", "reason": "hungry_self_care"}

        if notebook_task_pending or focus_active:
            if not self.is_out("notebook") and not self.is_locked("notebook"):
                self.last_autonomous_at = now_mono
                return {"action": "take", "item": "notebook", "reason": "petos_task"}
            return None

        if asleep or energy < 0.22:
            stow_order = ("laser", "disco_ball", "bubble_wand", "paper_plane", "yarn_ball",
                          "trampoline", "magic_dice", "rubber_duck", "sketchpad", "music_box", "ball", "notebook")
            for item_id in stow_order:
                if self.is_out(item_id) and not self.is_locked(item_id):
                    if item_id == "notebook" and at_desk:
                        continue
                    self.last_autonomous_at = now_mono
                    return {"action": "stow", "item": item_id, "reason": "sleep_tidy"}
            if jetpack_equipped and not self.is_locked("jetpack"):
                self.last_autonomous_at = now_mono
                return {"action": "stow", "item": "jetpack", "reason": "sleep_tidy"}
            return None

        if isinstance(extra_idle_s, dict):
            for tid in EXTRA_TOY_IDS:
                if self.is_out(tid) and not self.is_locked(tid) and float(extra_idle_s.get(tid, 0.0)) >= TOY_STOW_IDLE_S * 1.4:
                    self.last_autonomous_at = now_mono
                    return {"action": "stow", "item": tid, "reason": "idle_toy"}

        if self.is_out("music_box") and not self.is_locked("music_box") and music_box_idle_s >= TOY_STOW_IDLE_S * 1.5:
            self.last_autonomous_at = now_mono
            return {"action": "stow", "item": "music_box", "reason": "idle_toy"}

        if self.is_out("ball") and not self.is_locked("ball") and ball_idle_s >= BALL_STOW_IDLE_S:
            if emotion in ("observando", "contente", "triste", "entediado") or r.random() < 0.65:
                self.last_autonomous_at = now_mono
                return {"action": "stow", "item": "ball", "reason": "idle_ball"}

        if self.is_out("notebook") and not self.is_locked("notebook") and not at_desk and notebook_idle_s >= NOTEBOOK_STOW_IDLE_S:
            if r.random() < 0.6:
                self.last_autonomous_at = now_mono
                return {"action": "stow", "item": "notebook", "reason": "idle_notebook"}

        if mischief_count >= 2 and r.random() < 0.5:
            self.last_autonomous_at = now_mono
            return {"action": "tidy_notes", "item": "notes", "reason": "tidy_mess"}

        if audio_groove >= 0.35:
            if not self.is_out("disco_ball") and not self.is_locked("disco_ball") and r.random() < 0.45:
                self.last_autonomous_at = now_mono
                return {"action": "take", "item": "disco_ball", "reason": "party_groove"}
            if not self.is_out("music_box") and not self.is_locked("music_box") and r.random() < 0.55:
                self.last_autonomous_at = now_mono
                return {"action": "take", "item": "music_box", "reason": "music_vibe"}

        active_toys_count = sum(1 for k in ITEM_CATALOG if k not in ("notebook", "jetpack") and self.is_out(k))
        playful_moods = ("feliz", "curioso", "contente", "empolgado", "inspirado", "travesso", "orgulhoso", "apaixonado")
        if (
            autonomy_level == "full"
            and emotion in playful_moods
            and energy >= 0.50
            and not jetpack_equipped
            and not self.is_locked("jetpack")
            and r.random() < 0.24
        ):
            self.last_autonomous_at = now_mono
            return {"action": "take", "item": "jetpack", "reason": "jetpack_adventure"}
        if emotion in playful_moods and energy >= 0.40 and active_toys_count < 3:
            candidates: list[str] = []
            for tid in ("ball", "music_box", "yarn_ball", "bubble_wand", "paper_plane",
                        "rubber_duck", "disco_ball", "sketchpad", "trampoline", "magic_dice", "notebook"):
                if not self.is_out(tid) and not self.is_locked(tid):
                    candidates.append(tid)
            if not self.is_out("laser") and not self.is_locked("laser") and now_mono >= self._laser_cooldown_until:
                candidates.append("laser")
            if autonomy_level == "full" and not jetpack_equipped and not self.is_locked("jetpack") and energy >= 0.50:
                candidates.append("jetpack")
            if candidates:
                if cognitive is not None and hasattr(cognitive, "contextual_score"):
                    filtered = [c for c in candidates if cognitive.contextual_score("backpack_item", c) > -0.45]
                    if filtered:
                        candidates = filtered
                chance = 0.56 if autonomy_level == "full" else 0.36
                if r.random() < chance:
                    if cognitive is not None and hasattr(cognitive, "choose_contextual"):
                        chosen = cognitive.choose_contextual("backpack_item", candidates)
                    else:
                        chosen = r.choice(candidates)
                    self.last_autonomous_at = now_mono
                    return {"action": "take", "item": chosen, "reason": "playful_mood"}
        return None


def merge_inventory_dicts(a: dict, b: dict) -> dict:
    ia = PetInventory(raw=a if isinstance(a, dict) else {})
    ib = PetInventory(raw=b if isinstance(b, dict) else {})
    out = PetInventory(raw=ia.to_dict())
    out.total_auto_actions = max(ia.total_auto_actions, ib.total_auto_actions)
    for item_id in ITEM_CATALOG:
        ra = ia.items[item_id]
        rb = ib.items[item_id]
        newer = rb if rb["last_changed"] >= ra["last_changed"] else ra
        out.items[item_id] = {
            "owned": True,
            "out": bool(newer["out"]),
            "locked": bool(newer["locked"]),
            "uses": max(int(ra["uses"]), int(rb["uses"])),
            "last_changed": max(float(ra["last_changed"]), float(rb["last_changed"])),
        }
    return out.to_dict()
