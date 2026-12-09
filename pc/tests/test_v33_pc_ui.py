import os
import time

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pestinha.app import PestinhaApp
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore
from pestinha.store import write_json
from pestinha.ui.icons import vector_icon
from pestinha.world.sound_engine import SoundEngine


@pytest.fixture
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_app(tmp_path):
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    write_json(paths.definicao("bryan"), {"nome": "Pet", "seed": 7})
    store = SettingsStore(paths)
    store.perms["ativo"] = True
    return PestinhaApp(store, paths=paths)


def test_v33_icons_and_sound_recipes(qapp):
    for kind in ("backpack", "news", "weather", "markets", "health", "terminal", "shop", "coin", "laser", "musicbox", "treat", "report", "lock_item"):
        ic = vector_icon(kind, 20, "#63e56f")
        assert not ic.isNull()
    se = SoundEngine(enabled=True, volume=0.4)
    for name in ("pickup", "stow", "coin", "news", "weather", "chime"):
        assert len(se.get_wav(name)) > 44
    se.close()


def test_v33_pc_backpack_toys_shop_petos_and_hub(qapp, tmp_path):
    app = _make_app(tmp_path)
    try:
        assert app.inventory.is_out("ball")
        assert app.inventory.is_out("notebook")
        assert app.inventory.is_owned("laser")
        assert len(app.inventory.items) == 14

        res_buy = app.buy_shop_item("laser")
        assert res_buy["ok"]
        assert app.inventory.is_owned("laser")

        ok_take, _ = app.inventory_ctl.request_take("laser", auto=False, announce=False)
        assert ok_take and app.laser_toy.isVisible()

        ok_stow, _ = app.inventory_ctl.request_stow("ball", auto=False, walk_first=True, announce=False)
        assert ok_stow and app.inventory_ctl.mission is not None
        app.pet.body.x = app.ball.body.x
        app.pet.body.y = app.ball.body.y
        app.inventory_ctl.tick_frame(0.016, time.monotonic(), app.bounds(), app.screens())
        assert app.inventory_ctl.mission is None
        assert app.ball_stored and not app.inventory.is_out("ball")

        app.inventory.set_locked("ball", True)
        ok_auto, _ = app.inventory_ctl.request_take("ball", auto=True, announce=False)
        assert not ok_auto
        app.inventory.set_locked("ball", False)

        ok_treat, _ = app.inventory_ctl.request_take("treat", auto=False, announce=False)
        assert ok_treat and app.treat_toy.isVisible()
        app.pet.body.x = app.treat_toy.body.x
        app.pet.body.y = app.treat_toy.body.y
        app.inventory_ctl.tick_frame(0.016, time.monotonic(), app.bounds(), app.screens())
        assert not app.treat_toy.isVisible()

        app.pet.weather_fx = "rain"
        app.pet.has_umbrella = True
        app.pet.repaint()
        app.pet.weather_fx = "cold"
        app.pet.has_scarf = True
        app.pet.repaint()
        app.pet.weather_fx = "hot"
        app.pet.repaint()

        app.mesa.caderno.set_theme("cyberpunk")
        app.mesa.caderno.set_active_app("news")
        app.mesa.caderno.repaint()

        clicked_urls = []
        app.speech_bubble.action_clicked.connect(clicked_urls.append)
        app.speech_bubble.say(
            "Manchete teste",
            QColor("#63e56f"),
            icon="📰",
            duration=5.0,
            action_url="https://g1.globo.com/teste",
        )
        ev = QMouseEvent(
            QMouseEvent.MouseButtonPress,
            QPointF(10, 10),
            QPointF(10, 10),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        app.speech_bubble.mousePressEvent(ev)
        assert clicked_urls == ["https://g1.globo.com/teste"]

        app.open_pet_os("studio")
        assert app.pet_os_dialog is not None and app.pet_os_dialog.isVisible()
        res_help = app.pet_computer_svc.execute_terminal_command("/ajuda")
        assert res_help["ok"] and "/noticias" in res_help["output"]
        res_saude = app.pet_computer_svc.execute_terminal_command("/saude")
        assert res_saude["ok"]
        res_rep = app.pet_computer_svc.execute_terminal_command("/relatorio")
        assert res_rep["ok"] and "Cápsula Diária" in res_rep["output"]
        res_moedas = app.pet_computer_svc.execute_terminal_command("/moedas")
        assert res_moedas["ok"] and "Pesticoins" in res_moedas["output"]

        app.open_plus_hub(9)
        assert app.plus_hub is not None and app.plus_hub.tabs.count() == 11
        app.plus_hub.tabs.setCurrentIndex(10)
        app.plus_hub.refresh_all()
        app.save()
        assert app.pet_paths.inventory.exists()
        assert app.pet_paths.shop.exists()
        assert app.pet_paths.daily_reports.exists()

        app.mesa.tick(1.0, {}, 12.0, True, app.behavior.play)
        assert app.mesa.sentado is True
        app.on_drag_started()
        assert app.mesa.sentado is False
        assert app.pet_state.at_desk is False
    finally:
        app.quit()
