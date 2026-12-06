import time
from datetime import datetime
from types import SimpleNamespace

import numpy as np
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.body.desenho_rosto import ACESSORIOS, COR_PADRAO_ACESSORIO, aparencia_de, draw_face
from pestinha.core.ai_chat import PetChatSession
from pestinha.core.cognitive_brain import CognitiveBrain
from pestinha.core.comedy_engine import absurd_advice, horoscope, smart_commentary, spin_chaos_wheel, tell_joke
from pestinha.core.emotion import EYE_SHAPES
from pestinha.core.minigames import BugHuntModel, JokenpoModel, QuizReflexModel
from pestinha.core.nervous_system import LIFBrain
from pestinha.core.progression import ACHIEVEMENTS, UNLOCKABLE_ACCESSORIES, ProgressionState
from pestinha.paths import Paths
from pestinha.plataforma.autostart import build_autostart_command, is_autostart_enabled, set_autostart
from pestinha.plataforma.lockscreen_win import apply_windows_lockscreen_wallpaper, render_lockscreen_image
from pestinha.settings_store import SettingsStore
from pestinha.store import read_json, write_json
from pestinha.ui.plus_hub import PlusHubDialog
from pestinha.world.arcade_bughunt import BugHuntWindow
from pestinha.world.standby_screen import StandbyScreenWindow


def _qapp():
    return QApplication.instance() or QApplication([])


def test_super_brain_v3_size_synapses_plasticity_and_speed(tmp_path):
    brain = LIFBrain(seed=7)
    stats = brain.brain_stats()
    assert stats["neurons"] >= 1200
    assert stats["synapses"] >= 100_000
    assert stats["pools"] >= 69
    assert stats["plastic_pathways"] >= 300

    brain.stimulate({"HUMOR": 1.0, "CONQUISTA": 0.9, "TRUQUE": 0.8, "PLAY": 0.7})
    t0 = time.perf_counter()
    for _ in range(30):
        brain.step(33)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms / 30.0 < 12.0

    post_stats = brain.brain_stats()
    assert post_stats["dopamine_hz"] > 5.0
    assert post_stats["hippo_hz"] > 5.0
    assert post_stats["wit_hz"] > 5.0

    motors = brain.motor_activity()
    assert motors["DANCAR"] > 2.0
    assert motors["PIADA"] > 2.0

    brain.learn(1.0, 2.0, 0.01)
    assert np.abs(brain.learned).sum() > 0.0
    assert np.abs(brain.inter_learned).sum() > 0.0

    cons = brain.consolidate_synapses()
    assert cons["consolidations"] == 1
    assert np.isfinite(brain.W).all()

    save_path = tmp_path / "brain_v3.json"
    brain.save(str(save_path))
    reloaded = LIFBrain(seed=7)
    assert reloaded.load(str(save_path)) is True
    assert reloaded.consolidation_count == 1
    assert np.allclose(reloaded.inter_learned, brain.inter_learned, atol=1e-5)

    legacy = read_json(save_path)
    legacy["learned_version"] = 2
    legacy["efficacy"] = {k: v[:6] for k, v in legacy["efficacy"].items()}
    legacy_path = tmp_path / "legacy_v2.json"
    write_json(legacy_path, legacy)
    migrated = LIFBrain(seed=7)
    assert migrated.load(str(legacy_path)) is True


def test_cognitive_brain_routine_bandit_tricks_and_facts(tmp_path):
    cog = CognitiveBrain(tmp_path / "cognitive_v3.json", pet_id="bryan")
    base_iq = cog.iq_score()

    morning = datetime(2026, 12, 4, 9, 30)
    for _ in range(8):
        cog.observe_routine("trabalho", dt=morning)
    pred, conf = cog.predict_routine(morning)
    assert pred == "trabalho"
    assert conf >= 0.9
    assert cog.detect_anomaly("jogo", morning) == "rotina_diferente:trabalho->jogo"
    assert cog.detect_anomaly("trabalho", datetime(2026, 12, 4, 2, 15)) == "madrugada"

    for _ in range(6):
        cog.record_feedback("trocadilho", 0.9)
    for _ in range(4):
        cog.record_feedback("absurdo", -0.8)
    assert cog.preferred_style() == "trocadilho"

    ok, key = cog.teach_trick("Pirueta Legal", "spin", "Olha o giro!")
    assert ok and key == "pirueta legal"
    matched = cog.match_trick("ei bryan faz pirueta legal agora")
    assert matched is not None and matched["action"] == "spin"

    facts = cog.extract_facts_from_text("Meu nome é Bernardo e eu gosto de café forte")
    assert ("apelido", "Bernardo") in facts
    assert cog.get_owner_name() == "Bernardo"

    brain = LIFBrain(seed=7)
    sleep_res = cog.consolidate_sleep(brain)
    assert sleep_res["iq"] > base_iq
    assert sleep_res["consolidations"] == 1

    cog2 = CognitiveBrain(tmp_path / "cognitive_v3.json", pet_id="bryan")
    assert cog2.get_owner_name() == "Bernardo"
    assert "pirueta legal" in cog2.tricks


def test_comedy_engine_and_minigames():
    cog = CognitiveBrain(pet_id="mimir")
    cog.remember_fact("apelido", "Bernardo")
    for pid in ("bryan", "jorge", "mimir", "luna", "lula", "custom_bot"):
        joke = tell_joke(pid, cog)
        assert joke["texto"]
        assert horoscope(pid, "2026-12-04", cog) == horoscope(pid, "2026-12-04", cog)
        assert absurd_advice(pid, cog)
        wheel = spin_chaos_wheel(pid, cog)
        assert wheel["action"] and wheel["title"]
    assert "meia-noite" in smart_commentary("bryan", "trabalho", "observando", cog, hour=2).lower()

    bh = BugHuntModel(640, 480, duration_s=15.0)
    bh.step(0.05)
    assert len(bh.bugs) >= 2
    target = bh.bugs[0]
    hit = bh.tap(target["x"], target["y"])
    assert hit is not None and bh.caught == 1 and bh.score > 0

    jk = JokenpoModel(cheat_chance=1.0)
    caught_round = None
    for _ in range(30):
        r = jk.play("pedra", force_cheat=True)
        if r["cheated"]:
            caught_round = r
            break
    assert caught_round is not None
    flagra = jk.catch_cheat()
    assert flagra["ok"] is True and flagra["xp"] == 35

    qr = QuizReflexModel()
    q = qr.next_question()
    assert len(q["options"]) == 4
    ans_res = qr.answer(0)
    assert ans_res["ok"] is True
    qr.arm_reflex(delay_s=0.05)
    early = qr.tap_reflex(now=time.monotonic() - 1.0)
    assert early["status"] == "early"
    qr.arm_reflex(delay_s=0.0)
    good = qr.tap_reflex(now=time.monotonic() + 0.18)
    assert good["ok"] is True and good["ms"] >= 1


def test_progression_v2_and_16_accessories():
    assert len(ACHIEVEMENTS) == 28
    assert len(UNLOCKABLE_ACCESSORIES) == 10
    assert len(ACESSORIOS) == 17
    assert ACESSORIOS.index("oculos") < ACESSORIOS.index("gravata")

    prog = ProgressionState()
    missions = prog.ensure_daily_missions("2026-12-04")
    assert len(missions) == 3
    for _ in range(10):
        prog.record_event("bug_caught")
    assert prog.is_accessory_unlocked("capa")
    prog.record_event("cheat_caught")
    assert prog.is_accessory_unlocked("pirata")

    _qapp()
    ap = aparencia_de({"acessorios": {k: COR_PADRAO_ACESSORIO[k] for k in ACESSORIOS}})
    img = QImage(220, 220, QImage.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.translate(110, 110)
    draw_face(p, dict(EYE_SHAPES["feliz"]), (0.0, 0.0), 1.0, "drama_morto", False, ap)
    p.end()


def test_autostart_mocked_and_lockscreen_render(tmp_path):
    store = {}

    class FakeKey:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    fake_reg = SimpleNamespace(
        HKEY_CURRENT_USER=1,
        KEY_READ=2,
        KEY_SET_VALUE=3,
        REG_SZ=1,
        OpenKey=lambda *a: FakeKey(),
        CreateKeyEx=lambda *a: FakeKey(),
        QueryValueEx=lambda k, name: (store[name], 1) if name in store else (_ for _ in ()).throw(FileNotFoundError()),
        SetValueEx=lambda k, name, _r, _t, val: store.__setitem__(name, val),
        DeleteValue=lambda k, name: store.pop(name),
    )

    assert "--direto" in build_autostart_command()
    assert is_autostart_enabled(registry_mod=fake_reg) is False
    ok, _msg = set_autostart(True, registry_mod=fake_reg)
    assert ok and is_autostart_enabled(registry_mod=fake_reg) is True
    ok, _msg = set_autostart(False, registry_mod=fake_reg)
    assert ok and is_autostart_enabled(registry_mod=fake_reg) is False

    _qapp()
    out_png = render_lockscreen_image(tmp_path / "lock.png", "Bryan", quote="Teste de tela bloqueada!", iq=142, stage="Brilhante")
    assert out_png.is_file() and out_png.stat().st_size > 10_000
    loaded = QImage(str(out_png))
    assert loaded.width() == 1920 and loaded.height() == 1080

    fake_runner = lambda cmd, **kw: SimpleNamespace(returncode=0, stdout="LOCKSCREEN_OK", stderr="")
    ok_apply, _msg_apply = apply_windows_lockscreen_wallpaper(out_png, runner=fake_runner)
    assert ok_apply is True


def test_app_v2_ui_and_chat_tricks(tmp_path):
    _qapp()
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    write_json(paths.definicao("bryan"), {"nome": "Bryan", "seed": 7})
    store = SettingsStore(paths)
    pet_app = PestinhaApp(store, paths)
    try:
        pet_app.trigger_dance()
        pet_app.trigger_ninja()
        pet_app.trigger_drama()
        pet_app.trigger_cursor_chase()
        j = pet_app.trigger_joke()
        assert j["texto"]
        pet_app.give_joke_feedback(True)
        r = pet_app.trigger_roulette()
        assert r["title"]
        c_res = pet_app.consolidate_brain_now()
        assert c_res["consolidations"] >= 1
        ok_ls, _m, png_path = pet_app.update_lockscreen_wallpaper(apply_os=False)
        assert ok_ls and png_path.endswith("lockscreen_pet.png")

        chat = PetChatSession({"mode": "off"})
        pet_app.cognitive.teach_trick("giro", "spin", "Girando 360!")
        reply = chat.send("bryan", "Bryan", "faz giro agora", cognitive=pet_app.cognitive)
        assert reply["triggered_action"] == "spin"

        hub = PlusHubDialog(pet_app, initial_tab=6)
        assert hub.tabs.count() == 11
        hub.refresh_all()
        hub.close()

        sb = StandbyScreenWindow("Bryan", pet_app.pet.aparencia)
        sb.resize(640, 480)
        sb.show()
        sb.close()

        bh = BugHuntWindow(pet_app.pet.aparencia, "Bryan")
        bh.show()
        bh.close()
    finally:
        pet_app.quit()
        assert config.APP_VERSAO == "3.3.2"
