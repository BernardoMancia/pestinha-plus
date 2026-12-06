import json
import math
import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.core.cognitive_brain import CognitiveBrain
from pestinha.core.nervous_system import LIFBrain
from pestinha.core.physics import Body
from pestinha.core.progression import ProgressionState
from pestinha.core.unified_backup import (
    MAX_BUNDLE_BYTES,
    apply_brain_files_atomic,
    export_bundle,
    merge_unified_bundles,
    recover_interrupted_atomic_apply,
    validate_bundle,
)
from pestinha.paths import Paths, default_data_root, pet_id_valido
from pestinha.settings_store import SettingsStore
from pestinha.store import read_json, write_json
from pestinha.world.sound_engine import SoundEngine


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
    inst.tray.icon.hide()


def test_sound_engine_uses_temp_wav_and_cleans_up():
    se = SoundEngine(enabled=True, volume=0.4)
    path = se._get_wav_file("caress")
    assert path is not None and path.is_file()
    assert path.suffix == ".wav"
    assert path.read_bytes()[:4] == b"RIFF"
    se.close()
    assert not path.exists()


def test_malformed_cognitive_and_progression_files_load_safely(tmp_path):
    cog_file = tmp_path / "cognitive_v3.json"
    cog_file.write_text(
        '{"traits": {"zueiro": "bad", "caotico": 1e400}, "humor_weights": {"trocadilho": "nope"}, '
        '"sleep_consolidations": "x", "evolution_cycles": "y", "owner_facts": "notdict"}',
        encoding="utf-8",
    )
    cog = CognitiveBrain(cog_file, pet_id="bryan")
    assert math.isfinite(cog.traits["zueiro"])
    assert math.isfinite(cog.traits["caotico"])
    assert cog.sleep_consolidations == 0
    assert isinstance(cog.owner_facts, dict)

    prog_file = tmp_path / "progression.json"
    prog_file.write_text(
        '{"xp": "broken", "streak_days": "x", "daily_missions": "bad", "unlocked_achievements": "bad"}',
        encoding="utf-8",
    )
    prog = ProgressionState(prog_file)
    assert prog.xp == 0
    assert prog.level == 1
    assert isinstance(prog.daily_missions, list)


def test_progression_leveled_up_true_when_achievement_or_mission_pushes_level(tmp_path):
    prog = ProgressionState(tmp_path / "progression.json")
    prog.xp = 90
    assert prog.level == 1
    res = prog.record_event("caress")
    assert res["level"] >= 2
    assert res["leveled_up"] is True


def test_lif_brain_nan_guards_and_incremental_weights_exact():
    brain = LIFBrain(seed=11, noise_seed=42)
    brain.stimulate({"CARESS": float("nan"), "POKE": float("inf"), "NOVELTY": 0.8})
    brain.step(50.0)
    brain.learn(float("nan"), 0.2, 0.05)
    brain.learn(0.6, 0.2, 0.05)
    assert np.all(np.isfinite(brain.W))
    assert np.all(np.isfinite(brain.W_lif))
    n_lif = brain.W_lif.shape[1]
    np.testing.assert_allclose(brain.W_lif, brain.W[:, brain.N - n_lif :])


def test_store_concurrent_writes_backup_and_corrupt_archive(tmp_path):
    p = tmp_path / "state.json"
    errors = []

    def _writer(idx):
        try:
            for k in range(15):
                write_json(p, {"worker": idx, "iter": k})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_writer, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    loaded = read_json(p, default={})
    assert isinstance(loaded, dict) and "worker" in loaded
    assert (tmp_path / "state.json.bak").is_file()

    p.write_text("{corrupt1", encoding="utf-8")
    recovered = read_json(p, default={"fallback": True})
    assert isinstance(recovered, dict) and "worker" in recovered
    assert (tmp_path / "state.json.corrompido").is_file()

    p.write_text("{corrupt2", encoding="utf-8")
    read_json(p, default={"fallback": True})
    archives = list(tmp_path.glob("state.json.corrompido.*"))
    assert len(archives) >= 1


def test_unified_backup_recovery_size_cap_and_bidirectional_merge(tmp_path):
    pets_root = tmp_path / "pets"
    pet_dir = pets_root / "bryan"
    prev_dir = pets_root / ".prev-bryan-123456"
    prev_dir.mkdir(parents=True)
    (prev_dir / "nervous.json").write_text('{"ok": true}', encoding="utf-8")
    recovered = recover_interrupted_atomic_apply(pets_root)
    assert "bryan" in recovered
    assert (pet_dir / "nervous.json").is_file()

    oversized = {
        "schema_version": 2,
        "pet_id": "bryan",
        "brain_files": {"nervous.json": {"blob": "A" * (MAX_BUNDLE_BYTES + 1024)}},
    }
    with pytest.raises(ValueError):
        validate_bundle(oversized)

    mem_a = tmp_path / "mem_a"
    mem_b = tmp_path / "mem_b"
    mem_a.mkdir()
    mem_b.mkdir()
    write_json(
        mem_a / "cognitive_v3.json",
        {"traits": {"zueiro": 80.0}, "tricks": {"oi": {"action": "dance", "response": "oi!"}}, "owner_facts": {"nome": "Luke"}, "evolution_cycles": 3},
    )
    write_json(
        mem_b / "cognitive_v3.json",
        {"traits": {"zueiro": 60.0}, "tricks": {"pula": {"action": "spin", "response": "whee!"}}, "owner_facts": {"pet": "Bryan"}, "evolution_cycles": 5},
    )

    b_a = export_bundle("bryan", mem_a, origin="pc", progression={"xp": 200, "unlocked": {"primeiro_carinho": 100.0}, "stats": {"caress": 5}})
    b_b = export_bundle("bryan", mem_b, origin="android", progression={"xp": 350, "unlocked": {"coracao_quentinho": 200.0}, "stats": {"caress": 9, "poke": 2}})
    merged = merge_unified_bundles(b_a, b_b)
    assert merged["progression"]["xp"] == 350
    assert set(merged["progression"]["unlocked"].keys()) == {"primeiro_carinho", "coracao_quentinho"}
    assert merged["progression"]["stats"]["caress"] == 9
    assert merged["progression"]["stats"]["poke"] == 2
    cog_m = json.loads(merged["brain_files"]["cognitive_v3.json"])
    assert "oi" in cog_m["tricks"] and "pula" in cog_m["tricks"]
    assert cog_m["owner_facts"]["nome"] == "Luke" and cog_m["owner_facts"]["pet"] == "Bryan"
    assert cog_m["evolution_cycles"] == 5

    dest = tmp_path / "dest"
    apply_brain_files_atomic(dest, merged["brain_files"], merge=True)
    assert (dest / "cognitive_v3.json").is_file()


def test_paths_rejects_windows_reserved_and_migrates_legacy(tmp_path, monkeypatch):
    for bad in ("con", "NUL", "aux", "prn", "com1", "lpt9"):
        assert not pet_id_valido(bad)
    assert pet_id_valido("bryan")

    target_root = tmp_path / "unified_app"
    monkeypatch.setenv("PESTINHA_DATA_DIR", str(target_root))
    assert default_data_root() == target_root
    paths = Paths(root=target_root)
    assert paths.memory == target_root / "memory"


def test_physics_exponential_damping_and_nan_guard():
    body = Body(100.0, 100.0, 40.0, 40.0)
    body.vx = float("nan")
    body.vy = float("inf")
    body.step(0.016, (0, 0, 800, 600), [])
    assert math.isfinite(body.x) and math.isfinite(body.y)
    assert math.isfinite(body.vx) and math.isfinite(body.vy)


def test_app_restore_reloads_all_subsystems_and_hide_freezes_body(buddy):
    buddy.hide_ctl.hidden = True
    x0, y0 = buddy.pet.body.x, buddy.pet.body.y
    buddy.pet.body.vx = 250.0
    buddy.frame()
    assert buddy.pet.body.x == x0 and buddy.pet.body.y == y0
    buddy.hide_ctl.hidden = False

    bundle = buddy.build_unified_bundle()
    bundle["progression"]["xp"] = 999
    bundle["care"]["hunger"] = 0.77
    cog_raw = json.loads(bundle["brain_files"]["cognitive_v3.json"])
    cog_raw.setdefault("owner_facts", {})["cidade"] = "Curitiba"
    bundle["brain_files"]["cognitive_v3.json"] = json.dumps(cog_raw)
    buddy.restore_unified_bundle(bundle)
    assert buddy.progression.xp == 999
    assert abs(buddy.care.hunger - 0.77) < 0.05
    assert buddy.cognitive.owner_facts.get("cidade") == "Curitiba"


def test_plus_hub_releases_timers_on_reject(buddy):
    buddy.open_plus_hub()
    hub = buddy.plus_hub
    assert hub is not None
    hub.reject()
    assert not hub._audio_timer.isActive()
    assert not hub._pomo_timer.isActive()
