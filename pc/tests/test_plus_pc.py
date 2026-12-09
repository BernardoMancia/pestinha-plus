from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha.body.desenho_rosto import ACESSORIOS, aparencia_de, aparencia_para_dict, draw_face
from pestinha.core.emotion import EYE_SHAPES
from pestinha.core.slingshot_model import ANCHOR_X, ANCHOR_Y, SlingshotModel
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore
from pestinha.ui.plus_hub import PlusHubDialog
from pestinha.world.arcade_brick import BrickGameWindow
from pestinha.world.arcade_slingshot import SlingshotGameWindow
from pestinha.world.sound_engine import RECIPES, SoundEngine


def _make_app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    import pestinha.app as app_mod
    monkeypatch.setattr(app_mod, "PanicHotkey", lambda: SimpleNamespace(ok=True, pressed=Mock()))
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    paths.definicao("bryan").write_text('{"nome": "Bryan", "seed": 7}', encoding="utf-8")
    paths.definicao("mimir").write_text('{"nome": "Mimir", "seed": 104729}', encoding="utf-8")
    store = SettingsStore(paths)
    app = app_mod.PestinhaApp(store, paths)
    for timer in app.findChildren(app_mod.QTimer):
        timer.stop()
    return app


def test_layered_accessories_render_all_11():
    QApplication.instance() or QApplication([])
    ap = aparencia_de({
        "moldura": "#4fc3f7",
        "olho": "#80deea",
        "acessorios": {name: "#ffd54f" for name in ACESSORIOS},
    })
    assert len(ap.acessorios) == 25
    back = aparencia_para_dict(ap)
    assert set(back["acessorios"].keys()) == set(ACESSORIOS)

    img = QImage(200, 200, QImage.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.translate(100, 100)
    draw_face(p, dict(EYE_SHAPES["feliz"]), aparencia=ap)
    p.end()
    assert img.pixelColor(100, 100).alpha() > 0


def test_sound_engine_synthesizes_valid_wav():
    eng = SoundEngine(enabled=True, volume=0.4)
    for name in RECIPES:
        wav = eng.get_wav(name)
        assert wav.startswith(b"RIFF") and b"WAVE" in wav[:16]
        assert len(wav) > 100


def test_slingshot_model_launch_trajectory_and_hit():
    events = []
    m = SlingshotModel(on_event=lambda k, x, y: events.append(k))
    assert m.state == "READY"
    assert m.remaining_targets() > 0

    m.pull(ANCHOR_X - 70, ANCHOR_Y + 35)
    assert m.state == "AIMING"
    traj = m.preview_trajectory()
    assert len(traj) >= 3
    assert m.release() is True
    assert m.state == "FLYING"
    assert "launch" in events

    for _ in range(400):
        m.tick(0.016)
        if m.state != "FLYING":
            break
    assert m.state in ("READY", "WON", "OVER")


def test_pc_arcade_windows_render_offscreen():
    QApplication.instance() or QApplication([])
    bw = BrickGameWindow()
    bw.launch()
    bw._tick()
    bw.repaint()
    bw.close()

    sw = SlingshotGameWindow()
    sw.model.pull(ANCHOR_X - 60, ANCHOR_Y + 25)
    sw.model.release()
    sw._tick()
    sw.repaint()
    sw.close()


def test_duo_mode_hub_cares_and_unified_backup_in_app(tmp_path, monkeypatch):
    app = _make_app(tmp_path, monkeypatch)
    assert app.perform_care("feed")
    assert app.progression.xp > 0

    assert app.toggle_duo("mimir") is True
    assert app.duo.active and app.duo.buddy_id == "mimir"
    app.duo.think(0.1, app.pet.body, "feliz", 100.0)
    app.duo.frame(0.016, app.bounds(), [], app.pet.body, app.ball.body, True, 100.0)
    assert app.toggle_duo() is False
    assert not app.duo.active

    hub = PlusHubDialog(app, initial_tab=0)
    hub.refresh_all()
    bundle = app.build_unified_bundle(scope="full")
    assert bundle["format"] == "pestinha-plus" and bundle["version"] == 2
    app.restore_unified_bundle(bundle)
    hub.close()
    app.quit()
