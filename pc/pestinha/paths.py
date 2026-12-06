import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def default_bundle_root() -> Path:
    if _is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


_WINDOWS_RESERVED = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


def _newest_mtime(folder: Path) -> float:
    newest = 0.0
    if not folder.is_dir():
        return newest
    try:
        for p in folder.rglob("*"):
            if p.is_file():
                try:
                    m = p.stat().st_mtime
                    if m > newest:
                        newest = m
                except OSError:
                    pass
    except OSError:
        pass
    return newest


def default_data_root() -> Path:
    override = os.environ.get("PESTINHA_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    local_app = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    base = (Path(local_app) / "PestinhaPlus") if local_app else (Path.home() / ".pestinha_plus")
    legacy_mem = (
        Path(sys.executable).resolve().parent / "memory"
        if _is_frozen()
        else Path(__file__).resolve().parent.parent / "memory"
    )
    target_mem = base / "memory"
    marker = base / ".unified_migrated"
    if legacy_mem.is_dir() and legacy_mem.resolve() != target_mem.resolve():
        if not target_mem.exists():
            try:
                base.mkdir(parents=True, exist_ok=True)
                shutil.copytree(legacy_mem, target_mem)
                marker.write_text("ok", encoding="utf-8")
            except OSError:
                pass
        elif not marker.exists():
            try:
                if _newest_mtime(legacy_mem) > _newest_mtime(target_mem) + 5.0:
                    bak_dir = base / f"memory_backup_{int(os.path.getmtime(target_mem))}"
                    if not bak_dir.exists():
                        shutil.copytree(target_mem, bak_dir)
                    shutil.copytree(legacy_mem, target_mem, dirs_exist_ok=True)
                marker.write_text("ok", encoding="utf-8")
            except OSError:
                pass
    return base


BUNDLE_ROOT = default_bundle_root()
DATA_ROOT = default_data_root()
ROOT = DATA_ROOT

ID_DE_PET = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


def pet_id_valido(pet_id):
    return isinstance(pet_id, str) and bool(ID_DE_PET.match(pet_id)) and pet_id.lower() not in _WINDOWS_RESERVED


@dataclass(frozen=True)
class PetPaths:
    base: Path
    nome_rede: str = "nervous.json"

    @property
    def nervous(self):
        return self.base / self.nome_rede

    @property
    def episodes(self):
        return self.base / "episodes.jsonl"

    @property
    def preferences(self):
        return self.base / "preferences.json"

    @property
    def drives(self):
        return self.base / "drives.json"

    @property
    def protest(self):
        return self.base / "protest.json"

    @property
    def sad_protest(self):
        return self.base / "sad_protest.json"

    @property
    def conditioning(self):
        return self.base / "conditioning.json"

    @property
    def castigo(self):
        return self.base / "castigo.json"

    @property
    def marcador(self):
        return self.base / ".migrado"

    @property
    def progression(self):
        return self.base / "progression.json"

    @property
    def appearance(self):
        return self.base / "appearance.json"

    @property
    def care(self):
        return self.base / "care.json"

    @property
    def cognitive(self):
        return self.base / "cognitive_v3.json"

    @property
    def inventory(self):
        return self.base / "inventory.json"

    @property
    def shop(self):
        return self.base / "shop.json"

    @property
    def daily_reports(self):
        return self.base / "daily_reports.json"

    def todos(self):
        return [self.nervous, self.episodes, self.preferences, self.drives, self.protest,
                self.sad_protest, self.conditioning, self.castigo]


@dataclass(frozen=True)
class ConteudoPaths:
    proprio: Path
    comum: Path

    def resolver(self, nome):
        for base in (self.proprio, self.comum):
            if (base / nome).exists():
                return base / nome
        return self.proprio / nome

    @property
    def memes(self):
        return self.resolver("memes")

    @property
    def memes_trabalho(self):
        return self.resolver("memes/trabalhando")

    @property
    def fotos(self):
        return self.resolver("fotos")

    @property
    def notes(self):
        return self.resolver("recadinhos.txt")

    @property
    def notes_sad(self):
        return self.resolver("recadinhos_tristes.txt")

    @property
    def signs(self):
        return self.resolver("cartazes.txt")

    @property
    def bolinha_tenis(self):
        return self.resolver("bolinha_tenis.png")

    @property
    def bolinha_papel(self):
        return self.resolver("bolinha_papel.png")

    @property
    def notebook(self):
        return self.resolver("notebook.png")


@dataclass(frozen=True)
class Paths:
    root: Path | None = None
    bundle_root: Path | None = None
    data_root: Path | None = None

    @property
    def _bundle(self) -> Path:
        if self.bundle_root is not None:
            return Path(self.bundle_root)
        if self.root is not None:
            return Path(self.root)
        return default_bundle_root()

    @property
    def _data(self) -> Path:
        if self.data_root is not None:
            return Path(self.data_root)
        if self.root is not None:
            return Path(self.root)
        return default_data_root()

    @property
    def assets(self):
        return self._bundle / "assets"

    @property
    def art(self):
        return self.assets / "art"

    @property
    def comum(self):
        return self.assets / "comum"

    @property
    def pets(self):
        return self._bundle / "pets"

    @property
    def custom_pets(self):
        return self.memory / "custom_pets"

    @property
    def writable_pets(self):
        return self.custom_pets if self._bundle != self._data else self.pets

    def definicao(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        cand = self.custom_pets / f"{pet_id}.json"
        if cand.is_file():
            return cand
        return self.pets / f"{pet_id}.json"

    def conteudo(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        custom_dir = self.custom_pets / pet_id
        if custom_dir.is_dir():
            return ConteudoPaths(custom_dir, self.comum)
        return ConteudoPaths(self.pets / pet_id, self.comum)


    @property
    def memory(self):
        return self._data / "memory"

    @property
    def permissions(self):
        return self.memory / "permissions.json"

    @property
    def timeline(self):
        return self.memory / "timeline.csv"

    @property
    def panels(self):
        return self.memory / "panels.json"

    @property
    def log(self):
        return self.memory / "logs" / "pestinha.log"

    @property
    def routine(self):
        return self.memory / "routine.json"

    @property
    def ai_config(self):
        return self.memory / "ai_chat.json"

    @property
    def plus_prefs(self):
        return self.memory / "plus_prefs.json"

    @property
    def lockscreen_image(self):
        return self.memory / "lockscreen_pet.png"

    @property
    def news_cache(self):
        return self.memory / "news_cache.json"

    @property
    def weather_cache(self):
        return self.memory / "weather_cache.json"


    @property
    def memoria_dos_pets(self):
        return self.memory / "pets"

    @property
    def legado(self):
        return self.memory / "legado"

    def pet(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        return PetPaths(self.memoria_dos_pets / pet_id)

    def pet_legado(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        return PetPaths(self.memory, nome_rede=f"{pet_id}_nervous.json")
