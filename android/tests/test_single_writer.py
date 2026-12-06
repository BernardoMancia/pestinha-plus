import json
import sys
from pathlib import Path

ANDROID_PY = Path(__file__).resolve().parent.parent / "app" / "src" / "main" / "python"
ANDROID_ROOT = Path(__file__).resolve().parent.parent
for p in (str(ANDROID_PY), str(ANDROID_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import android_brain as ab


def _make_def():
    return json.dumps({"id": "bryan", "nome": "Bryan", "seed": 7, "temperamento": {}})


def test_single_writer_live_brain_preserves_activity_mutations(tmp_path):
    mem = tmp_path / "bryan"
    brain = ab.AndroidBrain(str(mem), _make_def())
    try:
        t_res = json.loads(ab.teach_trick_api(str(mem), "bryan", "pirueta", "spin", "Uhu!"))
        assert t_res["ok"] is True
        ab.remember_fact_api(str(mem), "bryan", "apelido", "Chefe")
        ab.progression_event(str(mem), "caress", "Carinho teste")
        xp_before = brain.progression.xp
        assert xp_before > 0

        brain.tick_light(0.2)
        brain.save(force=True)

        summary = json.loads(ab.cognitive_summary_api(str(mem), "bryan"))
        assert "pirueta" in summary["tricks"]
        assert summary["owner_facts"]["apelido"] == "Chefe"
        prog = json.loads(ab.progression_status(str(mem)))
        assert prog["state"]["xp"] == xp_before
    finally:
        brain.close()


def test_tick_light_and_reload_from_disk(tmp_path):
    mem = tmp_path / "bryan"
    brain = ab.AndroidBrain(str(mem), _make_def())
    try:
        light = json.loads(brain.tick_light(0.2))
        assert "emotion" in light and "face" in light and "energy" in light
        assert "learned" not in light

        full = json.loads(brain.full_snapshot_json())
        assert "learned" in full and "brain_stats" in full

        exported = ab.export_unified_v2("bryan", str(mem))
        bundle = json.loads(exported)
        bundle["progression"]["xp"] = 777
        ab.validate_and_apply_unified(json.dumps(bundle), str(mem))
        assert brain.progression.xp == 777
    finally:
        brain.close()
    assert ab._live_for(str(mem)) is None
