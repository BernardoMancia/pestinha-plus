from __future__ import annotations

from collections import deque
from pathlib import Path
import random
import re
import time

from ..store import read_json, write_json

SUPPORTED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")

MEME_TEMPLATES = (
    "classic_meme",
    "breaking_news",
    "two_panel_comic",
    "fake_chart",
    "certificate",
    "rpg_card",
    "bsod_humor",
    "motivational_chaos",
    "pixel_art_canvas",
    "vector_doodle",
)

STICKER_CATALOG: dict[str, dict] = {
    "fire": {"emoji": "🔥", "color": "#ff7043", "label": "Pegando Fogo"},
    "stonks": {"emoji": "📈", "color": "#69f0ae", "label": "Stonks"},
    "coffee": {"emoji": "☕", "color": "#bcaaa4", "label": "Café Infinito"},
    "bug": {"emoji": "🐛", "color": "#ff5252", "label": "Bug Selvagem"},
    "brain": {"emoji": "🧠", "color": "#b388ff", "label": "Cérebro Explodindo"},
    "heart": {"emoji": "💖", "color": "#ff4081", "label": "Coração Pixelado"},
    "trophy": {"emoji": "🏆", "color": "#ffd54f", "label": "Troféu"},
    "ghost": {"emoji": "👻", "color": "#80d8ff", "label": "Fantasma"},
    "cat": {"emoji": "🐱", "color": "#ffab91", "label": "Gato Surpreso"},
    "rocket": {"emoji": "🚀", "color": "#00e5ff", "label": "Foguete"},
    "music": {"emoji": "🎵", "color": "#ea80fc", "label": "Batida Boa"},
    "crown": {"emoji": "👑", "color": "#ffd740", "label": "Realeza"},
    "skull": {"emoji": "💀", "color": "#cfd8dc", "label": "Morto de Rir"},
    "rainbow": {"emoji": "🌈", "color": "#64ffda", "label": "Arco-Íris"},
    "bolt": {"emoji": "⚡", "color": "#ffff00", "label": "Energia Pura"},
    "pizza": {"emoji": "🍕", "color": "#ffab40", "label": "Pizza"},
    "duck": {"emoji": "🦆", "color": "#ffd54f", "label": "Patinho Dev"},
    "robot": {"emoji": "🤖", "color": "#4fc3f7", "label": "Robô Raiz"},
    "alien": {"emoji": "👽", "color": "#69f0ae", "label": "Alienígena"},
    "star": {"emoji": "⭐", "color": "#fff176", "label": "Estrela"},
    "clown": {"emoji": "🤡", "color": "#ff8a80", "label": "Zueira"},
    "cool": {"emoji": "😎", "color": "#00e5ff", "label": "Estiloso"},
    "eyes": {"emoji": "👀", "color": "#ffd180", "label": "De Olho"},
    "sleep": {"emoji": "💤", "color": "#90caf9", "label": "Soneca"},
    "sparkle": {"emoji": "✨", "color": "#ffe57f", "label": "Brilho"},
    "game": {"emoji": "🎮", "color": "#7c4dff", "label": "Modo Gamer"},
    "code": {"emoji": "💻", "color": "#00e676", "label": "Modo Dev"},
    "art": {"emoji": "🎨", "color": "#ff80ab", "label": "Artista"},
    "party": {"emoji": "🎉", "color": "#ffd740", "label": "Festa"},
    "chaos": {"emoji": "🌀", "color": "#e040fb", "label": "Caos"},
    "medal": {"emoji": "🏅", "color": "#ffd54f", "label": "Medalha"},
    "shield": {"emoji": "🛡️", "color": "#80deea", "label": "Escudo"},
}

_PAL = {
    "R": "#ff5252",
    "P": "#ff80ab",
    "Y": "#ffd54f",
    "G": "#69f0ae",
    "C": "#00e5ff",
    "B": "#448aff",
    "V": "#b388ff",
    "W": "#ffffff",
    "K": "#1a2228",
    "O": "#ff9100",
    ".": "",
}

_RAW_PIXEL_ART: dict[str, list[str]] = {
    "coracao": [
        "............",
        "..RR....RR..",
        ".RRRR..RRRR.",
        "RRRRRRRRRRRR",
        "RRRRPRRRRRRR",
        "RRRRRRRRRRRR",
        ".RRRRRRRRRR.",
        "..RRRRRRRR..",
        "...RRRRRR...",
        "....RRRR....",
        ".....RR.....",
        "............",
    ],
    "foguete": [
        ".....WW.....",
        "....WWWW....",
        "...WWCCWW...",
        "...WCCCCW...",
        "...WWWWWW...",
        "..RWWWWWW...",
        "..RWWYYWWR..",
        ".RRWWWWWWWR.",
        ".R..WWWW..R.",
        "....OOOO....",
        "....OYYO....",
        ".....YY.....",
    ],
    "patinho": [
        "............",
        "....YYYY....",
        "...YYYYYY...",
        "...YYKYYYOO.",
        "...YYYYYYOO.",
        "....YYYY....",
        "..YYYYYYYY..",
        ".YYYYYYYYYY.",
        ".YYYYYYYYYY.",
        "..YYYYYYYY..",
        "...OO..OO...",
        "............",
    ],
    "fantasma": [
        "....CCCC....",
        "..CCCCCCCC..",
        ".CCCCCCCCCC.",
        ".CCWWCCWWCC.",
        ".CCKWCCKWCC.",
        ".CCCCCCCCCC.",
        ".CCCCCCCCCC.",
        ".CCCCCCCCCC.",
        ".CCCCCCCCCC.",
        ".CC..CC..CC.",
        ".C...CC...C.",
        "............",
    ],
    "cafe": [
        "....W..W....",
        "...W..W.....",
        "............",
        "..WWWWWWWW..",
        "..WOOOOOOWWW",
        "..WOOOOOOW.W",
        "..WOOOOOOWWW",
        "..WOOOOOOW..",
        "...WWWWWW...",
        ".CCCCCCCCCC.",
        "..CCCCCCCC..",
        "............",
    ],
    "estrela": [
        ".....YY.....",
        ".....YY.....",
        "....YYYY....",
        ".YYYYYYYYYY.",
        "..YYYYYYYY..",
        "...YYWWYY...",
        "...YYYYYY...",
        "..YYYYYYYY..",
        "..YYY..YYY..",
        ".YY......YY.",
        "............",
        "............",
    ],
}


def decode_pixel_art(name: str) -> list[list[str]]:
    rows = _RAW_PIXEL_ART.get(name) or _RAW_PIXEL_ART["coracao"]
    return [[_PAL.get(ch, "") for ch in row] for row in rows]


def normalize_pixel_grid(raw_grid) -> list[list[str]]:
    if not isinstance(raw_grid, list) or not raw_grid:
        return decode_pixel_art("estrela")
    hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
    grid: list[list[str]] = []
    for row in raw_grid[:24]:
        if isinstance(row, str):
            grid.append([_PAL.get(ch, "") for ch in row[:24]])
        elif isinstance(row, list):
            out_row = []
            for cell in row[:24]:
                s = str(cell or "").strip()
                if hex_re.match(s):
                    out_row.append(s)
                elif s in _PAL:
                    out_row.append(_PAL[s])
                else:
                    out_row.append("")
            grid.append(out_row)
    return grid or decode_pixel_art("estrela")


def scan_user_memes(memes_dir: Path | str | None, extra_folder: str = "") -> list[dict]:
    folders: list[Path] = []
    if memes_dir:
        folders.append(Path(memes_dir))
    if extra_folder:
        folders.append(Path(extra_folder))
    seen: set[str] = set()
    results: list[dict] = []
    for folder in folders:
        if not folder.is_dir():
            continue
        for p in sorted(folder.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_IMAGE_EXTS:
                continue
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            tokens = [t for t in re.split(r"[^a-z0-9]+", p.stem.lower()) if len(t) >= 2]
            results.append({
                "path": str(p),
                "name": p.stem,
                "is_gif": p.suffix.lower() == ".gif",
                "tags": tokens[:12],
            })
            if len(results) >= 300:
                return results
    return results


_PROCEDURAL_MEMES: list[dict] = [
    {
        "template": "classic_meme",
        "top": "EU: VOU SÓ ABRIR UMA ABA",
        "bottom": "47 ABAS DEPOIS: O COMPUTADOR PEDINDO SOCORRO",
        "sticker": "fire",
        "topic": "navegacao",
    },
    {
        "template": "breaking_news",
        "title": "PLANTÃO URGENTE DO PET",
        "top": "NÍVEL DE CARINHO ABAIXO DO RECOMENDADO!",
        "bottom": "Especialistas neurais recomendam cafuné imediato{owner}.",
        "sticker": "heart",
        "topic": "carinho",
    },
    {
        "template": "two_panel_comic",
        "top": "EXPECTATIVA: Código compilando de primeira",
        "bottom": "REALIDADE: Faltava um parêntese na linha 42",
        "sticker": "bug",
        "topic": "codigo",
    },
    {
        "template": "fake_chart",
        "title": "GRÁFICO CIENTÍFICO DO SEU DIA",
        "bars": [
            {"label": "Foco Ninja", "value": 64, "color": "#69f0ae"},
            {"label": "Café / Água", "value": 82, "color": "#00e5ff"},
            {"label": "Zueira Comigo", "value": 95, "color": "#ff80ab"},
        ],
        "sticker": "stonks",
        "topic": "rotina",
    },
    {
        "template": "certificate",
        "title": "CERTIFICADO OFICIAL",
        "top": "CONCEDIDO A {owner_upper}",
        "bottom": "Por sobreviver com estilo, bom humor e um pet superinteligente!",
        "sticker": "crown",
        "topic": "elogio",
    },
    {
        "template": "rpg_card",
        "title": "CARTA LENDÁRIA • DUPLA DA TELA",
        "top": "ATAQUE: +999 Carinho  |  DEFESA: +850 Foco",
        "bottom": "Efeito Especial: Transforma tédio em criatividade instantânea!",
        "sticker": "sparkle",
        "topic": "rpg",
    },
    {
        "template": "bsod_humor",
        "title": ":(  ERRO_404_PAUSA_NAO_ENCONTRADA",
        "top": "Seu cérebro humano merece esticar os ombros por 15 segundos.",
        "bottom": "Beba água para continuar com +50 de mana{owner}!",
        "sticker": "coffee",
        "topic": "saude",
    },
    {
        "template": "motivational_chaos",
        "title": "SABEDORIA CÓSMICA DO DIA",
        "top": "Se nada der certo hoje...",
        "bottom": "pelo menos eu tô aqui fazendo show de graça na sua tela!",
        "sticker": "rocket",
        "topic": "caos",
    },
    {
        "template": "classic_meme",
        "top": "QUANDO O BUG SOME SOZINHO",
        "bottom": "NÃO MEXE EM NADA, SÓ COMMITE E SORRIA",
        "sticker": "eyes",
        "topic": "codigo",
    },
    {
        "template": "breaking_news",
        "title": "PLANTÃO DE FOFURA",
        "top": "PET ASSUME O CONTROLE DA PLAYLIST!",
        "bottom": "Fontes confirmam que a batida está aprovada por 14 neuromoduladores.",
        "sticker": "music",
        "topic": "musica",
    },
]


class MemeEngine:
    def __init__(self, path: Path | None = None, memes_dir: Path | None = None):
        self.path = Path(path) if path is not None else None
        self.memes_dir = Path(memes_dir) if memes_dir is not None else None
        self.extra_folder: str = ""
        self.template_scores: dict[str, float] = {t: 0.0 for t in MEME_TEMPLATES}
        self.total_sent: int = 0
        self.likes: int = 0
        self.dislikes: int = 0
        self.recent_signatures: deque[str] = deque(maxlen=40)
        self.dirty: bool = False
        if self.path is not None:
            self.load()

    def load(self):
        if self.path is None:
            return
        data = read_json(self.path, default=None)
        if not isinstance(data, dict):
            return
        self.extra_folder = str(data.get("extra_folder", "") or "")
        self.total_sent = max(0, int(data.get("total_sent", 0) or 0))
        self.likes = max(0, int(data.get("likes", 0) or 0))
        self.dislikes = max(0, int(data.get("dislikes", 0) or 0))
        sc = data.get("template_scores")
        if isinstance(sc, dict):
            for k in MEME_TEMPLATES:
                if k in sc:
                    self.template_scores[k] = max(-2.0, min(2.0, float(sc[k])))
        self.dirty = False

    def save(self):
        if self.path is None:
            return
        write_json(self.path, self.to_dict())
        self.dirty = False

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "extra_folder": self.extra_folder,
            "total_sent": self.total_sent,
            "likes": self.likes,
            "dislikes": self.dislikes,
            "template_scores": {k: round(float(v), 3) for k, v in self.template_scores.items()},
        }

    def record_feedback(self, template: str, liked: bool):
        tpl = str(template or "classic_meme")
        delta = 0.28 if liked else -0.32
        cur = float(self.template_scores.get(tpl, 0.0))
        self.template_scores[tpl] = max(-2.0, min(2.0, cur + delta))
        if liked:
            self.likes += 1
        else:
            self.dislikes += 1
        self.dirty = True

    def build_spec(
        self,
        *,
        template: str = "classic_meme",
        title: str = "",
        top: str = "",
        bottom: str = "",
        sticker: str = "sparkle",
        bars: list[dict] | None = None,
        pixel_grid: list | None = None,
        primitives: list[dict] | None = None,
        image_path: str = "",
        emotion: str = "travesso",
        pet_name: str = "Pet",
        duration: float = 14.0,
    ) -> dict:
        tpl = str(template or "classic_meme").strip().lower()
        if tpl not in MEME_TEMPLATES and tpl != "local_image":
            tpl = "classic_meme"
        st_key = str(sticker or "sparkle").strip().lower()
        if st_key not in STICKER_CATALOG:
            st_key = "sparkle"
        spec = {
            "id": f"meme_{int(time.time() * 1000)}_{random.randint(10, 99)}",
            "template": tpl,
            "title": str(title or f"Criação de {pet_name}").strip()[:64],
            "top": str(top or "").strip()[:140],
            "bottom": str(bottom or "").strip()[:160],
            "sticker": st_key,
            "sticker_emoji": STICKER_CATALOG[st_key]["emoji"],
            "accent": STICKER_CATALOG[st_key]["color"],
            "bars": list(bars or [])[:5],
            "pixel_grid": normalize_pixel_grid(pixel_grid) if tpl == "pixel_art_canvas" else [],
            "primitives": list(primitives or [])[:24] if tpl == "vector_doodle" else [],
            "image_path": str(image_path or ""),
            "emotion": str(emotion or "travesso"),
            "pet_name": str(pet_name or "Pet"),
            "duration": max(6.0, min(30.0, float(duration))),
        }
        self.total_sent += 1
        self.dirty = True
        return spec

    def generate_procedural(
        self,
        *,
        pet_name: str = "Pet",
        owner_name: str = "",
        emotion: str = "travesso",
        activity: str = "IDLE",
        topic_hint: str = "",
        prefer_drawing: bool = False,
        rng=None,
    ) -> dict:
        r = rng or random
        if prefer_drawing:
            art_name = r.choice(list(_RAW_PIXEL_ART.keys()))
            return self.build_spec(
                template="pixel_art_canvas",
                title=f"Pixel-Art de {pet_name}: {art_name.title()}",
                bottom=f"Desenhei isso ao vivo pra você{', ' + owner_name if owner_name else ''}!",
                sticker="art",
                pixel_grid=decode_pixel_art(art_name),
                emotion="inspirado",
                pet_name=pet_name,
            )

        gallery = scan_user_memes(self.memes_dir, self.extra_folder)
        if gallery and r.random() < 0.30:
            pick = None
            hint_low = str(topic_hint or activity or "").lower()
            if hint_low:
                matches = [g for g in gallery if any(t in hint_low or hint_low in t for t in g["tags"])]
                if matches:
                    pick = r.choice(matches)
            if pick is None:
                pick = r.choice(gallery)
            return self.build_spec(
                template="local_image",
                title=f"Meme da Galeria • {pet_name}",
                top=f"Achei isso e lembrei de agora{', ' + owner_name if owner_name else ''}!",
                bottom=pick["name"].replace("_", " ").replace("-", " ")[:90],
                sticker="eyes",
                image_path=pick["path"],
                emotion=emotion,
                pet_name=pet_name,
            )

        pool = list(_PROCEDURAL_MEMES)
        fresh = [m for m in pool if f"{m['template']}:{m.get('top', m.get('title', ''))}" not in self.recent_signatures]
        cand = fresh or pool
        weights = [max(0.2, 1.0 + float(self.template_scores.get(m["template"], 0.0))) for m in cand]
        chosen = r.choices(cand, weights=weights, k=1)[0]
        sig = f"{chosen['template']}:{chosen.get('top', chosen.get('title', ''))}"
        self.recent_signatures.append(sig)

        owner_tag = f", {owner_name}" if owner_name else ""
        owner_upper = owner_name.upper() if owner_name else "HUMANO INCRÍVEL"
        return self.build_spec(
            template=chosen["template"],
            title=str(chosen.get("title", f"Meme de {pet_name}")).format(owner=owner_tag, owner_upper=owner_upper),
            top=str(chosen.get("top", "")).format(owner=owner_tag, owner_upper=owner_upper),
            bottom=str(chosen.get("bottom", "")).format(owner=owner_tag, owner_upper=owner_upper),
            sticker=str(chosen.get("sticker", "sparkle")),
            bars=chosen.get("bars"),
            emotion=emotion,
            pet_name=pet_name,
        )

    def set_gallery_folder(self, folder: str):
        self.extra_folder = str(folder or "")
        self.dirty = True

    def generate_contextual_meme(
        self,
        *,
        emotion: str = "travesso",
        activity: str = "IDLE",
        pet_name: str = "Pet",
        owner_name: str = "",
        topic_hint: str = "",
        template: str = "",
        rng=None,
    ) -> dict:
        r = rng or random
        tpl = str(template or "").strip().lower()
        if not tpl:
            return self.generate_procedural(
                pet_name=pet_name,
                owner_name=owner_name,
                emotion=emotion,
                activity=activity,
                topic_hint=topic_hint,
                rng=r,
            )
        if tpl == "pixel_art_canvas":
            return self.generate_procedural(
                pet_name=pet_name,
                owner_name=owner_name,
                emotion=emotion,
                activity=activity,
                prefer_drawing=True,
                rng=r,
            )
        if tpl == "vector_doodle":
            return self.build_spec(
                template="vector_doodle",
                title=f"Rabisco ao Vivo • {pet_name}",
                bottom=f"Arte vetorial feita agora{', ' + owner_name if owner_name else ''}!",
                sticker="art",
                primitives=[
                    {"kind": "circle", "x": 0.5, "y": 0.45, "r": 0.24, "color": "#00e5ff", "fill": False},
                    {"kind": "circle", "x": 0.42, "y": 0.41, "r": 0.05, "color": "#ffd54f", "fill": True},
                    {"kind": "circle", "x": 0.58, "y": 0.41, "r": 0.05, "color": "#ffd54f", "fill": True},
                    {"kind": "line", "x1": 0.42, "y1": 0.54, "x2": 0.58, "y2": 0.54, "color": "#69f0ae"},
                ],
                emotion=emotion,
                pet_name=pet_name,
            )
        matches = [m for m in _PROCEDURAL_MEMES if m["template"] == tpl]
        chosen = r.choice(matches) if matches else {"template": tpl, "title": f"Criação de {pet_name}", "top": f"Modo {emotion}", "bottom": f"Atividade: {activity}", "sticker": "sparkle"}
        owner_tag = f", {owner_name}" if owner_name else ""
        owner_upper = owner_name.upper() if owner_name else "HUMANO INCRÍVEL"
        return self.build_spec(
            template=tpl,
            title=str(chosen.get("title", f"Meme de {pet_name}")).format(owner=owner_tag, owner_upper=owner_upper),
            top=str(chosen.get("top", "")).format(owner=owner_tag, owner_upper=owner_upper),
            bottom=str(chosen.get("bottom", "")).format(owner=owner_tag, owner_upper=owner_upper),
            sticker=str(chosen.get("sticker", "sparkle")),
            bars=chosen.get("bars"),
            emotion=emotion,
            pet_name=pet_name,
        )
