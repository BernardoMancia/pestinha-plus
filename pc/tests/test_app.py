import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    return app


@pytest.fixture
def buddy(qapp, tmp_path):
    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    store.update(dict(config.DEFAULT_PERMISSIONS, travessuras=True))
    app = PestinhaApp(store, paths)
    yield app
    app.floats.hidden_by_tray = True
    for w in list(app.floats.windows.values()):
        w.close()
    app.mischief.clear()
    app.tray.icon.hide()


def test_permissoes_voltam_como_foram_deixadas(tmp_path):
    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    store.update({"memes": False, "fotos": True})
    again = SettingsStore(paths)
    assert again["memes"] is False and again["fotos"] is True


def test_panico_fica_desligado_ao_reabrir(tmp_path):
    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    store.panic()
    assert SettingsStore(paths)["ativo"] is False


def test_modo_teste_mostra_os_paineis(buddy):
    buddy.apply_perms(dict(buddy.perms, modo_teste=True, ativo=True))
    assert buddy.floats.windows.get("neural") is not None
    assert buddy.floats.windows["neural"].isVisible()
    assert buddy.floats.windows["greve"].isVisible()
    buddy.apply_perms(dict(buddy.perms, modo_teste=False))
    assert not buddy.floats.windows["neural"].isVisible()


def test_painel_arrastado_salva_a_posicao(buddy, tmp_path):
    buddy.apply_perms(dict(buddy.perms, modo_teste=True, ativo=True))
    w = buddy.floats.windows["greve"]
    start = QPointF(w.mapToGlobal(w.rect().center()))
    end = start + QPointF(-120, 80)

    def ev(kind, p):
        return QMouseEvent(kind, p, p, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)

    w.mousePressEvent(ev(QMouseEvent.MouseButtonPress, start))
    w.mouseMoveEvent(ev(QMouseEvent.MouseMove, end))
    w.mouseReleaseEvent(ev(QMouseEvent.MouseButtonRelease, end))
    saved = buddy.paths.panels
    assert saved.exists()
    from pestinha.world.arrastavel import load_positions
    assert load_positions(saved)["greve"] == [w.x(), w.y()]


def test_painel_nao_entra_na_lista_de_pouso(buddy):
    buddy.apply_perms(dict(buddy.perms, modo_teste=True, ativo=True))
    buddy.floats.windows["greve"].move(100, 100)
    buddy.floats.windows["neural"].move(100, 500)
    handles = {int(w.winId()) for w in buddy.floats.windows.values()}
    buddy.scan_windows()
    assert not [p for p in buddy.platforms if p[0] in handles]


def test_protesto_sobe_e_o_carinho_leva_ao_acordo(buddy):
    buddy.apply_perms(dict(buddy.perms, modo_teste=True))
    pr = buddy.protest
    pr.grievance = 0.8
    t = 0.0
    while pr.stage < 3 and t < 200:
        change = buddy.protest_ctl.tick(0.1, buddy.pet_state.tone, buddy.prof, False, t)
        if change:
            buddy.protest_ctl.on_stage(*change)
        t += 0.1
    assert pr.stage == 3
    buddy.protest_ctl.carry(pr.respawn_at + 1.0, asleep=False)
    assert pr.sign is not None

    pr.last_caress = 1e18
    buddy.protest_ctl.on_stage(3, 0)
    assert pr.sign is not None and pr.sign.text == "ACORDO FECHADO"


def test_repressao_aumenta_a_insatisfacao(buddy):
    pr = buddy.protest
    pr.grievance = 0.3
    pr.stage = 2
    buddy.protest_ctl.on_stage(1, 2)
    sign = pr.sign
    before = pr.grievance
    buddy.protest_ctl.on_sign_clicked(sign)
    assert pr.grievance > before and pr.repressions == 1


def test_dormir_e_acordar_pela_energia(buddy):
    body = buddy.pet.body
    body.grounded = True
    body.held = False
    buddy.drives.energy = 0.1
    buddy.sleep.tick(0.0, body, False, 0, None)
    assert buddy.sleep.asleep
    buddy.drives.energy = 1.0
    buddy.sleep.tick(0.0, body, False, 0, None)
    assert not buddy.sleep.asleep


def test_dormindo_nao_apronta(buddy):
    assert buddy.mischief_ctl.engine.available("dormindo", buddy.perms) == []
    assert buddy.mischief_ctl.engine.available("triste", buddy.perms) == []


def test_cutucada_habitua_na_rede(buddy):
    before = buddy.brain.efficacy()["POKE"]
    for _ in range(5):
        buddy.brain.stimulate({"POKE": 0.8})
        buddy.brain.step(100)
    assert buddy.brain.efficacy()["POKE"] < before
