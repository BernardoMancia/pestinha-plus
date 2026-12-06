import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.body.pet_art import _MASK_CACHE, clear_cache, load_pet_art
from pestinha.paths import Paths
from pestinha.plataforma.media_context import MediaContextListener
from pestinha.settings_store import SettingsStore
from pestinha.ui.icons import vector_icon


@pytest.fixture
def buddy(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    store.update(dict(config.DEFAULT_PERMISSIONS, travessuras=True))
    inst = PestinhaApp(store, paths)
    yield inst
    inst.floats.hidden_by_tray = True
    for w in list(inst.floats.windows.values()):
        w.close()
    inst.mischief.clear()
    inst.revolucao.fechar()
    inst.tray.icon.hide()


def test_vector_icon_renders_all_icon_kinds():
    app = QApplication.instance() or QApplication([])
    assert app is not None
    kinds = [
        "hub", "care", "appearance", "studio", "trophy", "chat", "portal",
        "fun", "brain", "lock", "jetpack", "speed", "audio", "music",
        "vision", "hide", "monitor", "dance", "ninja", "drama", "cursor",
        "roulette", "bughunt", "slingshot", "arcade", "duo", "settings",
        "ball", "sleep", "work", "mischief", "corner", "protest", "neural",
        "poke", "caress", "qr", "sync", "pull", "push", "backup", "restore",
        "power", "close", "theme", "fireworks", "save", "sparkles", "shield", "pause",
    ]
    for kind in kinds:
        ic = vector_icon(kind, 18, "#63e56f")
        assert not ic.isNull(), kind
        pm = ic.pixmap(18, 18)
        assert pm.width() >= 18 and pm.height() >= 18


def test_single_window_paper_overlay_caps_window_count(buddy):
    now = time.monotonic()
    for _ in range(15):
        buddy.revolucao._atirar(now, (400, 300), buddy.pet.body, True)
    buddy.revolucao._mover(now + 0.05, 0.016, buddy.bounds(), (400, 300), (0, 0), [], screens=buddy.screens(), visivel=True)
    assert len(buddy.revolucao.papeis) == 15
    assert len(buddy.revolucao.janelas()) == 1
    buddy.revolucao.fechar()
    assert len(buddy.revolucao.janelas()) == 0


def test_pet_art_caches_alpha_mask_across_recolors():
    app = QApplication.instance() or QApplication([])
    assert app is not None
    clear_cache()
    pm1 = load_pet_art("bryan", QColor("#63e56f"), size=128)
    if pm1 is None:
        pytest.skip("art assets not present")
    before = len(_MASK_CACHE)
    pm2 = load_pet_art("bryan", QColor("#4fc3f7"), size=128)
    assert pm2 is not None
    assert len(_MASK_CACHE) == before


def test_adaptive_frame_timer_throttles_when_idle_and_ramps_on_motion(buddy):
    buddy.pet.body.grounded = True
    buddy.pet.body.vx = 0.0
    buddy.pet.body.vy = 0.0
    buddy.ball.body.vx = 0.0
    buddy.ball.body.vy = 0.0
    buddy._adapt_frame_rate(time.monotonic(), buddy.pet.body)
    assert buddy.frame_timer.interval() == 50

    buddy.pet.body.vx = 180.0
    buddy._adapt_frame_rate(time.monotonic(), buddy.pet.body)
    assert buddy.frame_timer.interval() == 16


def test_winrt_gsmtc_listener_starts_in_process_without_powershell():
    if sys.platform != "win32":
        pytest.skip("Windows-only WinRT check")
    listener = MediaContextListener(poll_interval=0.6)
    assert not hasattr(listener, "_gsmtc_proc")
    assert listener.start(force=True) is True
    time.sleep(0.4)
    snap = listener.snapshot()
    assert snap["running"] is True
    assert "gsmtc" in snap and isinstance(snap["gsmtc"], dict)
    listener.stop()
    assert listener.snapshot()["running"] is False


def test_focus_timer_persists_across_plus_hub_reopen_and_stops_ui_timers(buddy):
    buddy.open_plus_hub(0)
    hub1 = buddy.plus_hub
    assert hub1 is not None
    hub1.spin_pomo.setValue(10)
    hub1._toggle_pomodoro()
    assert buddy.focus_timer.running is True
    assert buddy.focus_timer.remaining == 600
    hub1.reject()
    assert not hub1._pomo_timer.isActive()
    assert not hub1._audio_timer.isActive()
    assert buddy.focus_timer.running is True
    buddy.open_plus_hub(0)
    hub2 = buddy.plus_hub
    assert "Foco ativo" in hub2.lbl_pomo.text()
    hub2._toggle_pomodoro()
    assert buddy.focus_timer.running is False
    hub2.reject()

