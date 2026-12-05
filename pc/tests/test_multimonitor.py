import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from PySide6.QtWidgets import QApplication

from pestinha.body.behavior import Behavior
from pestinha.body.pet_state import PetState
from pestinha.core.physics import Body
from pestinha.core.screens import (
    clamp_point_to_screen,
    find_neighbor,
    has_horizontal_path,
    screen_for_point,
    screen_index_for_point,
    union_bounds,
)
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore


ODYSSEY = (0.0, 0.0, 1920.0, 1032.0)
SAMSUNG_LEFT = (-1366.0, 53.0, 0.0, 773.0)
USER_DUAL = [ODYSSEY, SAMSUNG_LEFT]

EQUAL_DUAL = [(0.0, 0.0, 1920.0, 1040.0), (1920.0, 0.0, 3840.0, 1040.0)]
TRIPLE = [(-1920.0, 0.0, 0.0, 1040.0), (0.0, 0.0, 1920.0, 1040.0), (1920.0, 0.0, 3840.0, 1040.0)]
STACKED = [(0.0, 0.0, 1920.0, 1040.0), (0.0, -1080.0, 1920.0, -40.0)]
SMALL_STEP = [(0.0, 0.0, 1920.0, 1080.0), (1920.0, 0.0, 3840.0, 1040.0)]
TASKBAR_GAP = [(0.0, 0.0, 1860.0, 1040.0), (1920.0, 0.0, 3840.0, 1040.0)]


def _qapp():
    return QApplication.instance() or QApplication([])


def test_screen_topology_helpers():
    assert union_bounds(USER_DUAL) == (-1366.0, 0.0, 1920.0, 1032.0)
    assert screen_index_for_point(500.0, 500.0, USER_DUAL) == 0
    assert screen_index_for_point(-500.0, 400.0, USER_DUAL) == 1
    assert screen_for_point(-500.0, 400.0, USER_DUAL) == SAMSUNG_LEFT
    assert find_neighbor(0, "left", 500.0, USER_DUAL) == 1
    assert find_neighbor(1, "right", 500.0, USER_DUAL) == 0
    assert find_neighbor(0, "right", 500.0, USER_DUAL) is None
    assert has_horizontal_path(0, 1, USER_DUAL) is True
    assert has_horizontal_path(0, 2, TRIPLE) is True
    assert has_horizontal_path(0, 1, STACKED) is False
    assert clamp_point_to_screen(-2000.0, 2000.0, 60.0, 45.0, ODYSSEY) == (60.0, 987.0)


def test_equal_dual_seamless_walk_and_outer_walls():
    b = Body(1820.0, 1040.0 - 45.0, 60.0, 45.0)
    b.grounded = True
    b.surface = 1040.0
    for _ in range(90):
        b.vx = 200.0
        b.step(1 / 60, EQUAL_DUAL[0], [], screens=EQUAL_DUAL, allow_step_jump=True)
    assert b.x > 2020.0
    assert screen_index_for_point(b.x, b.y, EQUAL_DUAL) == 1
    assert b.pop_impacts() == []

    b2 = Body(3770.0, 500.0, 60.0, 45.0)
    b2.vx = 1800.0
    b2.step(1 / 60, EQUAL_DUAL[1], [], screens=EQUAL_DUAL, allow_step_jump=True)
    assert b2.x <= 3840.0 - 60.0 + 1e-3
    assert b2.vx < 0.0
    assert b2.pop_impacts()


def test_user_setup_odyssey_to_samsung_auto_leap_and_return_drop():
    b = Body(180.0, 1032.0 - 45.0, 60.0, 45.0)
    b.grounded = True
    b.surface = 1032.0
    leaped = False
    for _ in range(240):
        if b.grounded and b.x > -240.0:
            b.vx = -220.0
        b.step(1 / 60, ODYSSEY, [], screens=USER_DUAL, allow_step_jump=True)
        if not b.grounded and b.vy < -500.0:
            leaped = True
    assert leaped is True
    assert screen_index_for_point(b.x, b.y, USER_DUAL) == 1
    assert b.x < -80.0
    assert b.grounded is True
    assert b.y + b.extents()[1] == pytest.approx(773.0, abs=2.0)

    for _ in range(240):
        if b.grounded and b.x < 240.0:
            b.vx = 220.0
        b.step(1 / 60, SAMSUNG_LEFT, [], screens=USER_DUAL, allow_step_jump=True)
    assert screen_index_for_point(b.x, b.y, USER_DUAL) == 0
    assert b.x > 120.0
    assert b.grounded is True
    assert b.y + b.extents()[1] == pytest.approx(1032.0, abs=2.0)


def test_drag_drop_and_throw_between_unequal_monitors():
    b = Body(-600.0, 300.0, 60.0, 45.0)
    for _ in range(240):
        b.step(1 / 60, SAMSUNG_LEFT, [], screens=USER_DUAL, allow_step_jump=True)
    assert b.grounded is True
    assert b.y + b.extents()[1] == pytest.approx(773.0, abs=2.0)
    assert -1366.0 <= b.x <= 0.0

    b_throw = Body(140.0, 500.0, 60.0, 45.0)
    b_throw.vx = -900.0
    b_throw.vy = -120.0
    for _ in range(240):
        b_throw.step(1 / 60, ODYSSEY, [], screens=USER_DUAL, allow_step_jump=True)
    assert screen_index_for_point(b_throw.x, b_throw.y, USER_DUAL) == 1
    assert b_throw.grounded is True
    assert b_throw.y + b_throw.extents()[1] == pytest.approx(773.0, abs=2.0)


def test_small_step_and_taskbar_gap_crossing():
    b = Body(1820.0, 1080.0 - 45.0, 60.0, 45.0)
    b.grounded = True
    b.surface = 1080.0
    for _ in range(120):
        b.vx = 180.0
        b.step(1 / 60, SMALL_STEP[0], [], screens=SMALL_STEP, allow_step_jump=True)
    assert screen_index_for_point(b.x, b.y, SMALL_STEP) == 1
    assert b.grounded is True
    assert b.y + b.extents()[1] == pytest.approx(1040.0, abs=2.0)

    b_gap = Body(1780.0, 1040.0 - 45.0, 60.0, 45.0)
    b_gap.grounded = True
    b_gap.surface = 1040.0
    for _ in range(120):
        b_gap.vx = 200.0
        b_gap.step(1 / 60, TASKBAR_GAP[0], [], screens=TASKBAR_GAP, allow_step_jump=True)
    assert screen_index_for_point(b_gap.x, b_gap.y, TASKBAR_GAP) == 1
    assert b_gap.x > 1980.0


def test_stacked_monitors_floor_upward_and_fast_downward_throw():
    b_top = Body(500.0, -400.0, 60.0, 45.0)
    for _ in range(240):
        b_top.step(1 / 60, STACKED[1], [], screens=STACKED, allow_step_jump=True)
    assert screen_index_for_point(b_top.x, b_top.y, STACKED) == 1
    assert b_top.grounded is True
    assert b_top.y + b_top.extents()[1] == pytest.approx(-40.0, abs=2.0)

    b_up = Body(500.0, 100.0, 60.0, 45.0)
    b_up.vy = -1200.0
    for _ in range(240):
        b_up.step(1 / 60, STACKED[0], [], screens=STACKED, allow_step_jump=True)
    assert screen_index_for_point(b_up.x, b_up.y, STACKED) == 1
    assert b_up.grounded is True

    b_down = Body(500.0, -200.0, 60.0, 45.0)
    b_down.vy = 1100.0
    b_down.drop_through = True
    for _ in range(240):
        b_down.step(1 / 60, STACKED[1], [], screens=STACKED, allow_step_jump=True)
    assert screen_index_for_point(b_down.x, b_down.y, STACKED) == 0
    assert b_down.grounded is True
    assert b_down.y + b_down.extents()[1] == pytest.approx(1040.0, abs=2.0)


def test_hot_unplug_rescue_returns_pet_to_primary_monitor():
    b = Body(-800.0, 720.0, 60.0, 45.0)
    b.grounded = True
    b.surface = 773.0
    for _ in range(200):
        b.step(1 / 60, ODYSSEY, [], screens=[ODYSSEY], allow_step_jump=True)
    assert 0.0 <= b.x <= 1920.0
    assert b.grounded is True
    assert b.y + b.extents()[1] == pytest.approx(1032.0, abs=2.0)


def test_behavior_follows_cursor_across_screens_and_requests_portal_when_stacked():
    st = PetState()
    b = Body(400.0, 1032.0 - 45.0, 60.0, 45.0)
    b.grounded = True
    beh = Behavior(b, st, None)
    beh.emotion = "curioso"
    target = beh._pick_target((-500.0, 400.0), 0.0, 1920.0, screens=USER_DUAL, cur_idx=0)
    assert target is not None and target < 0.0
    assert beh.travel_target_screen == 1

    b_st = Body(500.0, 1040.0 - 45.0, 60.0, 45.0)
    b_st.grounded = True
    beh_st = Behavior(b_st, PetState(), None)
    beh_st.emotion = "feliz"
    for _ in range(60):
        beh_st._pick_target((500.0, 500.0), 0.0, 1920.0, screens=STACKED, cur_idx=0)
        if beh_st.pending_portal_target is not None:
            break
    assert beh_st.pending_portal_target is not None
    assert beh_st.pending_portal_target[0] == 1


def test_app_send_to_screen_cycle_and_confinement(tmp_path, monkeypatch):
    _qapp()
    import pestinha.app as app_mod

    fake_infos = [
        {"index": 0, "name": "Odyssey", "label": "Tela 1 · Odyssey (Principal)", "primary": True,
         "avail": ODYSSEY, "geom": ODYSSEY, "dpr": 1.0},
        {"index": 1, "name": "SAMSUNG", "label": "Tela 2 · SAMSUNG", "primary": False,
         "avail": SAMSUNG_LEFT, "geom": SAMSUNG_LEFT, "dpr": 1.0},
    ]
    monkeypatch.setattr(app_mod, "PanicHotkey", lambda: SimpleNamespace(ok=True, pressed=Mock()))
    monkeypatch.setattr(app_mod, "screen_infos", lambda: fake_infos)
    monkeypatch.setattr(
        app_mod,
        "active_screen_rects",
        lambda multi=True: [i["avail"] for i in (fake_infos if multi else fake_infos[:1])],
    )

    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    app = app_mod.PestinhaApp(store, paths)
    for timer in app.findChildren(app_mod.QTimer):
        timer.stop()
    try:
        assert app.perms["multi_monitor"] is True
        assert len(app.screens()) == 2
        assert app.current_screen_index() == 0

        assert app.send_to_screen(1, instant=False) is True
        assert app.behavior.mission is not None and app.behavior.mission[0] == "cross"
        assert app.behavior.travel_target_screen == 1

        assert app.send_to_screen(1, instant=True) is True
        assert app.current_screen_index() == 1
        assert app.bounds() == SAMSUNG_LEFT
        assert -1366.0 <= app.pet.body.x <= 0.0

        app.apply_perms({**app.perms, "multi_monitor": False})
        assert len(app.screens()) == 1
        assert app.current_screen_index() == 0
        assert 0.0 <= app.pet.body.x <= 1920.0
    finally:
        app.tray.icon.hide()
        app.pet.close()
        app.ball.close()
        app.mesa.fechar()
        app.festa.fechar()
        app.revolucao.fechar()
