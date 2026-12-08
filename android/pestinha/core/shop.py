from __future__ import annotations

import time
from pathlib import Path

from ..store import read_json, write_json

STARTING_COINS = 50

EVENT_COINS: dict[str, int] = {
    "caress": 2,
    "care": 5,
    "water": 5,
    "task_done": 15,
    "focus_done": 25,
    "news_read": 4,
    "petos_app": 4,
    "item_managed": 3,
    "treat_caught": 5,
    "daily_report": 10,
    "game_win": 20,
    "slingshot_win": 25,
    "bug_caught": 2,
    "jokenpo": 4,
    "cheat_caught": 15,
    "quiz_ok": 8,
    "reflex_ok": 8,
    "joke": 2,
    "trick": 6,
    "mission_done": 30,
    "jetpack_flight": 4,
    "chat": 2,
}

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
}

SHOP_ITEMS: list[dict] = [
    {
        "id": "treat",
        "nome": "Petisco Arremessável",
        "categoria": "brinquedo",
        "preco": 25,
        "icone": "treat",
        "descricao": "Recarga premium de petiscos dourados com bônus de carinho.",
        "inventory_item": "treat",
        "repeatable": True,
    },
    {
        "id": "laser",
        "nome": "Ponteiro Laser",
        "categoria": "brinquedo",
        "preco": 40,
        "icone": "laser",
        "descricao": "Desbloqueia o Ponteiro Laser físico na Mochila para o pet caçar.",
        "inventory_item": "laser",
    },
    {
        "id": "music_box",
        "nome": "Caixa de Música Portátil",
        "categoria": "brinquedo",
        "preco": 60,
        "icone": "musicbox",
        "descricao": "Desbloqueia a Caixa de Música chiptune portátil na Mochila.",
        "inventory_item": "music_box",
    },
    {
        "id": "guarda_chuva",
        "nome": "Guarda-Chuva Climático",
        "categoria": "clima",
        "preco": 35,
        "icone": "weather",
        "descricao": "O pet abre guarda-chuva estiloso sempre que chover na sua cidade.",
    },
    {
        "id": "cachecol",
        "nome": "Cachecol de Inverno",
        "categoria": "clima",
        "preco": 35,
        "icone": "weather",
        "descricao": "Mantém o pet quentinho com cachecol animado quando estiver frio.",
    },
    {
        "id": "notebook_retro",
        "nome": "Tema Notebook: Retro Terminal",
        "categoria": "tema_notebook",
        "preco": 45,
        "icone": "terminal",
        "descricao": "Visual fósforo verde retrô no notebook do pet.",
        "notebook_theme": "retro",
    },
    {
        "id": "notebook_cyber",
        "nome": "Tema Notebook: Cyber Neon",
        "categoria": "tema_notebook",
        "preco": 50,
        "icone": "work",
        "descricao": "Carcaça roxa com brilho ciano/magenta no notebook PetOS.",
        "notebook_theme": "cyberpunk",
    },
    {
        "id": "notebook_pastel",
        "nome": "Tema Notebook: Pastel Kawaii",
        "categoria": "tema_notebook",
        "preco": 50,
        "icone": "sparkles",
        "descricao": "Visual lilás e rosa suave no notebook do pet.",
        "notebook_theme": "pastel",
    },
    {
        "id": "efeito_estelar",
        "nome": "Efeito Partículas Estelares",
        "categoria": "especial",
        "preco": 75,
        "icone": "sparkles",
        "descricao": "Adiciona chuva de estrelas douradas nas vitórias e na mochila.",
    },
    {
        "id": "notebook_gold",
        "nome": "Tema Notebook: Edição Ouro",
        "categoria": "tema_notebook",
        "preco": 90,
        "icone": "coin",
        "descricao": "Notebook dourado de colecionador para o seu companheiro.",
        "notebook_theme": "gold",
    },
]

SHOP_ITEMS_BY_ID = {item["id"]: item for item in SHOP_ITEMS}


class PetShopState:
    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.coins: int = STARTING_COINS
        self.total_earned: int = STARTING_COINS
        self.owned_items: list[str] = ["treat"]
        self.notebook_theme: str = "classic"
        self.treats_stock: int = 5
        self.history: list[dict] = []
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        self.coins = max(0, int(data.get("coins", STARTING_COINS) or 0))
        self.total_earned = max(self.coins, int(data.get("total_earned", self.coins) or self.coins))
        owned = data.get("owned_items")
        if isinstance(owned, list):
            clean = []
            for x in owned:
                sx = str(x)
                if sx in SHOP_ITEMS_BY_ID and sx not in clean:
                    clean.append(sx)
            if "treat" not in clean:
                clean.append("treat")
            self.owned_items = clean
        theme = str(data.get("notebook_theme", "classic") or "classic")
        self.notebook_theme = theme if theme in NOTEBOOK_THEMES else "classic"
        self.treats_stock = max(0, int(data.get("treats_stock", 5) or 0))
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
            "version": 1,
            "coins": self.coins,
            "total_earned": self.total_earned,
            "owned_items": list(self.owned_items),
            "notebook_theme": self.notebook_theme,
            "treats_stock": self.treats_stock,
            "history": list(self.history[-40:]),
        }

    def has_item(self, item_id: str) -> bool:
        return item_id in self.owned_items

    def owned_notebook_themes(self) -> list[str]:
        themes = ["classic"]
        for iid in self.owned_items:
            meta = SHOP_ITEMS_BY_ID.get(iid)
            if meta and meta.get("notebook_theme"):
                tid = str(meta["notebook_theme"])
                if tid in NOTEBOOK_THEMES and tid not in themes:
                    themes.append(tid)
        return themes

    def earn(self, event_name: str, count: int = 1, bonus: int = 0) -> int:
        c = max(0, int(count))
        b = max(0, int(bonus))
        if c == 0 and b == 0:
            return 0
        gain = max(0, EVENT_COINS.get(event_name, 0) * c + b)
        if gain > 0:
            self.coins += gain
            self.total_earned += gain
            self.dirty = True
        return gain

    def buy(self, item_id: str, inventory=None) -> dict:
        item = SHOP_ITEMS_BY_ID.get(item_id)
        if item is None:
            return {"ok": False, "message": f"Item desconhecido: {item_id}", "coins": self.coins}
        repeatable = bool(item.get("repeatable", False))
        if not repeatable and item_id in self.owned_items:
            if item.get("notebook_theme"):
                self.equip_notebook_theme(item["notebook_theme"])
                return {"ok": True, "already_owned": True, "message": f"Tema '{item['nome']}' aplicado!", "coins": self.coins}
            return {"ok": False, "already_owned": True, "message": f"Você já possui '{item['nome']}'.", "coins": self.coins}
        price = int(item["preco"])
        if self.coins < price:
            return {
                "ok": False,
                "message": f"Saldo insuficiente: precisa de {price} Pesticoins (você tem {self.coins}).",
                "coins": self.coins,
            }
        self.coins -= price
        if item_id not in self.owned_items:
            self.owned_items.append(item_id)
        if item_id == "treat":
            self.treats_stock += 5
        if item.get("inventory_item") and inventory is not None:
            inventory.grant(item["inventory_item"])
        if item.get("notebook_theme"):
            self.notebook_theme = item["notebook_theme"]
        self.history.append({"ts": round(time.time(), 2), "item": item_id, "nome": item["nome"], "preco": price})
        self.history = self.history[-40:]
        self.dirty = True
        return {
            "ok": True,
            "item": dict(item),
            "coins": self.coins,
            "message": f"Comprou '{item['nome']}' por {price} Pesticoins!",
        }

    def equip_notebook_theme(self, theme_id: str) -> bool:
        if theme_id not in NOTEBOOK_THEMES:
            return False
        if theme_id != "classic":
            needed = [i["id"] for i in SHOP_ITEMS if i.get("notebook_theme") == theme_id]
            if needed and not any(nid in self.owned_items for nid in needed):
                return False
        self.notebook_theme = theme_id
        self.dirty = True
        return True

    def consume_treat(self) -> bool:
        if self.treats_stock > 0:
            self.treats_stock -= 1
            self.dirty = True
            return True
        return False

    def catalog_status(self) -> list[dict]:
        rows = []
        for item in SHOP_ITEMS:
            owned = item["id"] in self.owned_items
            rows.append({
                **item,
                "owned": owned,
                "can_buy": self.coins >= int(item["preco"]) and (bool(item.get("repeatable")) or not owned),
                "equipped": bool(item.get("notebook_theme") and self.notebook_theme == item["notebook_theme"]),
            })
        return rows


def merge_shop_dicts(a: dict, b: dict) -> dict:
    sa = PetShopState(raw=a if isinstance(a, dict) else {})
    sb = PetShopState(raw=b if isinstance(b, dict) else {})
    out = PetShopState(raw=sa.to_dict())
    out.coins = max(sa.coins, sb.coins)
    out.total_earned = max(sa.total_earned, sb.total_earned, out.coins)
    out.treats_stock = max(sa.treats_stock, sb.treats_stock)
    for item_id in sb.owned_items:
        if item_id not in out.owned_items:
            out.owned_items.append(item_id)
    if sb.notebook_theme != "classic" and sa.notebook_theme == "classic":
        out.notebook_theme = sb.notebook_theme
    seen = {(h.get("ts"), h.get("item")) for h in out.history}
    for h in sb.history:
        sig = (h.get("ts"), h.get("item"))
        if sig not in seen:
            seen.add(sig)
            out.history.append(dict(h))
    out.history.sort(key=lambda r: float(r.get("ts", 0.0)))
    out.history = out.history[-40:]
    return out.to_dict()
