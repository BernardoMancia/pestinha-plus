from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from ..paths import pet_id_valido

BRAIN_FILES = (
    "nervous.json",
    "drives.json",
    "conditioning.json",
    "protest.json",
    "sad_protest.json",
    "preferences.json",
    "episodes.jsonl",
    "castigo.json",
    "android.json",
    "snapshot.json",
    "progression.json",
    "appearance.json",
    "care.json",
    "cognitive_v3.json",
)

FORMAT_V2 = "pestinha-plus"
VERSION_V2 = 2
FORMAT_LEGACY = "pestinha-android"
MAX_BUNDLE_BYTES = 12 * 1024 * 1024


def _read_text_safe(path: Path) -> str | None:
    if not path.is_file():
        return None
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError(f"Arquivo excede o limite de 4 MB: {path.name}")
    return path.read_text(encoding="utf-8")


def export_bundle(
    pet_id: str,
    memory_dir: Path,
    origin: str = "pc",
    pet_definition: dict | None = None,
    appearance: dict | None = None,
    progression: dict | None = None,
    care: dict | None = None,
    routine: dict | None = None,
    custom_pets: dict[str, dict] | None = None,
    scope: str = "pet",
) -> dict:
    if not pet_id_valido(pet_id):
        raise ValueError(f"ID de pet inválido: {pet_id!r}")
    memory_dir = Path(memory_dir)
    brain_files: dict[str, str] = {}
    if memory_dir.is_dir():
        for fname in BRAIN_FILES:
            text = _read_text_safe(memory_dir / fname)
            if text is not None:
                brain_files[fname] = text

    return {
        "format": FORMAT_V2,
        "version": VERSION_V2,
        "origin": str(origin or "pc"),
        "exported_at": int(time.time() * 1000),
        "scope": "full" if scope == "full" else "pet",
        "pet_id": pet_id,
        "pet_definition": pet_definition if isinstance(pet_definition, dict) else {},
        "brain_files": brain_files,
        "appearance": appearance if isinstance(appearance, dict) else {},
        "progression": progression if isinstance(progression, dict) else {},
        "care": care if isinstance(care, dict) else {},
        "routine": routine if isinstance(routine, dict) else {},
        "custom_pets": custom_pets if isinstance(custom_pets, dict) else {},
    }


def _validate_file_map(files: dict, expected_seed: int | None = None) -> dict[str, str]:
    if not isinstance(files, dict):
        raise ValueError("Mapa de arquivos inválido no backup.")
    allowed = set(BRAIN_FILES)
    cleaned: dict[str, str] = {}
    for key, val in files.items():
        if key not in allowed:
            raise ValueError(f"Entrada não permitida no backup: {key!r}")
        if not isinstance(val, str):
            raise ValueError(f"Conteúdo inválido em {key!r}")
        if key.endswith(".json"):
            parsed = json.loads(val)
            if not isinstance(parsed, dict):
                raise ValueError(f"Objeto JSON esperado em {key!r}")
        elif key.endswith(".jsonl"):
            for line in val.splitlines():
                if line.strip():
                    json.loads(line)
        cleaned[key] = val

    if "nervous.json" in cleaned and expected_seed is not None:
        neural = json.loads(cleaned["nervous.json"])
        seed = neural.get("seed")
        if seed is not None and int(seed) != int(expected_seed):
            raise ValueError(f"Semente da rede incompatível (esperada {expected_seed}, recebida {seed}).")
    return cleaned


def validate_bundle(raw: dict | str, expected_pet_id: str | None = None, expected_seed: int | None = None) -> dict:
    if isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_BUNDLE_BYTES:
            raise ValueError("Arquivo de backup maior que o limite de 12 MB.")
        data = json.loads(raw)
    elif isinstance(raw, dict):
        data = raw
    else:
        raise ValueError("Formato de backup inválido.")

    fmt = data.get("format")
    ver = data.get("version")

    if fmt == FORMAT_LEGACY and ver == 1:
        pet_id = str(data.get("pet", ""))
        if not pet_id_valido(pet_id):
            raise ValueError("ID de personagem inválido no backup v1.")
        if expected_pet_id and pet_id != expected_pet_id:
            raise ValueError(f"Backup é do pet '{pet_id}', mas o destino é '{expected_pet_id}'.")
        files = _validate_file_map(data.get("files", {}), expected_seed=expected_seed)
        if "nervous.json" not in files or "drives.json" not in files:
            raise ValueError("Backup v1 incompleto (nervous.json ou drives.json ausente).")
        return {
            "format": FORMAT_V2,
            "version": VERSION_V2,
            "origin": "android-v1",
            "exported_at": int(data.get("exported_at", 0) or 0),
            "scope": "pet",
            "pet_id": pet_id,
            "pet_definition": {},
            "brain_files": files,
            "appearance": {},
            "progression": {},
            "care": {},
            "routine": {},
            "custom_pets": {},
        }

    if fmt != FORMAT_V2 or ver != VERSION_V2:
        raise ValueError(f"Formato ou versão de backup não suportado: {fmt!r} v{ver!r}")

    pet_id = str(data.get("pet_id", ""))
    if not pet_id_valido(pet_id):
        raise ValueError(f"ID de personagem inválido no backup: {pet_id!r}")
    if expected_pet_id and pet_id != expected_pet_id:
        raise ValueError(f"Backup pertence ao pet '{pet_id}', não a '{expected_pet_id}'.")

    files = _validate_file_map(data.get("brain_files", {}), expected_seed=expected_seed)

    custom_pets = {}
    raw_custom = data.get("custom_pets", {})
    if isinstance(raw_custom, dict):
        for cid, cdef in raw_custom.items():
            if pet_id_valido(cid) and isinstance(cdef, dict) and cdef.get("nome"):
                custom_pets[cid] = cdef

    return {
        "format": FORMAT_V2,
        "version": VERSION_V2,
        "origin": str(data.get("origin", "unknown")),
        "exported_at": int(data.get("exported_at", 0) or 0),
        "scope": "full" if data.get("scope") == "full" else "pet",
        "pet_id": pet_id,
        "pet_definition": data.get("pet_definition") if isinstance(data.get("pet_definition"), dict) else {},
        "brain_files": files,
        "appearance": data.get("appearance") if isinstance(data.get("appearance"), dict) else {},
        "progression": data.get("progression") if isinstance(data.get("progression"), dict) else {},
        "care": data.get("care") if isinstance(data.get("care"), dict) else {},
        "routine": data.get("routine") if isinstance(data.get("routine"), dict) else {},
        "custom_pets": custom_pets,
    }


def apply_brain_files_atomic(dest_dir: Path, brain_files: dict[str, str], merge: bool = False) -> None:
    dest_dir = Path(dest_dir)
    parent = dest_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    stamp = time.time_ns()
    stage = parent / f".stage-{dest_dir.name}-{stamp}"
    backup_prev = parent / f".prev-{dest_dir.name}-{stamp}"
    stage.mkdir(parents=True, exist_ok=False)

    try:
        if merge and dest_dir.is_dir():
            for existing in dest_dir.iterdir():
                if existing.is_file():
                    shutil.copy2(existing, stage / existing.name)
        for name, content in brain_files.items():
            (stage / name).write_text(content, encoding="utf-8")

        had_dest = dest_dir.exists()
        if had_dest:
            dest_dir.rename(backup_prev)
        try:
            stage.rename(dest_dir)
        except Exception:
            if had_dest and backup_prev.exists() and not dest_dir.exists():
                backup_prev.rename(dest_dir)
            raise
        if had_dest and backup_prev.exists():
            shutil.rmtree(backup_prev, ignore_errors=True)
    except Exception:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        raise
