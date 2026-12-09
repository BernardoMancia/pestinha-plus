from __future__ import annotations

import time
from pathlib import Path

from ..store import read_json, write_json

SHOP_REMOVED = True
STARTING_COINS = 0

EVENT_COINS: dict[str, int] = {}

NOTEBOOK_THEMES: dict[str, dict] = {
    "classic": {
        "nome": "Clássico Grafite",
        "shell_top": "#5d6165",
        "shell_bot": "#3b3e41",
        "accent": "#63e56f",
        "base": "#d9dcdf",
    },
    "cyberpunk": {
        "nome": "Cyber Neon",
        "shell_top": "#231942",
        "shell_bot": "#120c24",
        "accent": "#00e5ff",
        "base": "#ff2a85",
    },
    "retro": {
        "nome": "Retro Terminal",
        "shell_top": "#1c2b1e",
        "shell_bot": "#0e1710",
        "accent": "#8cff66",
        "base": "#b8b39a",
    },
    "gold": {
        "nome": "Edição Ouro",
        "shell_top": "#8c6d1f",
        "shell_bot": "#4a380d",
        "accent": "#ffd54f",
        "base": "#f3d98b",
    },
    "pastel": {
        "nome": "Pastel Kawaii",
        "shell_top": "#7e6bc4",
        "shell_bot": "#564592",
        "accent": "#ff9ebb",
        "base": "#f7e8f0",
    },
    "aurora": {
        "nome": "Aurora Boreal",
        "shell_top": "#143a4d",
        "shell_bot": "#0a1d2e",
        "accent": "#64ffda",
        "base": "#b2ebf2",
    },
    "vaporwave": {
        "nome": "Vaporwave Synth",
        "shell_top": "#4a1942",
        "shell_bot": "#1e1036",
        "accent": "#ff71ce",
        "base": "#01cdfe",
    },
}

SHOP_ITEMS: list[dict] = [
    {
        "id": "treat",
        "nome": "Petisco Arremessável",
        "categoria": "brinquedo",
        "preco": 0,
        "icone": "treat",
        "descricao": "Petiscos dourados ilimitados disponíveis o tempo todo na Mochila.",
        "inventory_item": "treat",
        "repeatable": True,
    },
    {
        "id": "laser",
        "nome": "Ponteiro Laser",
        "categoria": "brinquedo",
        "preco": 0,
        "icone": "laser",
        "descricao": "Ponteiro Laser físico liberado na Mochila para o pet caçar.",
        "inventory_item": "laser",
    },
    {
        "id": "music_box",
        "nome": "Caixa de Música Portátil",
        "categoria": "brinquedo",
        "preco": 0,
        "icone": "musicbox",
        "descricao": "Caixa de Música polifônica portátil liberada na Mochila.",
        "inventory_item": "music_box",
    },
    {
        "id": "guarda_chuva",
        "nome": "Guarda-Chuva Climático",
        "categoria": "clima",
        "preco": 0,
        "icone": "weather",
        "descricao": "O pet abre guarda-chuva estiloso sempre que chover na sua cidade.",
    },
    {
        "id": "cachecol",
        "nome": "Cachecol de Inverno",
        "categoria": "clima",
        "preco": 0,
        "icone": "weather",
        "descricao": "Mantém o pet quentinho com cachecol animado quando estiver frio.",
    },
    {
        "id": "notebook_retro",
        "nome": "Tema Notebook: Retro Terminal",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "terminal",
        "descricao": "Visual fósforo verde retrô no notebook do pet.",
        "notebook_theme": "retro",
    },
    {
        "id": "notebook_cyber",
        "nome": "Tema Notebook: Cyber Neon",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "work",
        "descricao": "Carcaça roxa com brilho ciano/magenta no notebook PetOS.",
        "notebook_theme": "cyberpunk",
    },
    {
        "id": "notebook_pastel",
        "nome": "Tema Notebook: Pastel Kawaii",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "sparkles",
        "descricao": "Visual lilás e rosa suave no notebook do pet.",
        "notebook_theme": "pastel",
    },
    {
        "id": "notebook_aurora",
        "nome": "Tema Notebook: Aurora Boreal",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "sparkles",
        "descricao": "Tons árticos verde-menta e azul profundo no notebook PetOS.",
        "notebook_theme": "aurora",
    },
    {
        "id": "notebook_vaporwave",
        "nome": "Tema Notebook: Vaporwave Synth",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "sparkles",
        "descricao": "Visual retrô neon rosa e ciano synthwave no notebook PetOS.",
        "notebook_theme": "vaporwave",
    },
    {
        "id": "efeito_estelar",
        "nome": "Efeito Partículas Estelares",
        "categoria": "especial",
        "preco": 0,
        "icone": "sparkles",
        "descricao": "Adiciona chuva de estrelas douradas nas vitórias e na mochila.",
    },
    {
        "id": "notebook_gold",
        "nome": "Tema Notebook: Edição Ouro",
        "categoria": "tema_notebook",
        "preco": 0,
        "icone": "sparkles",
        "descricao": "Notebook dourado de colecionador para o seu companheiro.",
        "notebook_theme": "gold",
    },
]

SHOP_ITEMS_BY_ID = {item["id"]: item for item in SHOP_ITEMS}
ALL_UNLOCKED_SHOP_IDS = [item["id"] for item in SHOP_ITEMS]


class PetShopState:
    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.coins: int = 0
        self.total_earned: int = 0
        self.owned_items: list[str] = list(ALL_UNLOCKED_SHOP_IDS)
        self.notebook_theme: str = "classic"
        self.treats_stock: int = 999
        self.extras_enabled: dict[str, bool] = {
            "guarda_chuva": True,
            "cachecol": True,
            "efeito_estelar": True,
        }
        self.history: list[dict] = []
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        self.coins = max(0, int(data.get("coins", 0) or 0))
        self.total_earned = max(self.coins, int(data.get("total_earned", self.coins) or self.coins))
        self.owned_items = list(ALL_UNLOCKED_SHOP_IDS)
        theme = str(data.get("notebook_theme", "classic") or "classic")
        self.notebook_theme = theme if theme in NOTEBOOK_THEMES else "classic"
        self.treats_stock = 999
        raw_extras = data.get("extras_enabled")
        if isinstance(raw_extras, dict):
            for k in ("guarda_chuva", "cachecol", "efeito_estelar"):
                if k in raw_extras:
                    self.extras_enabled[k] = bool(raw_extras[k])
        hist = data.get("history")
        if isinstance(hist, list):
            self.history = [dict(h) for h in hist[-40:] if isinstance(h, dict)]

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
            "version": 2,
            "shop_removed": True,
            "coins": self.coins,
            "total_earned": self.total_earned,
            "owned_items": list(ALL_UNLOCKED_SHOP_IDS),
            "notebook_theme": self.notebook_theme,
            "treats_stock": 999,
            "extras_enabled": dict(self.extras_enabled),
            "history": list(self.history[-40:]),
        }

    def has_item(self, item_id: str) -> bool:
        if item_id in self.extras_enabled:
            return bool(self.extras_enabled[item_id])
        return item_id in SHOP_ITEMS_BY_ID

    def set_extra_enabled(self, item_id: str, enabled: bool) -> bool:
        if item_id not in self.extras_enabled:
            return False
        flag = bool(enabled)
        if self.extras_enabled[item_id] != flag:
            self.extras_enabled[item_id] = flag
            self.dirty = True
        return flag

    def owned_notebook_themes(self) -> list[str]:
        return list(NOTEBOOK_THEMES.keys())

    def earn(self, event_name: str, count: int = 1, bonus: int = 0) -> int:
        return 0

    def buy(self, item_id: str, inventory=None) -> dict:
        item = SHOP_ITEMS_BY_ID.get(item_id)
        if item is None:
            return {"ok": False, "message": f"Item desconhecido: {item_id}", "coins": self.coins}
        if item.get("inventory_item") and inventory is not None:
            inventory.grant(item["inventory_item"])
        if item.get("notebook_theme"):
            self.notebook_theme = str(item["notebook_theme"])
            self.dirty = True
            return {
                "ok": True,
                "item": dict(item),
                "coins": self.coins,
                "message": f"Tema '{item['nome']}' aplicado gratuitamente!",
            }
        if item_id in self.extras_enabled:
            self.extras_enabled[item_id] = not self.extras_enabled[item_id]
            self.dirty = True
            st = "ativado" if self.extras_enabled[item_id] else "desativado"
            return {
                "ok": True,
                "item": dict(item),
                "coins": self.coins,
                "message": f"'{item['nome']}' {st}!",
            }
        self.history.append({"ts": round(time.time(), 2), "item": item_id, "nome": item["nome"], "preco": 0})
        self.history = self.history[-40:]
        self.dirty = True
        return {
            "ok": True,
            "item": dict(item),
            "coins": self.coins,
            "message": f"'{item['nome']}' já está 100% liberado!",
        }

    def equip_notebook_theme(self, theme_id: str) -> bool:
        if theme_id not in NOTEBOOK_THEMES:
            return False
        self.notebook_theme = theme_id
        self.dirty = True
        return True

    def consume_treat(self) -> bool:
        self.treats_stock = 999
        return True

    def catalog_status(self) -> list[dict]:
        rows = []
        for item in SHOP_ITEMS:
            iid = item["id"]
            equipped = bool(item.get("notebook_theme") and self.notebook_theme == item["notebook_theme"])
            if iid in self.extras_enabled:
                equipped = bool(self.extras_enabled[iid])
            rows.append({
                **item,
                "preco": 0,
                "owned": True,
                "can_buy": True,
                "equipped": equipped,
            })
        return rows


def merge_shop_dicts(a: dict, b: dict) -> dict:
    sa = PetShopState(raw=a if isinstance(a, dict) else {})
    sb = PetShopState(raw=b if isinstance(b, dict) else {})
    out = PetShopState(raw=sa.to_dict())
    out.coins = max(sa.coins, sb.coins)
    out.total_earned = max(sa.total_earned, sb.total_earned, out.coins)
    out.treats_stock = 999
    if sb.notebook_theme != "classic" and sa.notebook_theme == "classic":
        out.notebook_theme = sb.notebook_theme
    for k in out.extras_enabled:
        out.extras_enabled[k] = bool(sa.extras_enabled.get(k, True) or sb.extras_enabled.get(k, True))
    seen = {(h.get("ts"), h.get("item")) for h in out.history}
    for h in sb.history:
        sig = (h.get("ts"), h.get("item"))
        if sig not in seen:
            seen.add(sig)
            out.history.append(dict(h))
    out.history.sort(key=lambda r: float(r.get("ts", 0.0)))
    out.history = out.history[-40:]
    return out.to_dict()
