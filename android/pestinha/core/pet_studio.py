from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from pathlib import Path

from ..paths import pet_id_valido
from ..store import read_json, write_json

BUILTIN_IDS = ("bryan", "jorge", "mimir", "luna", "lula", "palacio", "lupy", "dokkie", "delphy", "luke")
BUILTIN_SEEDS = {7, 1729, 104729, 15485863, 32452843, 49979687, 67867967, 73856093, 86028121, 98245153}

HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")

ALL_ACCESSORIES = (
    "oculos",
    "gravata",
    "elmo_viking",
    "laco",
    "barba",
    "faixa",
    "coroa",
    "fone_gamer",
    "chapeu_mago",
    "oculos_escuros",
    "aura_neon",
    "capa",
    "asas",
    "bigode",
    "cartola",
    "pirata",
    "jetpack",
    "halo_sinaptico",
    "oculos_neural",
    "coroa_quantica",
    "asas_fotonicas",
    "visor_holografico",
    "colar_runico",
    "aura_singularidade",
    "antena_cosmica",
    "colar_pizza",
    "juba_neon",
    "coleira_goodboy",
    "chapeu_chef",
    "chifres_dragao",
)

DEFAULT_ACCESSORY_COLORS = {
    "oculos": "#b3dce1",
    "gravata": "#b3261e",
    "elmo_viking": "#77929c",
    "laco": "#e76caa",
    "barba": "#e8e9e6",
    "faixa": "#188b4b",
    "coroa": "#ffd54f",
    "fone_gamer": "#4fc3f7",
    "chapeu_mago": "#7e57c2",
    "oculos_escuros": "#263238",
    "aura_neon": "#00e5ff",
    "capa": "#e53935",
    "asas": "#80deea",
    "bigode": "#5d4037",
    "cartola": "#26222e",
    "pirata": "#1e272e",
    "jetpack": "#546e7a",
    "halo_sinaptico": "#00f5d4",
    "oculos_neural": "#7c4dff",
    "coroa_quantica": "#00e5ff",
    "asas_fotonicas": "#ff6ec7",
    "visor_holografico": "#18ffff",
    "colar_runico": "#ffd740",
    "aura_singularidade": "#b388ff",
    "antena_cosmica": "#69f0ae",
    "colar_pizza": "#ffb300",
    "juba_neon": "#00f0ff",
    "coleira_goodboy": "#29b6f6",
    "chapeu_chef": "#f5f4ec",
    "chifres_dragao": "#d4eefc",
}

TEMPERAMENT_SLIDERS = (
    ("CURIOUS", "Curiosidade"),
    ("PLAYFUL", "Brincadeira"),
    ("CARESS->CALM", "Calma no carinho"),
    ("WORK->FOCUS", "Foco no trabalho"),
    ("DISMISS->FRUSTRATION", "Genioso / teimosia"),
    ("LONELY->GLOOM", "Saudade / carência"),
    ("NOVELTY->CURIOUS", "Interesse por novidades"),
)


def slugify_pet_id(name: str) -> str:
    raw = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9_-]+", "-", raw.lower()).strip("-_")
    slug = re.sub(r"-{2,}", "-", slug)[:32]
    if not slug or not slug[0].isalnum():
        slug = "pet-" + (slug or "custom")
    return slug[:40]


def deterministic_seed(pet_id: str, existing_seeds: set[int] | None = None) -> int:
    used = set(BUILTIN_SEEDS)
    if existing_seeds:
        used.update(existing_seeds)
    salt = 0
    while True:
        digest = hashlib.sha256(f"pestinha-plus:{pet_id}:{salt}".encode("utf-8")).digest()
        candidate = int.from_bytes(digest[:4], "big") % 89_999_999 + 10_000
        if candidate not in used:
            return candidate
        salt += 1


def _clean_color(value, fallback: str) -> str:
    return value.lower() if isinstance(value, str) and HEX_COLOR.match(value) else fallback


def _clean_mult(value, default: float = 1.0) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return round(max(0.3, min(2.0, float(value))), 2)
    return default


def build_pet_definition(
    nome: str,
    pet_id: str | None = None,
    descricao: str = "",
    cores: dict | None = None,
    acessorios: dict | list | None = None,
    temperamento: dict | None = None,
    frases: list[str] | None = None,
    cartazes: list[str] | None = None,
    reacao_notebook: str = "bravo",
    seed: int | None = None,
    existing_seeds: set[int] | None = None,
) -> tuple[str, dict]:
    clean_name = str(nome or "").strip()[:32]
    if not clean_name:
        raise ValueError("Informe um nome para o personagem.")

    pid = slugify_pet_id(pet_id or clean_name)
    if pid in BUILTIN_IDS:
        pid = f"{pid}-custom"
    if not pet_id_valido(pid):
        raise ValueError(f"ID de personagem inválido: {pid!r}")

    cores = cores if isinstance(cores, dict) else {}
    aparencia = {
        "moldura": _clean_color(cores.get("moldura"), "#63e56f"),
        "casca": _clean_color(cores.get("casca"), "#101512"),
        "tela": _clean_color(cores.get("tela"), "#171e19"),
        "olho": _clean_color(cores.get("olho"), "#3ee877"),
        "brilho": _clean_color(cores.get("brilho"), "#c8ffd8"),
        "acessorios": {},
    }

    if isinstance(acessorios, list):
        for item in acessorios:
            if item in ALL_ACCESSORIES:
                aparencia["acessorios"][item] = DEFAULT_ACCESSORY_COLORS[item]
    elif isinstance(acessorios, dict):
        for item, color in acessorios.items():
            if item in ALL_ACCESSORIES:
                aparencia["acessorios"][item] = _clean_color(color, DEFAULT_ACCESSORY_COLORS[item])

    temp_clean = {}
    if isinstance(temperamento, dict):
        for key, _label in TEMPERAMENT_SLIDERS:
            if key in temperamento:
                temp_clean[key] = _clean_mult(temperamento[key], 1.0)
    if not temp_clean:
        temp_clean = {"CURIOUS": 1.2, "PLAYFUL": 1.1, "CARESS->CALM": 1.2}

    clean_phrases = [str(p).strip()[:160] for p in (frases or []) if str(p).strip()][:30]
    if not clean_phrases:
        clean_phrases = [
            f"Oi! Eu sou {clean_name}, pronto para aprontar na sua tela!",
            "Pausa para um carinho?",
            "Bora focar ou jogar uma partida?",
        ]
    clean_signs = [str(s).strip()[:80] for s in (cartazes or []) if str(s).strip()][:15]

    pet_seed = int(seed) if isinstance(seed, int) and seed > 0 else deterministic_seed(pid, existing_seeds)
    definition = {
        "nome": clean_name,
        "descricao": str(descricao or "").strip()[:200] or f"{clean_name} — personagem criado no Pet Studio.",
        "seed": pet_seed,
        "custom": True,
        "temperamento": temp_clean,
        "brincadeira": {"bola": 1.0, "arremesso": 0.6, "postit": 0.7},
        "reacao_notebook": reacao_notebook if reacao_notebook in ("bravo", "triste") else "bravo",
        "aparencia": aparencia,
        "frases": clean_phrases,
        "cartazes": clean_signs,
    }
    return pid, definition


def save_custom_pet(pets_dir: Path, pet_id: str, definition: dict) -> Path:
    if not pet_id_valido(pet_id) or pet_id in BUILTIN_IDS:
        raise ValueError(f"Não é permitido sobrescrever personagem nativo ou ID inválido: {pet_id!r}")
    pets_dir = Path(pets_dir)
    pets_dir.mkdir(parents=True, exist_ok=True)
    target = pets_dir / f"{pet_id}.json"
    write_json(target, definition)

    content_dir = pets_dir / pet_id
    content_dir.mkdir(parents=True, exist_ok=True)
    frases = definition.get("frases") or []
    if frases:
        (content_dir / "recadinhos.txt").write_text("\n".join(frases) + "\n", encoding="utf-8")
    cartazes = definition.get("cartazes") or []
    if cartazes:
        lines = ["[reclamacao]", cartazes[0], "[manifestacao]", cartazes[min(1, len(cartazes) - 1)],
                 "[greve]", cartazes[min(2, len(cartazes) - 1)], "[revolucao]", cartazes[-1]]
        (content_dir / "cartazes.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def delete_custom_pet(pets_dir: Path, pet_id: str) -> bool:
    if not pet_id_valido(pet_id) or pet_id in BUILTIN_IDS:
        return False
    pets_dir = Path(pets_dir)
    json_path = pets_dir / f"{pet_id}.json"
    removed = False
    if json_path.is_file():
        json_path.unlink()
        removed = True
    content_dir = pets_dir / pet_id
    if content_dir.is_dir():
        for child in list(content_dir.rglob("*"))[::-1]:
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                child.rmdir()
        content_dir.rmdir()
    return removed


def list_custom_pets(pets_dir: Path) -> dict[str, dict]:
    pets_dir = Path(pets_dir)
    out: dict[str, dict] = {}
    if not pets_dir.is_dir():
        return out
    for fp in sorted(pets_dir.glob("*.json")):
        pid = fp.stem
        if pid in BUILTIN_IDS or not pet_id_valido(pid):
            continue
        data = read_json(fp, default=None)
        if isinstance(data, dict) and data.get("nome"):
            out[pid] = data
    return out
