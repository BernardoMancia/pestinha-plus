import os
import sys

from PySide6.QtWidgets import QApplication, QMainWindow

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.body.behavior import Behavior
from pestinha.body.pet import PetWindow
from pestinha.body.pet_state import PetState
from pestinha.core.physics import Body
from pestinha.core.protesto import Protesto
from pestinha.mind.hide_ctl import HideBehindController
from pestinha.mind.protest_ctl import ProtestController
from pestinha.paths import Paths
from pestinha.plataforma.zorder import (
    ensure_always_on_top,
    has_obstructing_window_above,
    is_window_still_valid,
    is_window_topmost,
    place_behind_window,
)
from pestinha.settings_store import SettingsStore
from pestinha.store import write_json
from pestinha.world.cartazes import SignThing
from pestinha.world.mischief import MischiefEngine
from pestinha.world.objetos import NoteThing, Thing


def _qapp():
    return QApplication.instance() or QApplication([])


def test_esconder_janelas_defaults_false_for_always_on_top_reliability():
    assert config.DEFAULT_PERMISSIONS["esconder_janelas"] is False


def test_hide_controller_keeps_front_watchdog_active_when_blocked():
    guards = []
    ctrl = HideBehindController(
        get_window_fn=lambda _ex, _inf: {"hwnd": 700, "rect": (200.0, 120.0, 1000.0, 800.0), "process": "notepad.exe"},
        valid_window_fn=lambda hwnd, _inf: (200.0, 120.0, 1000.0, 800.0) if hwnd == 700 else None,
        behind_fn=lambda _p, _t: True,
        topmost_fn=lambda _p: True,
        ensure_topmost_fn=lambda ph, force=False: guards.append((ph, force)) or True,
    )
    body = Body(600.0, 700.0, 48.0, 44.0)
    body.grounded = True
    screen = (0.0, 0.0, 1920.0, 1032.0)

    ctrl.tick(
        10.0, 42, body, (10.0, 10.0), screen, set(),
        emotion="triste", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=True, dt=0.016,
    )
    assert len(guards) == 1 and guards[0] == (42, False)

    ctrl.tick(
        11.0, 42, body, (10.0, 10.0), screen, set(),
        emotion="observando", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=False, asleep=False, blocked=True, dt=0.016,
    )
    assert len(guards) == 2 and guards[1] == (42, False)


def test_hide_controller_rejects_full_width_windows_and_idle_or_triste_autohide():
    screen = (0.0, 0.0, 1920.0, 1032.0)
    fullish = {"hwnd": 801, "rect": (10.0, 10.0, 1910.0, 1020.0), "process": "chrome.exe"}
    ctrl_full = HideBehindController(
        get_window_fn=lambda _ex, _inf: fullish,
        valid_window_fn=lambda _h, _inf: fullish["rect"],
        behind_fn=lambda _p, _t: True,
        topmost_fn=lambda _p: True,
    )
    body = Body(900.0, 500.0, 48.0, 44.0)
    body.grounded = True
    assert ctrl_full.enter_hide(10.0, 99, body, screen, set(), manual=True) is None
    assert ctrl_full.hidden is False

    normal = {"hwnd": 802, "rect": (300.0, 140.0, 1100.0, 820.0), "process": "notepad.exe"}
    ctrl_norm = HideBehindController(
        get_window_fn=lambda _ex, _inf: normal,
        valid_window_fn=lambda _h, _inf: normal["rect"],
        behind_fn=lambda _p, _t: True,
        topmost_fn=lambda _p: True,
    )
    for step in range(40):
        ev = ctrl_norm.tick(
            100.0 + step * 0.2, 99, body, (10.0, 10.0), screen, set(),
            emotion="triste", protest_stage=4, ninja_active=False, hide_motor_hz=0.0,
            allow_hide=True, asleep=False, blocked=False, idle_seconds=0.0, dt=0.2,
        )
        assert ev is None
        assert ctrl_norm.hidden is False

    for step in range(20):
        ev = ctrl_norm.tick(
            200.0 + step * 0.2, 99, body, (10.0, 10.0), screen, set(),
            emotion="assustado", protest_stage=0, ninja_active=True, hide_motor_hz=20.0,
            allow_hide=True, asleep=False, blocked=False, idle_seconds=60.0, dt=0.2,
        )
        assert ev is None
        assert ctrl_norm.hidden is False


def test_app_window_registry_and_bring_to_front(tmp_path):
    _qapp()
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    write_json(paths.definicao("bryan"), {"nome": "Pet", "seed": 7})
    store = SettingsStore(paths)
    pet_app = PestinhaApp(store, paths)
    try:
        pet_app.mesa.escondido = False
        pet_app.mesa.set_visible(True)
        excl = pet_app.window_reg.exclude_hwnds()
        assert int(pet_app.pet.winId()) in excl
        assert int(pet_app.mesa.caderno.winId()) in excl

        pet_app.hide_ctl.hidden = True
        pet_app.hide_ctl.target_hwnd = 99999
        pet_app.bring_to_front()
        assert pet_app.hide_ctl.hidden is False
        assert pet_app.hidden is False
        assert "front" in pet_app.tray.actions
    finally:
        pet_app.quit()


def test_win32_ensure_always_on_top_repromotes_even_when_topmost_bit_already_set():
    if sys.platform != "win32" or os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
        return
    import win32con
    import win32gui

    app = _qapp()
    pet = PetWindow(300, 300, PetState())
    pet.show()
    other_top = QMainWindow()
    other_top.setGeometry(220, 220, 420, 320)
    other_top.show()
    other_norm = QMainWindow()
    other_norm.setGeometry(180, 180, 500, 400)
    other_norm.show()
    app.processEvents()
    try:
        ph = int(pet.winId())
        th = int(other_top.winId())
        nh = int(other_norm.winId())
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
        win32gui.SetWindowPos(th, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
        app.processEvents()

        assert is_window_topmost(ph) is True
        assert has_obstructing_window_above(ph, exclude_hwnds={ph}) is True

        assert ensure_always_on_top(ph, force=False, exclude_hwnds={ph}) is True
        app.processEvents()
        assert has_obstructing_window_above(ph, exclude_hwnds={ph}) is False

        place_behind_window(ph, nh)
        app.processEvents()
        assert is_window_topmost(ph) is False
        assert ensure_always_on_top(ph, force=False, exclude_hwnds={ph}) is True
        app.processEvents()
        assert is_window_topmost(ph) is True
        assert has_obstructing_window_above(ph, exclude_hwnds={ph}) is False

        other_top.raise_()
        other_top.activateWindow()
        app.processEvents()
        if int(win32gui.GetForegroundWindow() or 0) == th:
            assert is_window_still_valid(nh, require_foreground=True) is None
    finally:
        pet.close()
        other_top.close()
        other_norm.close()
        app.processEvents()


def test_multimonitor_posters_never_split_across_screen_seam(tmp_path):
    _qapp()
    screens = [(0.0, 0.0, 1920.0, 1032.0), (-1366.0, 53.0, 0.0, 773.0)]
    paths = Paths(root=tmp_path)
    engine = MischiefEngine(paths.conteudo("bryan"))
    try:
        poster = Thing(254, 254)
        engine.attach(poster, -20.0, 860.0, bounds=screens[1], screens=screens)
        engine.release(poster, bounds=screens[1], screens=screens)

        for _ in range(120):
            engine.tick(0.033, screens[0][3], screens=screens, bounds=screens[0])

        hw, hh = poster.width() / 2.0, poster.height() / 2.0
        assert poster.x - hw >= screens[1][0]
        assert poster.x + hw <= screens[1][2]
        assert poster.y - hh >= screens[1][1]
        assert poster.y + hh <= screens[1][3]
        assert poster.resting is True

        note = NoteThing("Bilhete na costura das telas")
        engine.attach(note, -10.0, 760.0)
        note.carried = False
        note.resting = True
        engine.tick(0.016, screens[0][3], screens=screens, bounds=screens[0])
        nhw, nhh = note.width() / 2.0, note.height() / 2.0
        assert note.x - nhw >= screens[1][0]
        assert note.x + nhw <= screens[1][2]
        assert note.y - nhh >= screens[1][1]
        assert note.y + nhh <= screens[1][3]

        body = Body(-80.0, 729.0, 48.0, 44.0)
        body.grounded = True
        state = PetState()
        beh = Behavior(body, state, engine)
        delivered = Thing(254, 254)
        beh.start_mission(("deliver", delivered), screens[1], (500.0, 500.0), 10.0, screens=screens)
        assert beh.mission is not None and beh.mission[0] == "deliver"
        target_x = beh.mission[2]
        assert target_x >= screens[0][0] + delivered.width()
        assert target_x <= screens[0][2] - delivered.width()
        beh.drop_carried(bounds=screens[0], screens=screens)
        dhw, dhh = delivered.width() / 2.0, delivered.height() / 2.0
        assert delivered.x - dhw >= screens[0][0]
        assert delivered.x + dhw <= screens[0][2]
        assert delivered.y - dhh >= screens[0][1]
        assert delivered.y + dhh <= screens[0][3]
    finally:
        engine.clear()


def test_multimonitor_protest_sign_stays_inside_single_screen(tmp_path):
    _qapp()
    screens = [(0.0, 0.0, 1920.0, 1032.0), (-1366.0, 53.0, 0.0, 773.0)]
    body = Body(-6.0, 110.0, 48.0, 44.0)
    pr = Protesto(tmp_path / "signs.txt", tmp_path / "protest.json")
    pr.stage = 2
    sign = SignThing("Cartaz de teste na borda", "march")
    pr.sign = sign
    ctl = ProtestController(pr, body, None, None, None, PetState(), lambda: False)
    try:
        ctl.carry(10.0, asleep=False, screens=screens)
        hw, hh = sign.width() / 2.0, sign.height() / 2.0
        assert sign.x - hw >= screens[1][0]
        assert sign.x + hw <= screens[1][2]
        assert sign.y - hh >= screens[1][1]
        assert sign.y + hh <= screens[1][3]
    finally:
        ctl.drop_sign()
