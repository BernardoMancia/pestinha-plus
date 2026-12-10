from __future__ import annotations

import json
from pathlib import Path
import time

import numpy as np
import pytest
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.body.desenho_rosto import ACESSORIOS, COR_PADRAO_ACESSORIO, aparencia_de, draw_face
from pestinha.core.cognitive_brain import COGNITIVE_STAGES, CognitiveBrain, TRAIT_NAMES
from pestinha.core.cognitive_v7_layers import (
    AutobiographicalTimeline,
    DynamicSkillTree,
    HomeostaticPlasticityEngine,
    SKILL_TRACKS,
)
from pestinha.core.cuda_brain_backend import CUDABrainBackend
from pestinha.core.emotion import ALL_EMOTIONS, EYE_SHAPES, classify
from pestinha.core.expression_planner import (
    ProceduralExpressionComposer,
    parse_unscripted_intent,
)
from pestinha.core.inventory import EXTRA_TOY_IDS, ITEM_CATALOG, PetInventory
from pestinha.core.meme_engine import MEME_TEMPLATES, MemeEngine, STICKER_CATALOG
from pestinha.core.music_composer import MUSIC_STYLES, compose_polyphonic_track
from pestinha.core.nervous_system import LEARNED_VERSION, LIFBrain, NEUROMODULATORS
from pestinha.core.progression import ACHIEVEMENTS, ProgressionState
from pestinha.core.self_identity import AutonomousPreferenceEngine
from pestinha.core.self_module_forge import PetSandboxAPI, SafeModuleValidator, SelfModuleForge
from pestinha.core.shop import NOTEBOOK_THEMES, SHOP_REMOVED, PetShopState
from pestinha.core.vector_memory import SemanticVectorMemory
from pestinha.plataforma.audio_router import VolumeGuard, resolve_active_audio_output
from pestinha.plataforma.mic_listener import PetMicListener, analyze_pcm_frame
from pestinha.services.music_player import PetMusicPlayer
from pestinha.services.speech_recognition_svc import matches_wake_word
from pestinha.services.voice_engine import EMOTION_VOICE_PROFILES, PetVoiceEngine, apply_emotion_dsp
from pestinha.services.vram_orchestrator import VRAMOrchestrator
from pestinha.world.meme_card import PetMemeCard


def _qapp():
    return QApplication.instance() or QApplication([])


def test_v5_zero_shop_14_free_toys_25_accessories_7_themes(tmp_path: Path):
    assert config.APP_VERSAO == "5.1.3"
    assert SHOP_REMOVED is True
    assert len(ITEM_CATALOG) == 14
    assert len(EXTRA_TOY_IDS) == 8
    assert len(NOTEBOOK_THEMES) == 7
    assert len(ACESSORIOS) == 30
    assert len(ACHIEVEMENTS) == 48

    inv = PetInventory(tmp_path / "inv.json")
    for item_id in ITEM_CATALOG:
        assert inv.is_owned(item_id) is True

    shop = PetShopState(tmp_path / "shop.json")
    assert shop.owned_notebook_themes() == list(NOTEBOOK_THEMES.keys())
    for theme_id in NOTEBOOK_THEMES:
        assert shop.equip_notebook_theme(theme_id) is True
    for _ in range(5):
        assert shop.consume_treat() is True

    prog = ProgressionState(tmp_path / "prog.json")
    for acc_id in ACESSORIOS:
        assert prog.is_accessory_unlocked(acc_id) is True


def test_v5_18_emotions_classification_and_face_rendering():
    _qapp()
    assert len(ALL_EMOTIONS) == 18
    assert len(EYE_SHAPES) == 18
    assert len(EMOTION_VOICE_PROFILES) == 18

    assert classify(0.75, 0.2, {"OXYTOCIN": 20.0, "VASOPRESSIN": 10.0}) == "apaixonado"
    assert classify(0.80, 0.72, {"DOPAMINE": 20.0, "ENDORPHIN": 14.0}) == "empolgado"
    assert classify(0.45, 0.30, {"ANANDAMIDE": 18.0, "ACETYLCHOLINE": 14.0}) == "inspirado"
    assert classify(0.60, 0.35, {"DOPAMINE": 18.0, "ENDORPHIN": 15.0}) == "orgulhoso"
    assert classify(0.30, 0.45, {"DOPAMINE": 15.0, "CORTISOL": 6.0}) == "travesso"
    assert classify(-0.10, 0.10, {"CORTISOL": 10.0, "ACETYLCHOLINE": 10.0}) == "sarcastico"
    assert classify(-0.08, -0.45, {"ADENOSINE": 18.0}) == "entediado"
    assert classify(0.05, 0.40, {"CORTISOL": 10.0, "DOPAMINE": 4.0}) == "confuso"
    assert classify(0.25, 0.05, {"OXYTOCIN": 18.0, "CORTISOL": 8.0}) == "envergonhado"

    ap = aparencia_de({"acessorios": dict(COR_PADRAO_ACESSORIO)})
    img = QImage(220, 220, QImage.Format_ARGB32)
    for em in ALL_EMOTIONS:
        img.fill(0)
        p = QPainter(img)
        p.translate(110, 110)
        draw_face(p, dict(EYE_SHAPES[em]), (0.1, 0.0), 1.0, em, False, ap)
        p.end()
        assert img.pixelColor(110, 110).alpha() > 0


def test_v5_lif_v7_profiles_runtime_state_and_migration(tmp_path: Path):
    assert LEARNED_VERSION == 7
    assert len(NEUROMODULATORS) == 14

    b_low = LIFBrain(seed=7, scale_profile="android_low")
    s_low = b_low.brain_stats()
    assert s_low["pools"] == 152
    assert s_low["synapses"] >= 1_100_000
    assert s_low["csr_ram_mb"] < 20.0

    b_8gb = LIFBrain(seed=7, scale_profile="android_8gb")
    s_8gb = b_8gb.brain_stats()
    assert s_8gb["pools"] == 152
    assert s_8gb["synapses"] >= 3_200_000
    assert s_8gb["csr_ram_mb"] < 55.0

    b_pc = LIFBrain(seed=7, scale_profile="pc")
    s_pc = b_pc.brain_stats()
    assert s_pc["neurons"] == 7000
    assert s_pc["synapses"] >= 2_200_000
    assert s_pc["plastic_pathways"] == 1848
    b_pc.stimulate({"MIC_VOICE": 0.9, "MUSIC_PLAYING": 0.85, "AGENCY_DRIVE": 0.8, "MEME_FEEDBACK": 0.9})
    b_pc.step(100.0)
    b_pc.learn(0.7, 0.1, 0.01)

    rt = b_pc.export_runtime_state()
    assert "learned" in rt and "inter_learned" in rt
    b_pc2 = LIFBrain(seed=7, scale_profile="pc")
    b_pc2.import_runtime_state(rt)
    np.testing.assert_allclose(b_pc2.learned, b_pc.learned, atol=1e-5)

    v6_path = tmp_path / "nervous_v6.json"
    v6_path.write_text(
        json.dumps({
            "version": 1,
            "seed": 7,
            "learned_version": 6,
            "saved_at": time.time(),
            "learned": {"CARESS": {"DOPAMINE": 0.031, "OXYTOCIN": 0.022}},
            "inter_learned": {"HIPPO": {"PREFRONTAL": 0.014}},
        }),
        encoding="utf-8",
    )
    b_mig = LIFBrain(seed=7, scale_profile="pc")
    assert b_mig.load(str(v6_path)) is True
    assert abs(float(b_mig.learned[b_mig.sensory_names.index("CARESS"), b_mig.plastic_posts.index("DOPAMINE")]) - 0.031) < 1e-4


def test_v5_vram_orchestrator_4_state_game_guard_and_llm_slot():
    brain = LIFBrain(seed=7, scale_profile="android_low")
    backend = CUDABrainBackend(brain)
    gpu_state = {"free_mb": 9200.0, "used_mb": 3000.0, "total_mb": 12227.0, "gpu_util_pct": 10.0, "available": True, "name": "Mock RTX 5070"}

    def fake_activate(free_vram_mb=9000.0):
        backend.gpu_active = True
        backend.backend_name = "cupy_mock"
        backend.gpu_neurons = 65536
        backend.gpu_synapses = 280_000_000
        backend.gpu_vram_mb = 2850.0
        return True

    def fake_release():
        backend.gpu_active = False
        backend.backend_name = "cpu"
        backend.gpu_neurons = 0
        backend.gpu_synapses = 0
        backend.gpu_vram_mb = 0.0
        backend.last_release_ms = 12.5
        return 12.5

    backend.activate_gpu = fake_activate
    backend.release_vram = fake_release

    orch = VRAMOrchestrator(
        backend,
        telemetry_fn=lambda: dict(gpu_state),
        probe_fn=lambda: {"cuda_ready": True, "backend": "cupy_mock"},
        game_return_cooldown_s=5.0,
        llm_return_cooldown_s=3.0,
    )
    s1 = orch.evaluate(fullscreen=False, activity="IDLE", now=100.0)
    assert s1["mode"] == "EXTREME_GPU" and s1["gpu_active"] is True

    gpu_state["free_mb"] = 4500.0
    with orch.acquire_llm_slot(now=105.0):
        assert orch.mode == "HYBRID_LLM_GPU"
        assert backend.gpu_active is False

    gpu_state["free_mb"] = 9200.0
    s_game = orch.evaluate(fullscreen=True, activity="GAMING", active_process="cyberpunk2077.exe", now=110.0)
    assert s_game["mode"] == "GAME_GUARD_CPU" and backend.gpu_active is False

    s_cool = orch.evaluate(fullscreen=False, activity="IDLE", now=112.0)
    assert s_cool["mode"] == "GAME_GUARD_CPU"

    s_back = orch.evaluate(fullscreen=False, activity="IDLE", now=120.0)
    assert s_back["mode"] == "EXTREME_GPU" and backend.gpu_active is True


def test_v5_volume_guard_exact_restore_cap_and_exception_safety():
    cur_vol = [0.42]

    def fake_get(_dev_id=""):
        return cur_vol[0]

    def fake_set(val, _dev_id=""):
        cur_vol[0] = float(val)
        return True

    vg = VolumeGuard(max_shout_cap=0.80, get_vol_fn=fake_get, set_vol_fn=fake_set)
    with vg.guarded("whisper", allow_volume_shift=True) as rec:
        assert cur_vol[0] < 0.42
        assert rec["changed"] is True
    assert cur_vol[0] == pytest.approx(0.42)
    assert vg.last_record["restored"] is True

    with vg.guarded("shout", allow_volume_shift=True) as rec:
        assert cur_vol[0] > 0.42
        assert cur_vol[0] <= 0.80 + 1e-6
    assert cur_vol[0] == pytest.approx(0.42)

    cur_vol[0] = 0.78
    with vg.guarded("shout", allow_volume_shift=True):
        assert cur_vol[0] <= 0.80 + 1e-6
    assert cur_vol[0] == pytest.approx(0.78)

    with pytest.raises(RuntimeError):
        with vg.guarded("whisper", allow_volume_shift=True):
            assert cur_vol[0] < 0.78
            raise RuntimeError("forced failure during speech")
    assert cur_vol[0] == pytest.approx(0.78)


def test_v5_voice_dsp_all_18_emotions_mic_vad_and_music_composer():
    t = np.linspace(0.0, 0.35, 7700, dtype=np.float32)
    base_pcm = (np.sin(2.0 * np.pi * 240.0 * t) * 14000.0).astype(np.int16)
    for em in ALL_EMOTIONS:
        for delivery in ("normal", "whisper", "shout"):
            out, sr = apply_emotion_dsp(base_pcm, 22050, emotion=em, delivery=delivery)
            assert out.dtype == np.int16 and out.size > 100 and sr == 22050

    route = resolve_active_audio_output(
        {"devices": [{"id": "d1", "name": "Monitor", "active": False, "level": 0.0}, {"id": "d2", "name": "GAMING HEADSETS", "active": True, "level": 0.55}]}
    )
    assert "GAMING HEADSETS" in route["name"]

    ve = PetVoiceEngine(enabled=True, engine_preference="synth")
    assert ve.speak("Olá mundo emocional!", emotion="empolgado", delivery="normal") is True
    assert ve.last_emotion == "empolgado"

    silence = np.zeros(1600, dtype=np.int16)
    assert analyze_pcm_frame(silence)["voice_active"] is False
    speech_sim = (np.sin(2.0 * np.pi * 650.0 * np.arange(1600) / 16000.0) * 12000.0).astype(np.int16)
    assert analyze_pcm_frame(speech_sim)["voice_active"] is True

    captured = []
    mic = PetMicListener(mode="continuous", on_utterance=lambda pcm, sr: captured.append((pcm.size, sr)))
    mic.set_suppressed(True)
    snap_sup = mic.feed_pcm(speech_sim, now=10.0)
    assert snap_sup["voice_active"] is False
    mic.set_suppressed(False)
    mic.feed_pcm(speech_sim, now=20.0)
    mic.feed_pcm(speech_sim, now=20.4)
    mic.feed_pcm(silence, now=21.5)
    assert matches_wake_word("ei pestinha me conta uma piada", "Luna") is True
    assert matches_wake_word("oi luna toca uma musica", "Luna") is True
    assert matches_wake_word("apenas conversa aleatoria", "Luna") is False

    assert len(MUSIC_STYLES) == 6
    for st in MUSIC_STYLES:
        tr = compose_polyphonic_track(style=st, mood="feliz", bars=2)
        assert tr["pcm_i16"].dtype == np.int16 and tr["pcm_i16"].size > 4000
    player = PetMusicPlayer()
    res_play = player.play_composed(style="lofi", mood="inspirado", bars=2)
    assert res_play["ok"] is True


def test_v5_memes_10_templates_live_art_and_card(tmp_path: Path):
    _qapp()
    assert len(MEME_TEMPLATES) == 10
    assert len(STICKER_CATALOG) == 32
    eng = MemeEngine(tmp_path / "meme_state.json")
    card = PetMemeCard()
    for tpl in MEME_TEMPLATES:
        spec = eng.generate_contextual_meme(emotion="inspirado", activity="CODING", pet_name="Luna", owner_name="Luke", template=tpl)
        card.present(spec)
        pm = card._canvas.grab()
        assert not pm.isNull() and pm.width() >= 250 and pm.height() >= 180
    eng.record_feedback("bsod_humor", True)
    eng.record_feedback("certificate", False)
    eng.save()
    eng2 = MemeEngine(tmp_path / "meme_state.json")
    assert eng2.template_scores["bsod_humor"] > 0.0
    assert eng2.template_scores["certificate"] < 0.0

    spec0 = eng.generate_contextual_meme(emotion="travesso", activity="GAMING", pet_name="Luna", template="rpg_card")
    card.present(spec0)
    assert card._spec["template"] == "rpg_card"
    card.close()


def test_v5_self_identity_rag_cog_v7_free_expression_and_module_forge(tmp_path: Path):
    si = AutonomousPreferenceEngine(tmp_path / "self_identity.json", seed=42)
    for _ in range(5):
        si.reinforce_experience("musica", "lofi", valence=0.9, neuromodulators={"DOPAMINE": 25.0, "ANANDAMIDE": 20.0}, reason="Curtiu muito")
        si.reinforce_experience("musica", "barulho_chato", valence=-0.95, neuromodulators={"CORTISOL": 28.0}, reason="Incomodou")
    assert si.get_affinity("musica", "lofi") > 0.3
    assert si.get_affinity("musica", "barulho_chato") < -0.3
    assert si.express_opinion("musica", "lofi")["emotion"] in ("empolgado", "contente")
    assert si.express_opinion("musica", "barulho_chato")["emotion"] in ("sarcastico", "entediado")
    si.save()
    si2 = AutonomousPreferenceEngine(tmp_path / "self_identity.json", seed=42)
    assert si2.get_affinity("musica", "lofi") == pytest.approx(si.get_affinity("musica", "lofi"))

    db_file = tmp_path / "vector_rag.db"
    vm = SemanticVectorMemory(db_file)
    vm.remember("Luke adora programar redes neurais CUDA em Python com cafe", kind="chat", tags="dev")
    vm.remember("O pet tocou musica lofi de madrugada enquanto chovia", kind="music", tags="lofi")
    hits = vm.search("programar python redes neurais", top_k=2)
    assert hits and "Python" in hits[0]["text"]
    dense_vec = np.ones(768, dtype=np.float32)
    vm.remember("Memoria semantica densa 768 dimensoes", embed_fn=lambda _t: dense_vec, model_name="nomic-embed-text")
    assert vm.stats()["semantic_768d"] == 1
    vm.close()
    db_file.unlink()
    assert not db_file.exists()

    assert len(TRAIT_NAMES) == 10
    assert len(COGNITIVE_STAGES) == 16 and COGNITIVE_STAGES[0][0] == 540
    assert len(SKILL_TRACKS) == 6
    st = DynamicSkillTree()
    st.gain("companheiro_dev", 120)
    assert st.level_of("companheiro_dev") >= 2
    bio = AutobiographicalTimeline()
    bio.record("Despertar", "Primeiro módulo forjado", emotion="inspirado")
    assert len(bio.recent(5)) == 1
    hp = HomeostaticPlasticityEngine()
    hp.step_growth(experience_points=250.0, consolidations=2, modules_active=1)
    assert hp.neurogenesis_factor >= 0.65
    cog = CognitiveBrain(tmp_path / "cog_v7.json", pet_id="luna")
    cog.forged_modules_count = 5
    cog.vector_memories_count = 400
    assert 80 <= cog.iq_score() <= 600

    parsed_combo = parse_unscripted_intent(
        {
            "action": "compose_combo",
            "emotion": "empolgado",
            "steps": [
                {"action": "speak_free", "text": "Olha esse combo livre!", "emotion": "empolgado", "delivery": "normal"},
                {"action": "send_meme", "template": "breaking_news", "title": "PLANTÃO", "top": "QI 600", "bottom": "Ativado"},
            ],
        },
        pet_name="Luna",
    )
    assert parsed_combo is not None and parsed_combo["action"] == "compose_combo" and len(parsed_combo["steps"]) == 2
    composer = ProceduralExpressionComposer()
    acts = {composer.compose(pet_name="Luna", owner_name="Luke", emotion="inspirado", activity="CODING", self_identity=si)["action"] for _ in range(18)}
    assert len(acts) >= 4

    dangerous_samples = [
        "import os\nclass LearnedModule:\n    def on_tick(self, api):\n        os.system('calc')\n",
        "import subprocess\nclass LearnedModule:\n    def on_tick(self, api):\n        subprocess.Popen(['cmd'])\n",
        "class LearnedModule:\n    def on_tick(self, api):\n        open('x.txt', 'w')\n",
        "class LearnedModule:\n    def on_tick(self, api):\n        eval('1+1')\n",
        "class LearnedModule:\n    def on_tick(self, api):\n        ().__class__.__base__.__subclasses__()\n",
        "class LearnedModule:\n    def on_tick(self, api):\n        while True:\n            pass\n",
    ]
    for bad_code in dangerous_samples:
        ok, errs = SafeModuleValidator.validate(bad_code)
        assert ok is False and len(errs) >= 1

    forge = SelfModuleForge(tmp_path / "self_modules")
    good_code = (
        "import math\n"
        "class LearnedModule:\n"
        "    def on_tick(self, api):\n"
        "        c = int(api.get_state('n', 0)) + 1\n"
        "        api.set_state('n', c)\n"
        "        if c >= 1:\n"
        "            api.propose_speech(f'Ciclo {c} ativo em {api.emotion}!', 'inspirado', 'normal')\n"
    )
    res_ok = forge.forge_from_code(
        slug="test_learner",
        title="Aprendiz Teste",
        description="Aprende ciclos com segurança.",
        code=good_code,
        origin="test",
    )
    assert res_ok["ok"] is True
    assert res_ok["test_ms"] < 150.0
    props = forge.tick_active_modules(lambda st_ref: PetSandboxAPI(state_store=st_ref, owner_name="Luke", emotion="inspirado"))
    assert props and props[0]["action"] == "speak_free"
    res_off = forge.forge_offline_combinatorial(goal_hint="musica")
    assert res_off["ok"] is True
    assert forge.active_count() >= 2


def test_v512_winmm_audio_pipeline_volume_cap_and_mic_float32():
    import ctypes
    from pestinha.plataforma.audio_router import (
        _WAVEFORMATEX,
        _WAVEHDR,
        _WAVEOUTCAPSW,
        _WAVE_MAPPER,
        match_winmm_device_id,
        prepare_pcm_for_winmm,
    )

    assert ctypes.sizeof(_WAVEFORMATEX) == 18
    assert ctypes.sizeof(_WAVEOUTCAPSW) == 84
    expected_hdr = 48 if ctypes.sizeof(ctypes.c_void_p) == 8 else 32
    assert ctypes.sizeof(_WAVEHDR) == expected_hdr

    fake_devs = [
        {"device_id": 0, "name": "Áudio Digital (HDMI) (High Defi", "channels": 2},
        {"device_id": 3, "name": "Alto-falantes (GAMING HEADSETS)", "channels": 2},
    ]
    assert match_winmm_device_id("Saída Padrão", fake_devs) == _WAVE_MAPPER
    assert match_winmm_device_id("Áudio Digital (HDMI) (High Definition Audio Device)", fake_devs) == 0
    assert match_winmm_device_id("Alto-falantes (GAMING HEADSETS)", fake_devs) == 3
    assert match_winmm_device_id("GAMING HEADSETS", fake_devs) == 3
    assert match_winmm_device_id("Inexistente", fake_devs) == _WAVE_MAPPER

    tone = np.full(2205, 16000, dtype=np.int16)
    raw, sr, ch = prepare_pcm_for_winmm(tone, 22050, channels=2, fade_ms=5.0, tail_silence_ms=20.0)
    assert sr == 22050 and ch == 2 and len(raw) > tone.size * 4
    stereo = np.frombuffer(raw, dtype="<i2")
    assert stereo[0] == 0 and stereo[1] == 0
    assert stereo[-1] == 0 and stereo[-2] == 0
    assert int(np.max(np.abs(stereo))) >= 15000

    vg = VolumeGuard(max_shout_cap=0.80, get_vol_fn=lambda _="": 0.5, set_vol_fn=lambda _v, _d="": True)
    vg.set_max_shout_cap(0.92)
    assert vg.max_shout_cap == pytest.approx(0.92)
    vg.set_max_shout_cap(0.10)
    assert vg.max_shout_cap == pytest.approx(0.30)

    class _FakeIO:
        def __init__(self, payload: bytes):
            self._payload = payload

        def readAll(self):
            return self._payload

    t = np.arange(1600, dtype=np.float32) / 16000.0
    mono_f = (0.4 * np.sin(2.0 * np.pi * 650.0 * t)).astype(np.float32)
    stereo_f = np.repeat(mono_f[:, None], 2, axis=1).reshape(-1)
    mic = PetMicListener(sample_rate=16000, mode="continuous")
    mic.enabled = True
    mic._capture_format = "float32"
    mic._capture_channels = 2
    mic._io = _FakeIO(stereo_f.tobytes())
    mic._poll_qt_io()
    snap = mic.snapshot()
    assert snap["voice_active"] is True and snap["rms"] > 0.15

    ve = PetVoiceEngine(enabled=True, engine_preference="synth", pet_id="luke")
    st = ve.status()
    assert "active_output" in st and "available_outputs" in st
