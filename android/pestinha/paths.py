import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent.parent)

ID_DE_PET = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")


def pet_id_valido(pet_id):
    return isinstance(pet_id, str) and bool(ID_DE_PET.match(pet_id))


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
    root: Path = ROOT


    @property
    def assets(self):
        return self.root / "assets"

    @property
    def comum(self):
        return self.assets / "comum"

    @property
    def pets(self):
        return self.root / "pets"

    def definicao(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        return self.pets / f"{pet_id}.json"

    def conteudo(self, pet_id):
        if not pet_id_valido(pet_id):
            raise ValueError(f"id de pet inválido: {pet_id!r}")
        return ConteudoPaths(self.pets / pet_id, self.comum)


    @property
    def memory(self):
        return self.root / "memory"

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
