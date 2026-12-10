import os
import random
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.body.behavior import Behavior
from pestinha.body.desenho_rosto import ACESSORIOS, aparencia_de, draw_face
from pestinha.body.pet_state import PetState
from pestinha.core.emotion import EYE_SHAPES
from pestinha.core.jetpack import MOBILITY_MODES, MOBILITY_PRESETS, JetpackFlight, normalize_mobility_mode
from pestinha.core.motor import MotorTone
from pestinha.core.pet_studio import ALL_ACCESSORIES
from pestinha.core.physics import Body
from pestinha.core.progression import ProgressionState
from pestinha.core.screens import screen_index_for_point
from pestinha.mind.hide_ctl import MAX_COOLDOWN_SECONDS, MAX_HIDE_SECONDS, MIN_COOLDOWN_SECONDS, MIN_HIDE_SECONDS, HideBehindController
from pestinha.paths import Paths
from pestinha.plataforma.zorder import ensure_always_on_top, is_window_topmost, set_always_on_top
from pestinha.settings_store import SettingsStore
from pestinha.store import write_json
from pestinha.ui.plus_hub import PlusHubDialog
from pestinha.world.sound_engine import SoundEngine

ROOT = Path(__file__).resolve().parent.parent


def _qapp():
    return QApplication.instance() or QApplication([])


def test_zorder_temporary_hide_timeout_cooldown_and_topmost_watchdog():
    top_guards = []
    z_ops = []
    win = {"hwnd": 9001, "rect": (260.0, 120.0, 1180.0, 840.0), "process": "chrome.exe"}

    ctrl = HideBehindController(
        get_window_fn=lambda _ex, _inf: win,
        valid_window_fn=lambda hwnd, _inf: win["rect"] if hwnd == 9001 else None,
        behind_fn=lambda ph, th: z_ops.append(("behind", ph, th)) or True,
        topmost_fn=lambda ph: z_ops.append(("topmost", ph)) or True,
        ensure_topmost_fn=lambda ph, force=False: top_guards.append((ph, force)) or True,
    )
    body = Body(1160.0, 500.0, 48.0, 44.0)
    body.grounded = True
    screen = (0.0, 0.0, 1920.0, 1032.0)

    ctrl.tick(
        1.0, 55, body, (100.0, 100.0), screen, set(),
        emotion="observando", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False, dt=0.016,
    )
    assert len(top_guards) == 1 and top_guards[0][0] == 55

    ev = ctrl.toggle_manual(10.0, 55, body, screen, set())
    assert ev is not None and ev["action"] == "entered"
    assert MIN_HIDE_SECONDS <= ctrl.max_dwell <= MAX_HIDE_SECONDS
    assert z_ops[-1] == ("behind", 55, 9001)

    still = ctrl.tick(
        10.0 + ctrl.max_dwell - 0.5, 55, body, (10.0, 10.0), screen, set(),
        emotion="triste", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False, dt=0.016,
    )
    assert still is None and ctrl.hidden is True

    expired = ctrl.tick(
        10.0 + ctrl.max_dwell + 0.1, 55, body, (10.0, 10.0), screen, set(),
        emotion="triste", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False, dt=0.016,
    )
    assert expired is not None and expired["action"] == "exited"
    assert ctrl.hidden is False
    assert z_ops[-1] == ("topmost", 55)
    assert MIN_COOLDOWN_SECONDS <= (ctrl.cooldown_until - (10.0 + ctrl.max_dwell + 0.1)) <= MAX_COOLDOWN_SECONDS

    blocked_by_cd = ctrl.tick(
        40.0, 55, body, (10.0, 10.0), screen, set(),
        emotion="assustado", protest_stage=3, ninja_active=True, hide_motor_hz=20.0,
        allow_hide=True, asleep=False, blocked=False, dt=0.2,
    )
    assert blocked_by_cd is None and ctrl.hidden is False

    ev2 = ctrl.enter_hide(200.0, 55, body, screen, set(), manual=False, duration=12.0)
    assert ev2 is not None and ctrl.hidden is True
    ev_fly = ctrl.tick(
        201.0, 55, body, (10.0, 10.0), screen, set(),
        emotion="feliz", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False, flying=True, dt=0.016,
    )
    assert ev_fly is not None and ev_fly["action"] == "exited" and ctrl.hidden is False


def test_mobility_presets_and_boosted_walking():
    assert MOBILITY_MODES == ("calmo", "ativo", "hiperativo")
    assert normalize_mobility_mode("desconhecido") == "ativo"

    tone = MotorTone()
    assert tone.speed() == 20.0
    s_calm = tone.mobility_speed(MOBILITY_PRESETS["calmo"]["speed_mult"], MOBILITY_PRESETS["calmo"]["min_speed"])
    s_act = tone.mobility_speed(MOBILITY_PRESETS["ativo"]["speed_mult"], MOBILITY_PRESETS["ativo"]["min_speed"])
    s_hyp = tone.mobility_speed(MOBILITY_PRESETS["hiperativo"]["speed_mult"], MOBILITY_PRESETS["hiperativo"]["min_speed"])
    assert s_calm < s_act < s_hyp
    assert s_act >= 95.0

    body = Body(900.0, 988.0, 48.0, 44.0)
    body.grounded = True
    state = PetState()
    beh = Behavior(body, state, mischief=None)
    beh.mobility_mode = "hiperativo"
    bounds = (0.0, 0.0, 1920.0, 1032.0)
    prof = config.PROFILES["normal"]

    moved = 0.0
    prev_x = body.x
    for step in range(240):
        t = step * 0.05
        beh.tick(0.05, t, (200.0, 400.0), bounds, prof, platforms=())
        body.step(0.05, bounds, platforms=())
        moved += abs(body.x - prev_x)
        prev_x = body.x
    assert moved > 700.0


def test_jetpack_flight_fuel_soft_landing_and_multimonitor_crossing():
    jp = JetpackFlight()
    screens = [(0.0, 0.0, 1920.0, 1032.0), (-1366.0, 53.0, 0.0, 773.0)]
    body = Body(300.0, 988.0, 48.0, 44.0)
    body.grounded = True

    ev = jp.trigger_flight(
        10.0,
        body,
        screens[0],
        screens=screens,
        platforms=(),
        cursor=(100.0, 300.0),
        mobility_mode="ativo",
        manual=True,
        preferred_mode="screen_cross",
    )
    assert ev["action"] == "takeoff"
    assert jp.flying is True and body.flying is True
    assert jp.target is not None and jp.target[0] < 0.0

    crossed_left = False
    t = 10.0
    for _ in range(360):
        t += 0.033
        jp.tick(
            0.033, t, body, screens[0], screens=screens, platforms=(), cursor=(100.0, 300.0),
            equipped=True, mobility_mode="ativo", emotion="feliz", drive=0.8,
        )
        body.step(0.033, screens[0], platforms=(), screens=screens, allow_step_jump=True)
        if body.x < -20.0:
            crossed_left = True
        if not jp.flying and not jp.landing and body.grounded:
            break

    assert crossed_left is True
    assert jp.flights_completed >= 1
    assert jp.flying is False and body.flying is False
    assert jp.fuel < 0.9

    fuel_before = jp.fuel
    for _ in range(120):
        t += 0.05
        jp.tick(
            0.05, t, body, screens[1], screens=screens, platforms=(), cursor=(100.0, 300.0),
            equipped=True, mobility_mode="calmo", emotion="dormindo",
        )
    assert jp.fuel > fuel_before and jp.fuel >= 0.95


def test_jetpack_accessory_unlocked_hd_render_flame_and_sound():
    _qapp()
    assert "jetpack" in ACESSORIOS
    assert "jetpack" in ALL_ACCESSORIES
    prog = ProgressionState()
    assert prog.is_accessory_unlocked("jetpack") is True

    for _ in range(5):
        prog.record_event("jetpack_flight", detail="Voo de teste")
    assert "piloto_aereo" in prog.unlocked

    ap = aparencia_de({"acessorios": {"jetpack": "#546e7a"}})
    art_dir = Paths(root=ROOT).art

    img_idle = QImage(220, 220, QImage.Format_ARGB32)
    img_idle.fill(0)
    p1 = QPainter(img_idle)
    p1.translate(110, 110)
    draw_face(p1, dict(EYE_SHAPES["feliz"]), (0.0, 0.0), 1.0, "feliz", aparencia=ap, pet_id="bryan", hd_art=True, art_dir=art_dir, jetpack_thrust=0.0)
    p1.end()

    img_fly = QImage(220, 220, QImage.Format_ARGB32)
    img_fly.fill(0)
    p2 = QPainter(img_fly)
    p2.translate(110, 110)
    draw_face(p2, dict(EYE_SHAPES["feliz"]), (0.0, 0.0), 1.0, "feliz", aparencia=ap, pet_id="bryan", hd_art=True, art_dir=art_dir, jetpack_thrust=0.95, jetpack_phase=1.2)
    p2.end()

    flame_px = 0
    for y in range(148, 198):
        for x in range(36, 184):
            c = QColor.fromRgba(img_fly.pixel(x, y))
            if c.alpha() > 120 and c.red() > 210 and c.green() > 90:
                flame_px += 1
    assert flame_px > 40
    assert img_fly != img_idle

    sfx = SoundEngine(enabled=True, volume=0.4)
    wav = sfx.get_wav("jetpack")
    assert wav.startswith(b"RIFF") and len(wav) > 1000


def test_app_v31_mobility_jetpack_and_hub_integration(tmp_path):
    _qapp()
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    write_json(paths.definicao("bryan"), {"nome": "Pet", "seed": 7})
    store = SettingsStore(paths)
    pet_app = PestinhaApp(store, paths)
    try:
        assert pet_app.behavior.mobility_mode == "ativo"
        assert pet_app.set_mobility_mode("hiperativo") == "hiperativo"
        assert pet_app.behavior.mobility_mode == "hiperativo"

        assert pet_app.has_jetpack() is False
        assert pet_app.toggle_jetpack(True) is True
        assert pet_app.has_jetpack() is True

        ev = pet_app.trigger_jetpack_flight(auto_equip=True)
        assert ev is not None and ev["action"] == "takeoff"
        assert pet_app.jetpack.flying is True
        assert pet_app.pet.jetpack_thrust > 0.5

        hub = PlusHubDialog(pet_app, initial_tab=1)
        hub.refresh_all()
        assert hasattr(hub, "cmb_mobility")
        assert hasattr(hub, "bar_jetpack_fuel")
        assert "jetpack" in hub._acc_checks
        hub.close()

        pet_app.on_drag_started()
        assert pet_app.jetpack.flying is False
        assert pet_app.toggle_jetpack(False) is False
        assert pet_app.has_jetpack() is False

        if sys.platform == "win32" and os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            hwnd = int(pet_app.pet.winId())
            assert set_always_on_top(hwnd) is True
            assert is_window_topmost(hwnd) is True
            assert ensure_always_on_top(hwnd) is True
    finally:
        pet_app.quit()
        assert config.APP_VERSAO == "5.1.3"


def test_dual_monitor_full_screen_exploration_no_seam_ping_pong():
    rng_state = random.getstate()
    try:
        random.seed(123)
        screens = [(0.0, 0.0, 1920.0, 1032.0), (-1366.0, 53.0, 0.0, 773.0)]
        body = Body(140.0, 990.0, 38.0, 38.0)
        body.grounded = True
        state = PetState()
        state.tone.update({"WANDER": 6.0, "CHEER": 4.0, "CANTO": 0.0, "PLAY": 3.0}, 2.0)
        beh = Behavior(body, state, mischief=None)
        beh.mobility_mode = "ativo"
        beh.emotion = "feliz"
        beh.toy = (80.0, 990.0)
        prof = config.PROFILES["normal"]

        now = 0.0
        dt = 1.0 / 60.0
        xs = []
        switches = 0
        prev_s = 0
        for i in range(60 * 120):
            now += dt
            cur_sidx = screen_index_for_point(body.x, body.y, screens)
            want_sj = (beh.travel_target_screen is not None and beh.travel_target_screen != cur_sidx) or (
                beh.target_x is not None and screen_index_for_point(beh.target_x, body.y, screens) != cur_sidx
            )
            body.step(dt, screens[cur_sidx], (), screens=screens, allow_step_jump=want_sj)
            sidx = screen_index_for_point(body.x, body.y, screens)
            if sidx != prev_s:
                switches += 1
                prev_s = sidx
            beh.tick(dt, now, (150.0, 500.0), screens[sidx], prof, (), screens=screens)
            if i % 30 == 0:
                xs.append(body.x)

        seam_ratio = sum(1 for x in xs if -350.0 <= x <= 350.0) / float(len(xs))
        assert min(xs) < -900.0
        assert max(xs) > 1400.0
        assert seam_ratio < 0.35
        assert 1 <= switches <= 7
    finally:
        random.setstate(rng_state)


def test_v513_jetpack_manual_launch_resilience_visibility_and_signature_protection():
    from pestinha.body.pet_art import resolve_art_id
    from pestinha.core.autonomy import AutonomyEngine
    from pestinha.core.inventory import PetInventory

    jp = JetpackFlight()
    bounds = (0.0, 0.0, 1920.0, 1032.0)
    body = Body(600.0, 988.0, 48.0, 44.0)
    body.grounded = True
    jp.trigger_flight(10.0, body, bounds, manual=True)
    res = jp.tick(0.033, 10.05, body, bounds, equipped=True, blocked=True, emotion="empolgado")
    assert res is not None and res["action"] == "flying" and jp.flying is True

    inv = PetInventory()
    inv.set_out("ball", True)
    inv.set_out("music_box", True)
    inv.set_out("disco_ball", True)

    class _FixedRng:
        def random(self):
            return 0.05

        def choice(self, seq):
            return seq[0]

    act = inv.decide_action(
        100.0,
        emotion="empolgado",
        energy=0.85,
        jetpack_equipped=False,
        autonomy_level="full",
        rng=_FixedRng(),
    )
    assert act is not None and act["action"] == "take" and act["item"] == "jetpack"

    art_id, baked = resolve_art_id("palacio", (("fone_gamer", QColor("#ffd54f")), ("jetpack", QColor("#546e7a"))))
    assert art_id == "palacio" and "colar_pizza" in baked

    aut = AutonomyEngine()
    w_act = aut.decide_wardrobe_action(
        500.0,
        level="full",
        unlocked_accessories=["fone_gamer", "halo_sinaptico", "colar_pizza", "jetpack"],
        equipped_accessories=["colar_pizza", "jetpack", "chifres_dragao"],
        emotion="observando",
        hour=14,
        rng=_FixedRng(),
    )
    assert w_act is None or w_act.get("item") not in ("colar_pizza", "jetpack", "chifres_dragao")
