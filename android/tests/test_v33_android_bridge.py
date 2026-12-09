import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app" / "src" / "main" / "python"))

import android_brain


def test_android_v33_inventory_shop_petos_and_unified_sync(tmp_path: Path):
    mem = tmp_path / "memory" / "bryan"
    mem.mkdir(parents=True, exist_ok=True)
    defn = json.dumps({"id": "bryan", "nome": "Pet", "seed": 7})
    brain = android_brain.AndroidBrain(str(mem), defn)
    try:
        shop0 = json.loads(android_brain.shop_api(str(mem), "status", "{}"))
        assert shop0["coins"] == 0
        assert all(it["owned"] for it in shop0["catalog"])

        buy = json.loads(android_brain.shop_api(str(mem), "buy", json.dumps({"item": "laser"})))
        assert buy["ok"]

        inv_take = json.loads(android_brain.inventory_api(str(mem), "take", json.dumps({"item": "laser"})))
        assert inv_take["ok"]
        laser_row = [r for r in inv_take["items"] if r["id"] == "laser"][0]
        assert laser_row["owned"] and laser_row["out"]

        inv_lock = json.loads(android_brain.inventory_api(str(mem), "lock", json.dumps({"item": "laser", "locked": True})))
        laser_row2 = [r for r in inv_lock["items"] if r["id"] == "laser"][0]
        assert laser_row2["locked"]

        h = json.loads(android_brain.pet_computer_api(
            str(mem),
            "health",
            json.dumps({"ram_pct": 62.0, "disk_pct": 70.0, "battery_pct": 18.0, "plugged": False, "temp_c": 38.5}),
        ))
        assert h["ok"] and h["status"] == "critico" and len(h["alerts"]) == 1

        mel = json.loads(android_brain.pet_computer_api(str(mem), "melody", json.dumps({"mood": "feliz"})))
        assert mel["ok"] and len(mel["notes"]) == 9

        rep = json.loads(android_brain.pet_computer_api(str(mem), "report", json.dumps({"pet_name": "Pet", "water_today": 5})))
        assert rep["ok"] and "Cápsula Diária" in rep["report"]["text"]

        cmd_help = json.loads(android_brain.pet_computer_api(str(mem), "command", json.dumps({"line": "/ajuda"})))
        assert cmd_help["ok"] and "/noticias" in cmd_help["output"]
        cmd_coins = json.loads(android_brain.pet_computer_api(str(mem), "command", json.dumps({"line": "/moedas"})))
        assert cmd_coins["ok"] and "Pesticoins" in cmd_coins["output"]
        cmd_stow = json.loads(android_brain.pet_computer_api(str(mem), "command", json.dumps({"line": "/guardar bolinha"})))
        assert cmd_stow["ok"] and cmd_stow["side_actions"] == [{"op": "stow", "item": "ball"}]

        snap = json.loads(brain.tick_light(0.1))
        assert "coins" in snap and "notebook_theme" in snap

        brain.event("work")
        assert brain.notebook is True
        brain.event("drag")
        assert brain.notebook is False
        brain.event("work")
        assert brain.notebook is True
        for _ in range(80):
            brain.tick_light(0.5)
        assert brain.notebook is False

        exported = android_brain.export_unified_v2("bryan", str(mem))
        dest = tmp_path / "restored" / "bryan"
        dest.mkdir(parents=True, exist_ok=True)
        android_brain.validate_and_apply_unified(exported, str(dest))
        assert (dest / "inventory.json").exists()
        assert (dest / "shop.json").exists()
        assert (dest / "daily_reports.json").exists()
    finally:
        brain.close()


def test_android_emotion_debug_api_live_and_saved(tmp_path):
    mem = tmp_path / "bryan_dbg"
    mem.mkdir(parents=True, exist_ok=True)
    saved_rep = json.loads(android_brain.emotion_debug_api(str(mem), "bryan", "Bryan", "Lucas"))
    assert saved_rep["pet_name"] == "Bryan"
    assert saved_rep["reasons"]
    assert "MODO DEBUG DE SENTIMENTOS" in saved_rep["formatted_text"]

    brain = android_brain.AndroidBrain(str(mem), json.dumps({"id": "bryan", "nome": "Bryan", "seed": 11}))
    try:
        brain.event("owner_name:Lucas")
        brain.event("care:snack")
        brain.tick(0.2)
        live_rep = json.loads(android_brain.emotion_debug_api(str(mem), "bryan", "Bryan", "Lucas"))
        assert live_rep["pet_name"] == "Bryan"
        assert live_rep["owner_name"] == "Lucas"
        assert live_rep["vitals"]["energy"] >= 0
        assert len(live_rep["reasons"]) >= 1
        assert live_rep["primary_reason"]
        assert "oxytocin_hz" in live_rep["vitals"]
        assert live_rep["brain_scale"]["synapses"] >= 1_050_000
        assert live_rep["cognition_v6"]["owner_model"]
    finally:
        brain.close()


def test_android_v4_million_synapses_and_cognition_v6(tmp_path):
    mem = tmp_path / "bryan_v4"
    mem.mkdir(parents=True, exist_ok=True)
    brain = android_brain.AndroidBrain(str(mem), json.dumps({"id": "bryan", "nome": "Bryan", "seed": 7}))
    try:
        assert brain.brain.scale_profile == "android_low"
        assert brain.brain.N >= 5000
        assert brain.brain.n_synapses >= 1_100_000
        assert brain.brain.csr_ram_mb < 20.0
        snap = json.loads(brain.tick(0.1))
        assert snap["synapses"] >= 1_100_000
        assert snap["brain_stats"]["neuromodulators_count"] == 14
        assert snap["cognitive"]["version"] == 7
        assert len(snap["cognitive"]["traits"]) == 10

        cons = json.loads(android_brain.consolidate_sleep_api(str(mem), "bryan", 7))
        assert cons["dream"]["story"]
        summary = json.loads(android_brain.cognitive_summary_api(str(mem), "bryan"))
        assert summary["dreams_count"] >= 1
        assert summary["brain_stats"]["synapses"] >= 1_100_000
    finally:
        brain.close()


def test_android_v5_8gb_ram_cap_free_expr_identity_and_forge(tmp_path):
    mem = tmp_path / "bryan_8gb"
    mem.mkdir(parents=True, exist_ok=True)
    clamped = android_brain.AndroidBrain(str(mem), json.dumps({"id": "bryan", "nome": "Luna", "seed": 9}), ram_profile="pc_cuda_extreme")
    try:
        assert clamped.brain.scale_profile == "android_low"
    finally:
        clamped.close()

    b8 = android_brain.AndroidBrain(str(mem), json.dumps({"id": "bryan", "nome": "Luna", "seed": 9}), ram_profile="android_8gb")
    try:
        assert b8.brain.scale_profile == "android_8gb"
        assert b8.brain.n_synapses >= 3_200_000
        assert b8.brain.csr_ram_mb < 55.0
        assert b8.vector_memory.max_entries <= 5000
        assert b8.downgrade_ram_profile() is True
        assert b8.brain.scale_profile == "android_low"
        assert b8.brain.csr_ram_mb < 20.0
    finally:
        b8.close()

    expr = json.loads(android_brain.free_expression_api(str(mem), json.dumps({"pet_name": "Luna", "owner_name": "Luke", "emotion": "empolgado"})))
    assert expr["ok"] is True and expr["intent"].get("action")

    ident = json.loads(android_brain.self_identity_api(str(mem), "reinforce", json.dumps({"domain": "musica", "item": "lofi", "valence": 0.9})))
    assert ident["ok"] is True

    forged = json.loads(android_brain.self_modules_api(str(mem), "forge", json.dumps({"goal_hint": "musica"})))
    assert forged["ok"] is True
    listed = json.loads(android_brain.self_modules_api(str(mem), "list", "{}"))
    assert len(listed["modules"]) >= 1
