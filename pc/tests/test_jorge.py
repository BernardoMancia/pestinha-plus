import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.core.nervous_system import CONNECTIONS, MOTOR_SPEC, SENSORY_SPEC, LIFBrain
from pestinha.core.protesto import DEFAULT_SIGNS, load_signs
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore

PATHS = Paths(root=ROOT)
POOLS = {post for _pre, post, _w, _d in CONNECTIONS}


def frases(pet_id):
    c = PATHS.conteudo(pet_id)
    textos = {t for lista in load_signs(c.signs).values() for t in lista}
    for arquivo in (c.notes, c.notes_sad):
        textos |= {linha.strip() for linha in arquivo.read_text(encoding="utf-8").splitlines()
                   if linha.strip() and not linha.lstrip().startswith("#")}
    return textos


def test_jorge_existe_e_e_selecionavel():
    pets = config.list_pets(PATHS)
    assert {"bryan", "jorge", "lula", "luna", "mimir"}.issubset(set(pets))
    jorge = config.load_pet(PATHS, "jorge")
    assert jorge["nome"] == "Jorge" and jorge["seed"] != config.load_pet(PATHS, "bryan")["seed"]
    assert len(jorge["temperamento"]) >= 8


def test_todo_temperamento_mexe_em_uma_ligacao_que_existe():
    validas = {f"{pre}->{post}" for pre, post, _w, _d in CONNECTIONS if pre in SENSORY_SPEC} | POOLS
    for pet in ("bryan", "jorge"):
        chaves = set(config.load_pet(PATHS, pet)["temperamento"])
        assert chaves <= validas, (pet, chaves - validas)


def test_mesmo_cerebro_outro_temperamento():
    jorge = config.load_pet(PATHS, "jorge")
    com = LIFBrain(seed=jorge["seed"], temperament=jorge["temperamento"])
    sem = LIFBrain(seed=jorge["seed"])
    pet_app = LIFBrain(seed=7, temperament=config.load_pet(PATHS, "bryan")["temperamento"])
    assert com.W.shape == pet_app.W.shape and com.N == pet_app.N
    assert all(com.pool(m[0]) == pet_app.pool(m[0]) for m in MOTOR_SPEC)

    def bloco(cerebro, pre, post):
        a, b = cerebro.pool(pre), cerebro.pool(post)
        return cerebro.W[a["start"]:a["start"] + a["n"], b["start"]:b["start"] + b["n"]].sum()

    for chave, ganho in jorge["temperamento"].items():
        pre, post = chave.split("->")
        assert np.isclose(bloco(com, pre, post), ganho * bloco(sem, pre, post)), chave
    assert np.isclose(bloco(com, "PRESO", "FRUSTRATION"), bloco(sem, "PRESO", "FRUSTRATION"))


def test_jorge_tem_conteudo_proprio_completo():
    c = PATHS.conteudo("jorge")
    placas = load_signs(c.signs)
    with open(c.signs, encoding="utf-8") as f:
        secoes = set(re.findall(r"^\[(\w+)\]", f.read(), re.M))
    assert secoes == set(DEFAULT_SIGNS)
    assert all(placas[s] for s in DEFAULT_SIGNS)
    assert config.Notes(c.notes).pick() and config.Notes(c.notes_sad).pick()
    assert c.bolinha_papel == PATHS.pets / "jorge" / "bolinha_papel.png"
    assert c.bolinha_tenis.parent == PATHS.comum and c.notebook.parent == PATHS.comum


def test_nada_exclusivo_de_um_aparece_no_outro():
    neutras = {t for lista in DEFAULT_SIGNS.values() for t in lista}
    em_comum = frases("jorge") & frases("bryan")
    assert em_comum <= neutras, em_comum - neutras
    textos = " ".join(frases("jorge")).upper()
    for marca in ("BRYAN", "ABAIXO O CURSOR", "A RAM É DE QUEM USA", "ABAIXO O GERENCIADOR", "ABAIXO O ALT+F4",
                  "CURSOR, RESPEITA", "470 NEURÔNIOS"):
        assert marca not in textos, marca
    textos_bryan = " ".join(frases("bryan")).upper()
    for marca in ("JORGE", "MENTORIA", "MINDSET", "JORGECOIN"):
        assert marca not in textos_bryan, marca


def test_satira_sem_nada_de_verdade():
    for texto in frases("jorge"):
        assert not re.search(r"https?://|www\.|\.com\b|R\$\s*\d|chave pix|@\w+\.\w+", texto, re.I), texto


def test_jorge_no_app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    import shutil
    import pestinha.app as app_mod
    shutil.copytree(PATHS.pets, tmp_path / "pets")
    shutil.copytree(PATHS.comum, tmp_path / "assets" / "comum")
    paths = Paths(root=tmp_path)
    SettingsStore(paths).update(dict(config.DEFAULT_PERMISSIONS, pet="jorge"))
    monkeypatch.setattr(app_mod, "PanicHotkey", lambda: SimpleNamespace(ok=True, pressed=Mock()))
    app = app_mod.PestinhaApp(SettingsStore(paths), paths)
    for timer in app.findChildren(app_mod.QTimer):
        timer.stop()
    jorge = frases("jorge")
    assert app.nome == "Jorge" and app.pet_paths == paths.pet("jorge")
    assert app.tray.icon.toolTip().startswith("Pestinha · Jorge")
    assert app.revolucao.sprite is not None
    assert app.mischief.notes.pick() in jorge
    assert set(app.castigo.cartazes) <= jorge and set(app.castigo.xingamentos) <= jorge
    for secao in DEFAULT_SIGNS:
        assert app.protest.pick(secao) in jorge
    assert "meme" in app.mischief.available("feliz", dict(app.perms, travessuras=True, memes=True))
