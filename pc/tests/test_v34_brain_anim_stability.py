from __future__ import annotations

import gzip
import json
import math
import time

import numpy as np
import pytest

from pestinha import config
from pestinha.core.ai_chat import PetChatSession, offline_reply
from pestinha.core.autonomy import AutonomyEngine, normalize_autonomy_level
from pestinha.core.care_state import CareState
from pestinha.core.cognitive_brain import CognitiveBrain
from pestinha.core.emotion import PRIORITY, EmotionState
from pestinha.core.emotion_debug import build_emotion_debug_report, format_emotion_debug_text
from pestinha.core.homeostasis import Drives
from pestinha.core.interactive_cards import (
    build_custom_poll,
    generate_interactive_card,
    resolve_card_choice,
)
from pestinha.core.inventory import LASER_COOLDOWN_S, LASER_MAX_SESSION_S, PetInventory
from pestinha.core.lan_sync import LanSyncServer, sync_bundle_with_peer
from pestinha.core.nervous_system import (
    LEARNED_VERSION,
    MOTOR_SPEC,
    SENSORY_SPEC,
    LIFBrain,
)
from pestinha.core.news_radar import NewsRadarState, _safe_gunzip, comment_headline, safe_https_url
from pestinha.core.pet_computer import evaluate_system_health, parse_and_run_command
from pestinha.core.physics import Body, wrap_angle
from pestinha.core.protesto import Protesto
from pestinha.core.shop import PetShopState
from pestinha.core.unified_backup import export_bundle, merge_unified_bundles
from pestinha.core.vision_context import is_sensitive_window
from pestinha.mathutil import clamp, safe_float
from pestinha.plataforma.user_identity import detect_pc_user_name, sanitize_human_name


def test_version_is_3_4_0():
    assert config.APP_VERSAO == "5.0.0"


def test_upright_physics_never_locks_at_90_or_180():
    probe = Body(400.0, 200.0, 52.0, 44.0)
    for ang in (-180.0, -90.0, -85.0, 0.0, 85.0, 90.0, 175.0, 180.0, 270.0, 360.0):
        probe.angle = ang
        rest = probe.resting_angle()
        assert abs(wrap_angle(rest)) < 1e-6

    body = Body(400.0, 200.0, 52.0, 44.0)
    body.angle = 90.0
    body.vx = 180.0
    body.vy = -120.0
    bounds = (0.0, 0.0, 1280.0, 720.0)
    for _ in range(180):
        body.step(0.016, bounds, [])
    assert abs(wrap_angle(body.angle)) < 15.0
    assert math.isfinite(body.x) and math.isfinite(body.y)


def test_nan_safe_clamp_and_protest_recovery(tmp_path):
    assert clamp(float("nan"), 0.0, 1.0) == 0.0
    assert clamp(float("inf"), 0.0, 1.0) == 1.0
    assert safe_float("bad", 2.5) == 2.5

    prof = config.PROFILES["normal"]
    sad_prof = {**prof, "stage_up": prof["sad_stage_up"], "down": prof["sad_down"]}
    sad = Protesto(tmp_path / "signs.txt", tmp_path / "sad_protest.json", kind="tristeza")
    sad.grievance = 0.9
    sad.stage = 3
    sad.relieve(0.5)
    assert sad.grievance < 0.5
    sad.update(0.1, 0.0, sad_prof, True, now=10.0)
    assert sad.stage < 3

    sad.save()
    sad2 = Protesto(tmp_path / "signs.txt", tmp_path / "sad_protest.json", kind="tristeza")
    sad2.load(prof)
    assert sad2.stage == sad.stage


def test_emotional_recovery_and_drives_offline_cap(tmp_path):
    prof = config.PROFILES["normal"]
    d = Drives()
    d.contact = 0.2
    d.save(tmp_path / "drives.json")
    raw = json.loads((tmp_path / "drives.json").read_text(encoding="utf-8"))
    raw["saved_at"] = time.time() - 86400.0
    (tmp_path / "drives.json").write_text(json.dumps(raw), encoding="utf-8")

    d2 = Drives()
    d2.load(tmp_path / "drives.json", prof)
    assert d2.contact <= 0.45

    d2.contact = 0.8
    d2.touched("caress")
    assert d2.contact < 0.8

    c = CareState()
    c.hunger = 0.85
    msg = c.act("snack")
    assert msg
    assert c.hunger < 0.85

    em = EmotionState()
    now = 100.0
    em.force("triste", 5.0, now, PRIORITY["protesto"])
    em.force("contente", 3.0, now + 0.1, PRIORITY["carinho"])
    assert em.update({}, 0.05, prof, now=now + 0.1) == "contente"


def test_super_brain_lif_v5_specs_perf_and_v4_migration(tmp_path):
    b = LIFBrain(seed=42)
    stats = b.brain_stats()
    assert stats["neurons"] == 7000
    assert stats["pools"] == 152
    assert stats["synapses"] >= 2_200_000
    assert stats["plastic_pathways"] == 1848
    assert LEARNED_VERSION == 7
    assert b.csr_data.dtype == np.float32
    assert b.csr_ram_mb < 36.0

    for ch in ("SURPRISE", "SOCIAL_CHAT", "CARE_WELLNESS", "CREATIVE", "WEATHER_MOOD"):
        assert ch in SENSORY_SPEC
    motor_names = {m[0] for m in MOTOR_SPEC}
    for m in ("BOUNCE_JOY", "STRETCH_YAWN", "WIGGLE_EXCITE", "EXPLORE_PEEK", "CELEBRATE"):
        assert m in motor_names

    b.stimulate({"CARESS": 0.9, "SOCIAL_CHAT": 0.8, "SURPRISE": 0.7})
    t0 = time.perf_counter()
    b.step(100.0)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 120.0

    stats_after = b.brain_stats()
    for key in ("dopamine_hz", "serotonin_hz", "noradren_hz", "acetylcholine_hz", "oxytocin_hz", "endorphin_hz", "cortisol_hz", "melatonin_hz", "gaba_hz", "glutamate_hz"):
        assert key in stats_after
    assert b.W.shape == (7000, 7000)

    target_post = b.plastic_posts[0]
    inter_pre, inter_post = b.inter_plastic_pools[0], b.inter_plastic_pools[1]
    legacy_path = tmp_path / "nervous_v4.json"
    legacy_path.write_text(
        json.dumps(
            {
                "version": 1,
                "learned_version": 4,
                "seed": 42,
                "saved_at": time.time(),
                "efficacy": {"CARESS": [0.75] * 12},
                "learned": {"CARESS": {target_post: 0.02}},
                "inter_learned": {inter_pre: {inter_post: 0.01}},
            }
        ),
        encoding="utf-8",
    )
    b2 = LIFBrain(seed=42)
    assert b2.load(str(legacy_path)) is True
    ci = b2.sensory_names.index("CARESS")
    di = b2.plastic_posts.index(target_post)
    assert abs(float(b2.learned[ci, di]) - 0.02) < 1e-4
    ii = b2.inter_plastic_pools.index(inter_pre)
    ij = b2.inter_plastic_pools.index(inter_post)
    assert abs(float(b2.inter_learned[ii, ij]) - 0.01) < 1e-4


def test_cognitive_v5_markov_bandit_concepts_attention_and_owner(tmp_path):
    cog = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")
    cog.set_detected_owner_name("Lucas")
    assert cog.get_owner_name() == "Lucas"
    cog.extract_facts_from_text("pode me chamar de Luke")
    assert cog.get_owner_name() == "Luke"

    for _ in range(5):
        cog.observe_transition("trabalho")
        cog.observe_transition("jogo")
    pred_next, prob = cog.predict_next_activity("trabalho")
    assert pred_next == "jogo"
    assert prob > 0.5
    cog.observe_transition("trabalho")
    surprise = cog.observe_transition("social")
    assert surprise > 0.5

    cog.record_contextual_feedback("card_kind", "quiz", 0.9)
    cog.record_contextual_feedback("card_kind", "poll", -0.4)
    chosen = cog.choose_contextual("card_kind", ["quiz", "poll"])
    assert chosen in ("quiz", "poll")

    cog.learn_concepts_from_text("python inteligencia artificial games")
    rel = cog.score_text_relevance("novo modelo de inteligencia artificial em python")
    assert rel > 0.0

    cog.observe_attention(True)
    assert 0.0 <= cog.attention_receptivity() <= 1.0
    cog.observe_anim("celebrate", reward=0.8)
    cog.record_poll_answer("poll", "O que prefere?", "Café", topic_hint="preference")
    assert len(cog.poll_history) == 1

    cog.save()
    cog2 = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")
    assert cog2.to_dict()["version"] == 7
    assert cog2.get_owner_name() == "Luke"
    assert len(cog2.poll_history) == 1


def test_autonomy_engine_levels_and_guardrails(tmp_path):
    eng = AutonomyEngine()
    cog = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")

    assert normalize_autonomy_level("full") == "full"
    assert normalize_autonomy_level("balanced") == "balanced"
    assert normalize_autonomy_level("manual") == "manual"
    assert normalize_autonomy_level("invalid") == "full"

    assert eng.decide_wardrobe_action(
        1000.0,
        level="manual",
        wardrobe_locked=False,
        unlocked_accessories=["oculos", "coroa"],
        equipped_accessories=[],
        owned_themes=["classic", "retro"],
        current_theme="classic",
    ) is None

    assert eng.decide_wardrobe_action(
        1000.0,
        level="full",
        wardrobe_locked=True,
        unlocked_accessories=["oculos", "coroa"],
        equipped_accessories=[],
        owned_themes=["classic", "retro"],
        current_theme="classic",
    ) is None

    act = eng.decide_wardrobe_action(
        1000.0,
        level="full",
        wardrobe_locked=False,
        unlocked_accessories=["oculos", "coroa", "fone_gamer"],
        equipped_accessories=[],
        owned_themes=["classic", "cyberpunk"],
        current_theme="classic",
        activity="PROGRAMMING",
        audio_groove=0.6,
        cognitive=cog,
    )
    assert act is not None
    assert act["kind"] in ("equip_accessory", "notebook_theme")

    sp = eng.decide_spontaneous_action(
        2000.0,
        level="full",
        emotion="contente",
        energy=0.8,
        hunger=0.75,
        treats_stock=3,
        treat_locked=False,
        cognitive=cog,
    )
    assert sp is not None
    assert sp["kind"] == "eat_treat"

    assert eng.decide_spontaneous_action(
        3000.0,
        level="full",
        emotion="contente",
        energy=0.8,
        hunger=0.2,
        blocked=True,
        cognitive=cog,
    ) is None


def test_autonomous_news_and_ssrf_gzip_protection(tmp_path):
    with pytest.raises(ValueError):
        safe_https_url("https://127.0.0.1/feed.xml")
    with pytest.raises(ValueError):
        safe_https_url("https://169.254.169.254/latest/meta-data")
    with pytest.raises(ValueError):
        safe_https_url("http://g1.globo.com/rss/g1/")

    big = gzip.compress(b"A" * (256 * 1024))
    with pytest.raises(ValueError):
        _safe_gunzip(big, max_bytes=16 * 1024)

    cog = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")
    cog.set_detected_owner_name("Ana")
    cog.learn_concepts_from_text("python tecnologia games")

    store = NewsRadarState(tmp_path / "news.json")
    assert store.read_mode == "autonomous"
    store.articles = [
        {"id": "1", "title": "Avanço em Python e tecnologia no Brasil", "category": "Tecnologia", "publisher": "Tecnoblog", "link": "https://tecnoblog.net/1"},
        {"id": "2", "title": "Receita genérica do dia", "category": "Geral", "publisher": "g1", "link": "https://g1.globo.com/2"},
    ]
    picked = store.pick_best_unread(cognitive=cog)
    assert picked is not None
    best, _score = picked
    assert best["id"] == "1"
    comment = comment_headline(best, "bryan", owner_name=cog.get_owner_name())
    assert "Ana" in comment


def test_interactive_cards_and_custom_poll(tmp_path):
    cog = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")
    for kind in ("poll", "quiz", "rps", "mystery_box", "checkin", "quick_reply"):
        card = generate_interactive_card(
            kind=kind,
            owner_name="Lucas",
            unlocked_accessories=["oculos", "coroa", "fone_gamer"],
            owned_themes=["classic", "retro"],
            recent_news_topic="Tecnologia",
            cognitive=cog,
        )
        assert card["kind"] == kind
        assert len(card["options"]) >= 2
        res = resolve_card_choice(card, card["options"][0]["id"], cognitive=cog, owner_name="Lucas")
        assert res["ok"] is True
        assert res["reply"]

    custom = build_custom_poll("Qual lanche hoje?", ["Pizza", "Hambúrguer", "Açaí"], owner_name="Lucas")
    assert custom is not None
    assert len(custom["options"]) == 3
    res_c = resolve_card_choice(custom, custom["options"][1]["id"], cognitive=cog, owner_name="Lucas")
    assert "Hambúrguer" in res_c["reply"]


def test_user_identity_and_security_regressions(tmp_path):
    assert sanitize_human_name("Admin") == ""
    assert sanitize_human_name("DESKTOP-9ABC12") == ""
    assert sanitize_human_name("Luke Oliveira") == "Luke"
    assert isinstance(detect_pc_user_name(), str)

    assert is_sensitive_window("code.exe", "pixel_editor.py") is False
    assert is_sensitive_window("chrome.exe", "Pagamento via Pix Banco") is True
    assert is_sensitive_window("code.exe", "tokenizer.py") is False
    assert is_sensitive_window("code.exe", "meu .env local") is True

    rep = offline_reply("bryan", "Bryan", "depois vamos ver a bola", {"emotion": "curioso"})
    assert "Oi!" not in rep

    sess = PetChatSession({"mode": "ollama", "ollama_url": "file:///etc/passwd"})
    assert sess.config["ollama_url"].startswith("http://")

    h = evaluate_system_health(battery_pct=12.0, plugged=False, temp_c=45.0)
    assert h["status"] == "critico"

    cmd = parse_and_run_command("/notícias", {"news": lambda _a: "ok-news"})
    assert cmd["ok"] is True and cmd["output"] == "ok-news"

    shop = PetShopState(tmp_path / "shop.json")
    before = shop.coins
    assert shop.earn("caress", count=0) == 0
    assert shop.coins == before

    inv = PetInventory(tmp_path / "inv.json")
    assert inv.items["ball"]["last_changed"] == 0.0


def test_lan_sync_qr_token_and_custom_name_merge(tmp_path):
    mem_a = tmp_path / "a"
    mem_b = tmp_path / "b"
    mem_a.mkdir()
    mem_b.mkdir()
    (mem_a / "nervous.json").write_text('{"version":1,"seed":42}', encoding="utf-8")
    (mem_a / "drives.json").write_text('{"energy":0.9,"stimulation":0.5,"contact":0.2}', encoding="utf-8")
    (mem_b / "nervous.json").write_text('{"version":1,"seed":42}', encoding="utf-8")
    (mem_b / "drives.json").write_text('{"energy":0.7,"stimulation":0.6,"contact":0.3}', encoding="utf-8")

    b_a = export_bundle("bryan", mem_a, origin="pc", custom_name="Pipoca")
    b_b = export_bundle("bryan", mem_b, origin="android", custom_name="")
    merged = merge_unified_bundles(b_a, b_b)
    assert merged["custom_name"] == "Pipoca"

    srv = LanSyncServer(
        mode="sync",
        role="sync",
        bind_host="127.0.0.1",
        bundle_provider=lambda: b_a,
    )
    info = srv.start()
    try:
        assert len(info["qr_token"]) >= 16
        assert info["qr_token"] in info["uri"]
        res = sync_bundle_with_peer("127.0.0.1", info["port"], info["qr_token"], b_b)
        assert res["ok"] is True
        assert res["bundle"]["custom_name"] == "Pipoca"
    finally:
        srv.stop()


def test_emotion_debug_mode_reasons_history_and_dialog(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.ui.emotion_debug_dialog import EmotionDebugDialog

    prof = config.PROFILES["normal"]
    em = EmotionState()
    now = 500.0
    em.update({"SAD": 14.0}, 2.0, prof, now=now)
    em.force("triste", 4.0, now + 0.1, PRIORITY["protesto"], reason="Saudade acumulada (estágio 2)")
    cur = em.update({"SAD": 14.0}, 0.5, prof, now=now + 0.1)
    assert cur == "triste"
    assert len(em.history) >= 1
    assert em.history[-1]["to"] == "triste"
    assert "Saudade" in em.history[-1]["reason"]
    assert em.last_contributions and em.last_contributions[0]["motor"] == "SAD"

    drives = Drives()
    drives.contact = 0.82
    drives.energy = 0.25
    care = CareState()
    care.hunger = 0.78
    sad = Protesto(tmp_path / "signs.txt", tmp_path / "sad.json", kind="tristeza")
    sad.grievance = 0.72
    sad.stage = 2
    brain = LIFBrain(seed=7)
    cog = CognitiveBrain(tmp_path / "cog.json", pet_id="bryan")
    cog.set_detected_owner_name("Lucas")

    rep = build_emotion_debug_report(
        pet_name="Bryan",
        owner_name="Lucas",
        emotion_state=em,
        current_emotion="triste",
        brain=brain,
        drives=drives,
        care=care,
        sad=sad,
        intensities={"LONELY": 0.85, "FATIGUE": 0.7},
        motor_activity={"SAD": 14.0},
        activity="AWAY",
        cognitive=cog,
        now=now + 0.2,
    )
    assert rep["emotion"] == "triste"
    assert "Saudade" in rep["primary_reason"]
    assert rep["override_active"] is True
    titles = " ".join(r["title"] for r in rep["reasons"])
    assert "Carência" in titles
    assert "Fome" in titles
    assert len(rep["history"]) >= 1
    txt = format_emotion_debug_text(rep)
    assert "MODO DEBUG DE SENTIMENTOS" in txt
    assert "Saudade" in txt

    em.force("contente", 3.0, now + 1.0, PRIORITY["carinho"], reason="Recebendo carinho agora")
    assert em.update({"CHEER": 12.0}, 0.5, prof, now=now + 1.0) == "contente"
    rep2 = build_emotion_debug_report(
        pet_name="Bryan",
        owner_name="Lucas",
        emotion_state=em,
        current_emotion="contente",
        brain=brain,
        drives=drives,
        care=care,
        caressing=True,
        intensities={"CARESS": 0.9},
        motor_activity={"CHEER": 12.0},
        cognitive=cog,
        now=now + 1.1,
    )
    assert "Recebendo carinho" in rep2["primary_reason"]

    qapp = QApplication.instance() or QApplication([])
    assert qapp is not None

    class _FakeApp:
        nome = "Bryan"
        plus_prefs = {"theme": "dark"}

        def emotion_debug_report(self):
            return rep

    dlg = EmotionDebugDialog(_FakeApp())
    assert "Triste" in dlg.lbl_emotion.text()
    assert dlg.list_reasons.count() >= 3
    assert dlg.list_history.count() >= 1
    dlg.close()


def test_laser_chase_stops_automatically_and_respects_cooldown(tmp_path):
    from PySide6.QtWidgets import QApplication
    from pestinha.world.toys_extra import LaserDotWidget

    qapp = QApplication.instance() or QApplication([])
    assert qapp is not None

    laser = LaserDotWidget(300.0, 300.0)
    laser.spawn_at(300.0, 300.0)
    t0 = laser.last_interaction
    caught = laser.step(0.016, t0 + 10.0, (0.0, 0.0, 1280.0, 720.0), (305.0, 300.0))
    assert caught is True
    assert laser.last_interaction == t0
    laser.hide()

    inv = PetInventory(tmp_path / "inv.json")
    inv.grant("laser")
    inv.set_out("laser", True, auto=True)
    act = inv.decide_action(
        1000.0,
        emotion="feliz",
        energy=0.9,
        laser_idle_s=LASER_MAX_SESSION_S + 1.0,
        allow_autonomy=True,
    )
    assert act is not None
    assert act["action"] == "stow"
    assert act["item"] == "laser"
    assert act["reason"] == "laser_session_done"

    inv.set_out("laser", False, auto=True)
    inv.set_out("ball", True, auto=False)
    inv.set_out("notebook", True, auto=False)
    inv.set_locked("jetpack", True)
    inv._laser_cooldown_until = 1000.0 + LASER_COOLDOWN_S
    no_reopen = inv.decide_action(
        1060.0,
        emotion="feliz",
        energy=0.9,
        allow_autonomy=True,
    )
    assert no_reopen is None or no_reopen.get("item") != "laser"
