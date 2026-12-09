import json
import time
from pathlib import Path

import numpy as np

from pestinha import config
from pestinha.body.desenho_rosto import ACESSORIOS, aparencia_de
from pestinha.core.ai_chat import offline_reply
from pestinha.core.autonomy import AutonomyEngine
from pestinha.core.cognitive_brain import COGNITIVE_STAGES, CognitiveBrain, TRAIT_NAMES
from pestinha.core.cognitive_v6_layers import (
    DreamReplayEngine,
    GoalStackEngine,
    MetacognitionLayer,
    OwnerMentalModel,
    SemanticHierarchy,
    WorkingMemoryBuffer,
)
from pestinha.core.emotion import EmotionState, MOTOR_VECTORS
from pestinha.core.emotion_debug import build_emotion_debug_report, format_emotion_debug_text
from pestinha.core.nervous_system import (
    INTER_SPEC,
    LEARNED_VERSION,
    LIFBrain,
    MOTOR_SPEC,
    NEUROMODULATORS,
    SENSORY_SPEC,
)
from pestinha.core.progression import ACHIEVEMENTS, ProgressionState, UNLOCKABLE_ACCESSORIES
from pestinha.core.unified_backup import _merge_cognitive_dicts
from pestinha.services.neural_worker import NeuralWorker
from pestinha.ui.rotulos import nome_canal


def test_v4_version_and_scale_pc_and_android():
    assert config.APP_VERSAO == "5.0.0"
    assert len(NEUROMODULATORS) == 14
    assert len(SENSORY_SPEC) == 68
    assert len(INTER_SPEC) == 48
    assert len(MOTOR_SPEC) == 36
    assert LEARNED_VERSION == 7

    pc_brain = LIFBrain(seed=7, scale_profile="pc")
    pc_stats = pc_brain.brain_stats()
    assert pc_stats["version"] == 7
    assert pc_stats["scale_profile"] == "pc"
    assert pc_stats["neurons"] == 7000
    assert pc_stats["pools"] == 152
    assert pc_stats["synapses"] >= 2_200_000
    assert int(np.count_nonzero(pc_brain.csr_data)) >= 2_200_000
    assert pc_stats["plastic_pathways"] == 1848
    assert pc_brain.csr_data.dtype == np.float32
    assert pc_brain.csr_ram_mb < 36.0

    and_brain = LIFBrain(seed=7, scale_profile="android")
    and_stats = and_brain.brain_stats()
    assert and_stats["scale_profile"] == "android"
    assert and_stats["neurons"] >= 5000
    assert and_stats["pools"] == 152
    assert and_stats["synapses"] >= 1_100_000
    assert int(np.count_nonzero(and_brain.csr_data)) >= 1_100_000
    assert and_stats["plastic_pathways"] == 1848
    assert and_brain.csr_ram_mb < 20.0

    for pool in pc_brain.pools:
        assert nome_canal(pool["name"]) != ""


def test_v4_10_neuromodulators_stdp_and_cross_profile_sync(tmp_path: Path):
    pc_brain = LIFBrain(seed=42, scale_profile="pc")
    pc_brain.stimulate({
        "CARESS": 0.9,
        "BOND_WARMTH": 0.85,
        "PLAY_RUSH": 0.7,
        "GOAL_DRIVE": 0.8,
        "CIRCADIAN_NIGHT": 0.8,
    })
    for _ in range(6):
        pc_brain.step(100)
        pc_brain.learn(0.6, 0.1, 0.01)

    rates = pc_brain.neuromodulator_rates()
    assert len(rates) == 14
    for nm in NEUROMODULATORS:
        assert nm in rates
        assert rates[nm] >= 0.0
    assert rates["OXYTOCIN"] > 1.0
    assert rates["DOPAMINE"] > 1.0

    cons = pc_brain.consolidate_synapses()
    assert cons["consolidations"] == 1
    assert cons["synapses"] >= 2_000_000

    nervous_path = tmp_path / "nervous_cross.json"
    pc_brain.save(str(nervous_path))

    and_brain = LIFBrain(seed=42, scale_profile="android")
    assert and_brain.load(str(nervous_path)) is True
    assert and_brain.consolidation_count == 1
    np.testing.assert_allclose(and_brain.learned, pc_brain.learned, atol=1e-5)

    legacy_v5 = {
        "version": 1,
        "seed": 42,
        "saved_at": time.time(),
        "learned_version": 5,
        "efficacy": {"CARESS": [0.8] * 12, "MOTION": [0.9] * 12},
        "learned": {"CARESS": {"DOPAMINE": 0.025, "PLAYFUL": 0.018}},
        "inter_learned": {"HIPPO": {"ASSOC": 0.012}},
    }
    leg_path = tmp_path / "legacy_v5.json"
    leg_path.write_text(json.dumps(legacy_v5), encoding="utf-8")
    migrated = LIFBrain(seed=42, scale_profile="pc")
    assert migrated.load(str(leg_path)) is True
    assert abs(float(migrated.learned[migrated.sensory_names.index("CARESS"), migrated.plastic_posts.index("DOPAMINE")]) - 0.025) < 1e-4


def test_v4_six_cognitive_layers_and_iq_360(tmp_path: Path):
    assert len(TRAIT_NAMES) == 10
    assert "empatico" in TRAIT_NAMES and "criativo" in TRAIT_NAMES
    assert "estrategista" in TRAIT_NAMES and "visionario" in TRAIT_NAMES
    assert len(COGNITIVE_STAGES) == 16
    assert COGNITIVE_STAGES[0][0] == 540

    wm = WorkingMemoryBuffer()
    wm.push("app", "vscode", "Programando Python", salience=0.9)
    wm.push("music", "rock", "Ouvindo Rock", salience=0.8)
    assert len(wm.top_items(5)) == 2
    wm.decay_tick(dt_s=15.0, ach_hz=30.0, glut_hz=20.0, gaba_hz=5.0)
    assert wm.load_factor() > 0.0

    gs = GoalStackEngine()
    gs.ensure_active_goals(traits={"nerd": 80, "empatico": 75}, owner_state="interativo", hour=15)
    assert len(gs.active_goals()) == 3
    first_kind = gs.active_goal()["kind"]
    done = gs.advance_goal(first_kind, delta=5.0)
    assert len(done) >= 1 and gs.completed_count() >= 1

    om = OwnerMentalModel()
    st_f = om.update(activity="trabalho", typing_rate=0.85, idle_s=2.0, hour=14, dismiss_recent=0.0)
    assert st_f["state"] == "focado"
    assert om.should_be_gentle() is True
    st_i = om.update(activity="social", typing_rate=0.2, idle_s=1.0, hour=19, caress_recent=0.8, chat_sentiment=0.7)
    assert st_i["state"] == "interativo"

    sh = SemanticHierarchy()
    sh.rebuild({
        "python": {"w": 4.0, "last": 100.0, "edges": {"algoritmo": 2.0}},
        "minecraft": {"w": 3.0, "last": 100.0, "edges": {}},
        "spotify": {"w": 2.5, "last": 100.0, "edges": {}},
    })
    top_d = [d for d, _ in sh.top_domains(3)]
    assert "tecnologia" in top_d and "games" in top_d and "musica" in top_d

    de = DreamReplayEngine()
    d1 = de.generate_dream(owner_name="Lucas", concepts=["python", "estrelas"], mood_label="Feliz", melatonin_hz=18.0)
    assert d1["story"] and de.count() == 1
    popped = de.pop_unshared_dream()
    assert popped is not None and popped["id"] == d1["id"]
    assert de.pop_unshared_dream() is None

    mc = MetacognitionLayer()
    res_mc = mc.evaluate(
        brain_stats={"oxytocin_hz": 28.0, "acetylcholine_hz": 25.0, "serotonin_hz": 22.0, "prefrontal_hz": 30.0},
        mood_label="Feliz",
        owner_model=om,
        working_mem=wm,
        active_goal=gs.active_goal(),
        top_concepts=["python"],
    )
    assert res_mc["dominant_modulator"] == "OXYTOCIN"
    assert res_mc["inner_thought"]

    brain = LIFBrain(seed=7, scale_profile="android")
    cog = CognitiveBrain(tmp_path / "cog_v6.json", pet_id="bryan")
    cog.learn_concepts_from_text("python neural minecraft spotify cafe musica", weight=2.0)
    cog.update_cognition_v6(neural_brain=brain, mood_label="Feliz", activity="trabalho", typing_rate=0.7)
    slp = cog.consolidate_sleep(brain, mood_label="Calmo")
    assert slp["dream"]["story"]
    sm = cog.summary(brain)
    assert sm["version"] == 7
    assert sm["dreams_count"] >= 1
    assert sm["top_domains"]
    assert "sonho" in offline_reply("bryan", "Bryan", "qual foi seu ultimo sonho?", cognitive=cog).lower()
    assert "meta" in offline_reply("bryan", "Bryan", "qual sua meta atual?", cognitive=cog).lower()

    v5_raw = {"version": 5, "pet_id": "bryan", "traits": {"zueiro": 88.0}, "owner_facts": {"apelido": "Lucas"}}
    cog_mig = CognitiveBrain(pet_id="bryan", raw=v5_raw)
    assert cog_mig.traits["zueiro"] == 88.0
    assert "empatico" in cog_mig.traits and "criativo" in cog_mig.traits
    merged = _merge_cognitive_dicts(cog.to_dict(), cog_mig.to_dict(), "bryan")
    assert merged["version"] == 7
    assert merged["dream_journal"]["total_dreams"] >= 1


def test_v4_achievements_accessories_autonomy_and_emotion_debug(tmp_path: Path):
    assert len(ACHIEVEMENTS) == 48
    assert "halo_sinaptico" in UNLOCKABLE_ACCESSORIES
    assert "oculos_neural" in UNLOCKABLE_ACCESSORIES
    assert "halo_sinaptico" in ACESSORIOS and "oculos_neural" in ACESSORIOS
    ap = aparencia_de({"acessorios": {"halo_sinaptico": "#00f5d4", "oculos_neural": "#7c4dff"}})
    acc_ids = {k for k, _ in ap.acessorios}
    assert "halo_sinaptico" in acc_ids and "oculos_neural" in acc_ids

    prog = ProgressionState(tmp_path / "prog.json")
    for _ in range(3):
        prog.record_event("dream_recalled")
        prog.record_event("goal_completed")
    for _ in range(5):
        prog.record_event("metacog_insight")
        prog.record_event("empathy_moment")
    for aid in ("mente_milionaria", "sonhador_lucido", "estrategista_autonomo", "telepatia_afetiva", "metacognicao_desperta"):
        assert aid in prog.unlocked
    assert prog.is_accessory_unlocked("halo_sinaptico")
    assert prog.is_accessory_unlocked("oculos_neural")

    for m in ("THINK_DEEP", "DREAM_SHARE", "GOAL_PURSUE", "EMPATHY_CHECK", "SOOTHE_CALM", "IDEA_SPARK", "BOND_NUZZLE"):
        assert m in MOTOR_VECTORS

    brain = LIFBrain(seed=7, scale_profile="android")
    brain.stimulate({"BOND_WARMTH": 0.9, "CARESS": 0.8})
    brain.step(100)
    cog = CognitiveBrain(tmp_path / "cog_dbg.json", pet_id="bryan")
    cog.update_cognition_v6(neural_brain=brain, mood_label="Feliz", activity="social", caress_recent=0.9)
    cog.consolidate_sleep(brain, mood_label="Calmo")

    auto = AutonomyEngine()
    sp = auto.decide_spontaneous_action(100.0, level="full", energy=0.8, cognitive=cog)
    assert sp is not None and sp["kind"] == "share_dream"

    em = EmotionState()
    em.update(brain.motor_activity(), 0.2, config.PROFILES["normal"])
    rep = build_emotion_debug_report(
        pet_name="Bryan",
        owner_name="Lucas",
        emotion_state=em,
        brain=brain,
        cognitive=cog,
        intensities={"BOND_WARMTH": 0.9},
        motor_activity=brain.motor_activity(),
    )
    assert "oxytocin_hz" in rep["vitals"] and "glutamate_hz" in rep["vitals"]
    assert rep["brain_scale"]["synapses"] >= 1_050_000
    assert rep["cognition_v6"]["metacognition"]["inner_thought"]
    txt = format_emotion_debug_text(rep)
    assert "14 Neuromoduladores" in txt and "Cognição v7" in txt


def test_v4_neural_worker_nonblocking_and_thread_safe():
    brain = LIFBrain(seed=11, scale_profile="android")
    brain.recording = True
    nw = NeuralWorker(brain, force_async=True)
    try:
        t0 = time.perf_counter()
        for _ in range(12):
            nw.submit({"CARESS": 0.85, "PLAY_RUSH": 0.75}, 80, 0.4, 0.1, 0.01)
            mot = brain.motor_activity()
            assert "CHEER" in mot
            _ = brain.raster_snapshot()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert elapsed_ms < 250.0
        deadline = time.monotonic() + 3.0
        while nw.steps_completed == 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert nw.steps_completed >= 1
        snap = nw.sync_call(brain.to_state_dict)
        assert snap["learned_version"] == 7
        assert len(brain.raster_snapshot()) >= 1
    finally:
        nw.stop(timeout=2.0)
    assert nw.active is False
