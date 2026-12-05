import io
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.app import PestinhaApp
from pestinha.body.cursor_play import CursorPlayController
from pestinha.body.desenho_rosto import ACESSORIOS, COR_PADRAO_ACESSORIO, aparencia_de, draw_face
from pestinha.body.pet_art import (
    BUILTIN_ART_IDS,
    cache_memory_bytes,
    clear_cache,
    load_pet_art,
    resolve_art_id,
)
from pestinha.core.ai_chat import (
    LOCAL_MODEL_PROFILES,
    PetChatSession,
    benchmark_local_model,
    discover_local_models,
)
from pestinha.core.cognitive_brain import CognitiveBrain
from pestinha.core.emotion import EYE_SHAPES
from pestinha.core.media_classifier import MediaTracker, classify_media, comment_for_media
from pestinha.core.nervous_system import LIFBrain
from pestinha.core.pet_studio import ALL_ACCESSORIES
from pestinha.core.physics import Body
from pestinha.core.vision_context import build_vision_prompt, describe_local_scene, is_sensitive_window
from pestinha.mind.hide_ctl import HideBehindController
from pestinha.paths import Paths
from pestinha.settings_store import SettingsStore
from pestinha.store import read_json, write_json
from pestinha.ui.plus_hub import PlusHubDialog
from pestinha.world.arcade_slingshot import SlingshotGameWindow
from pestinha.world.speech_bubble import PetSpeechBubble

ROOT = Path(__file__).resolve().parent.parent


def _qapp():
    return QApplication.instance() or QApplication([])


def test_media_classifier_music_youtube_whatsapp_telegram_and_milestones():
    m_sp = classify_media(
        [{"process": "Spotify.exe", "peak": 0.42, "titles": ["Bohemian Rhapsody - Queen"]}],
        {"status": "Playing", "title": "Bohemian Rhapsody", "artist": "Queen", "app_id": "Spotify.exe"},
    )
    assert m_sp["kind"] == "music"
    assert m_sp["title"] == "Bohemian Rhapsody"
    assert m_sp["artist"] == "Queen"

    m_yt = classify_media(
        [{"process": "chrome.exe", "peak": 0.35, "titles": ["Como criar um compilador em Python - YouTube - Google Chrome"]}],
        {"status": "Playing", "title": "Como criar um compilador em Python", "artist": "Canal Dev", "app_id": "chrome.exe"},
    )
    assert m_yt["kind"] == "youtube_video"
    assert "compilador" in m_yt["title"].lower()

    m_yt_music = classify_media(
        [{"process": "chrome.exe", "peak": 0.33, "titles": ["Daft Punk - Instant Crush (Official Video) - YouTube"]}],
        None,
    )
    assert m_yt_music["kind"] == "music"
    assert m_yt_music["artist"] == "Daft Punk"

    m_wa_app = classify_media(
        [{"process": "WhatsApp.exe", "peak": 0.25, "titles": ["WhatsApp"]}],
        None,
    )
    assert m_wa_app["kind"] == "whatsapp_audio"

    m_wa_web = classify_media(
        [{"process": "msedge.exe", "peak": 0.22, "titles": ["(2) WhatsApp - Microsoft Edge"]}],
        None,
    )
    assert m_wa_web["kind"] == "whatsapp_audio"

    m_tg = classify_media(
        [{"process": "Telegram.exe", "peak": 0.28, "titles": ["Telegram"]}],
        None,
    )
    assert m_tg["kind"] == "telegram_audio"

    m_call = classify_media(
        [{"process": "Discord.exe", "peak": 0.31, "titles": ["Discord"]}],
        None,
    )
    assert m_call["kind"] == "voice_call"

    tracker = MediaTracker(comment_cooldown_s=5.0)
    ev0 = tracker.update([{"process": "WhatsApp.exe", "peak": 0.3, "titles": ["WhatsApp"]}], None, 100.0)
    assert ev0 is not None and ev0["kind"] == "whatsapp_audio" and ev0["bucket"] == "short"
    assert tracker.update([{"process": "WhatsApp.exe", "peak": 0.3, "titles": ["WhatsApp"]}], None, 108.0) is None
    ev1 = tracker.update([{"process": "WhatsApp.exe", "peak": 0.3, "titles": ["WhatsApp"]}], None, 116.0)
    assert ev1 is not None and ev1["bucket"] == "medium"
    ev2 = tracker.update([{"process": "WhatsApp.exe", "peak": 0.3, "titles": ["WhatsApp"]}], None, 147.0)
    assert ev2 is not None and ev2["bucket"] == "long"
    ev3 = tracker.update([{"process": "WhatsApp.exe", "peak": 0.3, "titles": ["WhatsApp"]}], None, 222.0)
    assert ev3 is not None and ev3["bucket"] == "podcast"

    for pid in BUILTIN_ART_IDS:
        c_mus = comment_for_media(m_sp, pid, pid.title(), plays=4)
        c_wa = comment_for_media(ev3, pid, pid.title())
        c_tg = comment_for_media({**m_tg, "bucket": "long"}, pid, pid.title())
        c_yt = comment_for_media(m_yt, pid, pid.title())
        assert all(isinstance(x, str) and len(x) >= 12 for x in (c_mus, c_wa, c_tg, c_yt))


def test_vision_context_privacy_blocklist_and_local_scenes():
    sensitive_cases = [
        ("1Password.exe", "1Password Vault"),
        ("chrome.exe", "Nubank - Internet Banking - Google Chrome"),
        ("msedge.exe", "Nova guia InPrivate - Microsoft Edge"),
        ("firefox.exe", "Navegação privativa — Mozilla Firefox"),
        ("chrome.exe", "Fazer login — digite sua senha e código 2FA"),
        ("code.exe", ".env - secrets - Visual Studio Code"),
        ("chrome.exe", "Pagamento via Pix - Checkout"),
    ]
    for proc, title in sensitive_cases:
        assert is_sensitive_window(proc, title) is True
        res = describe_local_scene(proc, title, 0.5, 0.2, 0.1, "BROWSING", "bryan")
        assert res["allowed"] is False and res["comment"] == ""

    ok_code = describe_local_scene("Code.exe", "app.py - Visual Studio Code", 0.18, 0.2, 0.05, "PROGRAMMING", "mimir")
    assert ok_code["allowed"] is True and ok_code["scene_kind"] == "codigo" and "Hmpf." in ok_code["comment"]

    ok_bright = describe_local_scene("notepad.exe", "Anotacoes.txt", 0.91, 0.1, 0.02, "OTHER", "luna")
    assert ok_bright["allowed"] is True and ok_bright["scene_kind"] == "claro"

    ok_delta = describe_local_scene("chrome.exe", "Wikipedia", 0.5, 0.2, 0.42, "BROWSING", "lula")
    assert ok_delta["allowed"] is True and ok_delta["scene_kind"] == "mudanca"

    prompt = build_vision_prompt("bryan", "Pet", "Code.exe", "main.py")
    assert "senhas" in prompt.lower()


def test_cursor_play_visual_and_strict_nudge_safety():
    nudges = []
    ctrl = CursorPlayController(nudge_fn=lambda dx, dy: nudges.append((dx, dy)) or True)
    body = Body(500.0, 900.0, 48.0, 44.0)
    body.grounded = True

    ev_zip = ctrl.tick(
        10.0, body, (560.0, 880.0), (1300.0, 0.0),
        cursor_poke_hz=0.0, emotion="observando",
        allow_visual=True, allow_real_nudge=True,
        idle_seconds=0.0, keyboard_active=False, fullscreen=False, gaming=False, asleep=False, blocked=False,
    )
    assert ev_zip is not None and ev_zip["kind"] == "zip_react"
    assert nudges == []

    body.grounded = True
    for kw in (
        {"allow_real_nudge": False, "idle_seconds": 3.0, "keyboard_active": False, "fullscreen": False, "gaming": False},
        {"allow_real_nudge": True, "idle_seconds": 0.4, "keyboard_active": False, "fullscreen": False, "gaming": False},
        {"allow_real_nudge": True, "idle_seconds": 3.0, "keyboard_active": True, "fullscreen": False, "gaming": False},
        {"allow_real_nudge": True, "idle_seconds": 3.0, "keyboard_active": False, "fullscreen": True, "gaming": False},
        {"allow_real_nudge": True, "idle_seconds": 3.0, "keyboard_active": False, "fullscreen": False, "gaming": True},
    ):
        ctrl._last_visual_t = 999.0
        ev = ctrl.tick(
            100.0, body, (540.0, 890.0), (0.0, 0.0),
            cursor_poke_hz=12.0, emotion="feliz",
            allow_visual=True, asleep=False, blocked=False, **kw,
        )
        assert ev is None
        assert nudges == []

    ctrl._last_visual_t = -100.0
    ev_nudge = ctrl.tick(
        200.0, body, (540.0, 890.0), (0.0, 0.0),
        cursor_poke_hz=12.0, emotion="feliz",
        allow_visual=True, allow_real_nudge=True,
        idle_seconds=2.5, keyboard_active=False, fullscreen=False, gaming=False, asleep=False, blocked=False,
    )
    assert ev_nudge is not None and ev_nudge["kind"] == "real_nudge"
    assert len(nudges) == 1

    body.grounded = True
    ev_vis = ctrl.tick(
        240.0, body, (620.0, 890.0), (0.0, 0.0),
        cursor_poke_hz=12.0, emotion="feliz",
        allow_visual=True, allow_real_nudge=False,
        idle_seconds=0.2, keyboard_active=False, fullscreen=False, gaming=False, asleep=False, blocked=False,
    )
    assert ev_vis is not None and ev_vis["kind"] == "visual_paw"
    assert len(nudges) == 1


def test_hide_behind_zorder_peek_and_popout():
    z_calls = []
    win_open = {"rect": (300.0, 120.0, 1200.0, 860.0)}

    ctrl = HideBehindController(
        get_window_fn=lambda _ex, _inf: {"hwnd": 777, "rect": win_open["rect"], "process": "notepad.exe"},
        valid_window_fn=lambda hwnd, _inf: win_open["rect"] if (hwnd == 777 and win_open["rect"] is not None) else None,
        behind_fn=lambda pet_h, tgt_h: z_calls.append(("behind", pet_h, tgt_h)) or True,
        topmost_fn=lambda pet_h: z_calls.append(("top", pet_h)) or True,
    )
    body = Body(1180.0, 500.0, 48.0, 44.0)
    body.grounded = True
    screen = (0.0, 0.0, 1920.0, 1032.0)

    ev_in = ctrl.tick(
        10.0, 100, body, (100.0, 100.0), screen, set(),
        emotion="assustado", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False,
    )
    assert ev_in is not None and ev_in["action"] == "entered"
    assert ctrl.hidden is True and ctrl.peek_side == "right"
    assert z_calls[-1] == ("behind", 100, 777)

    ev_pop = ctrl.tick(
        13.0, 100, body, (body.x + 10.0, body.y), screen, set(),
        emotion="assustado", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False,
    )
    assert ev_pop is not None and ev_pop["action"] == "exited"
    assert ctrl.hidden is False
    assert z_calls[-1] == ("top", 100)

    ev_man = ctrl.toggle_manual(20.0, 100, body, screen, set())
    assert ev_man is not None and ev_man["action"] == "entered" and ctrl.manual is True

    win_open["rect"] = None
    ev_closed = ctrl.tick(
        22.0, 100, body, (0.0, 0.0), screen, set(),
        emotion="triste", protest_stage=0, ninja_active=False, hide_motor_hz=0.0,
        allow_hide=True, asleep=False, blocked=False,
    )
    assert ev_closed is not None and ev_closed["action"] == "exited" and ctrl.hidden is False


def test_hd_art_all_five_pets_16_layers_memory_and_speed():
    _qapp()
    clear_cache()
    art_dir = Paths(root=ROOT).art
    assert (art_dir / "pets-hd.png").is_file()
    assert (art_dir / "presidente-hd.png").is_file()

    for pid in BUILTIN_ART_IDS:
        pm = load_pet_art(pid, QColor("#63e56f"), art_dir=art_dir, size=220)
        assert pm is not None and not pm.isNull()
        img = pm.toImage().convertToFormat(QImage.Format_RGBA8888)
        arr = np.frombuffer(img.constBits(), dtype=np.uint8).reshape((img.height(), img.bytesPerLine()))
        alpha = arr[:, 3::4]
        assert int(alpha.min()) == 0
        assert int(alpha.max()) >= 250

    assert resolve_art_id("jorge", (("gravata", QColor("#b3261e")),)) == ("jorge", {"gravata"})
    assert resolve_art_id("jorge", (("coroa", QColor("#ffd54f")),)) == ("bryan", set())
    assert resolve_art_id("lula", (("barba", QColor("#e8e9e6")), ("faixa", QColor("#188b4b")))) == ("lula", {"barba", "faixa"})
    assert resolve_art_id("custom-pet", ()) == ("bryan", set())

    assert len(ACESSORIOS) == 16
    assert set(ACESSORIOS) == set(ALL_ACCESSORIES)
    all_ap = aparencia_de({"acessorios": dict(COR_PADRAO_ACESSORIO)})
    canvas = QImage(220, 220, QImage.Format_ARGB32)
    t0 = time.perf_counter()
    for pid in BUILTIN_ART_IDS:
        canvas.fill(0)
        p = QPainter(canvas)
        p.translate(110, 110)
        draw_face(p, dict(EYE_SHAPES["feliz"]), (0.2, -0.1), 1.0, "feliz", aparencia=all_ap, pet_id=pid, hd_art=True, art_dir=art_dir)
        p.end()
    per_frame_ms = (time.perf_counter() - t0) * 1000.0 / len(BUILTIN_ART_IDS)
    assert per_frame_ms < 40.0
    assert cache_memory_bytes() < 4 * 1024 * 1024


def test_lif_v4_brain_and_cognitive_v4_unique_evolution_and_bak_recovery(tmp_path):
    brain = LIFBrain(seed=7)
    stats = brain.brain_stats()
    assert stats["neurons"] == 1340
    assert stats["pools"] == 77
    assert stats["synapses"] >= 120_000
    assert stats["plastic_pathways"] == 358

    brain.stimulate({"MEDIA_MUSIC": 1.0, "SCREEN_SCENE": 0.9, "CURSOR_PLAY": 0.85, "MEDIA_VOICE": 0.7})
    t0 = time.perf_counter()
    for _ in range(25):
        brain.step(33)
    assert (time.perf_counter() - t0) * 1000.0 / 25.0 < 12.0
    mot = brain.motor_activity()
    assert "HIDE_BEHIND" in mot and "CURSOR_POKE" in mot

    brain_file = tmp_path / "brain.json"
    brain.save(str(brain_file))
    assert brain_file.is_file()
    brain.save(str(brain_file))
    bak_file = brain_file.with_suffix(".json.bak")
    assert bak_file.is_file()

    brain_file.write_text("{corrupted json!!!", encoding="utf-8")
    recovered = read_json(brain_file, default={})
    assert recovered.get("learned_version") == 4

    legacy_v3 = {
        "version": 3,
        "seed": 7,
        "learned": {"HUMOR->WIT": 0.91},
    }
    legacy_path = tmp_path / "legacy_v3.json"
    write_json(legacy_path, legacy_v3)
    brain2 = LIFBrain(seed=7)
    brain2.load(str(legacy_path))
    assert brain2.brain_stats()["neurons"] == 1340

    cog = CognitiveBrain(tmp_path / "cognitive.json", pet_id="bryan")
    cog.observe_media("music", title="Evidências", artist="Chitãozinho & Xororó")
    cog.observe_media("music", title="Evidências", artist="Chitãozinho & Xororó")
    cog.observe_media("youtube_video", title="Python Deep Dive")
    cog.observe_media("whatsapp_audio", duration_s=62.0)
    cog.observe_media("telegram_audio", duration_s=50.0)
    cog.observe_screen_event("Programando em modo escuro")
    cog.observe_cursor_play()
    cog.observe_hide_behind("chrome")
    cog.extract_facts_from_text("mano esse trem ficou sinistro demais")
    cog.extract_facts_from_text("mano que sinistro")

    assert cog.favorite_tracks(1)[0]["plays"] == 2
    assert "sinistro" in cog.top_slang(8)
    assert len(cog.life_memories) >= 3

    evo = cog.periodic_evolve(brain, elapsed_min=10.0)
    assert evo["evolution_cycles"] == 1
    assert evo["dna"]

    cog2 = CognitiveBrain(tmp_path / "cognitive.json", pet_id="bryan")
    assert cog2.evolution_cycles == 1
    assert cog2.favorite_tracks(1)[0]["title"] == "Evidências"
    s = cog2.summary(brain)
    assert s["media_counts"]["music"] == 2
    assert s["media_counts"]["whatsapp"] == 1
    assert s["media_counts"]["telegram"] == 1


def test_paths_frozen_onefile_localappdata_and_legacy_migration(tmp_path, monkeypatch):
    meipass = tmp_path / "meipass"
    (meipass / "assets" / "art").mkdir(parents=True)
    (meipass / "pets").mkdir(parents=True)

    exe_dir = tmp_path / "dist_dir"
    legacy_mem = exe_dir / "memory" / "bryan"
    legacy_mem.mkdir(parents=True)
    write_json(legacy_mem / "brain.json", {"version": 4, "migrated": True})
    fake_exe = exe_dir / "PestinhaPlus_v3.0.0.exe"
    fake_exe.write_bytes(b"MZ")

    local_app = tmp_path / "LocalAppData"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))
    monkeypatch.setenv("LOCALAPPDATA", str(local_app))

    p = Paths()
    assert p.assets == meipass / "assets"
    assert p.art == meipass / "assets" / "art"
    assert p.pets == meipass / "pets"
    assert p.memory == local_app / "PestinhaPlus" / "memory"
    assert p.writable_pets == local_app / "PestinhaPlus" / "memory" / "custom_pets"
    assert read_json(p.memory / "bryan" / "brain.json", default={}).get("migrated") is True


def test_local_models_profiles_discovery_and_multimodal_chat():
    assert len(LOCAL_MODEL_PROFILES) >= 6
    assert any(p["vision"] for p in LOCAL_MODEL_PROFILES)

    class _FakeResp:
        def __init__(self, payload: dict):
            self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

        def read(self):
            return self._buf.read()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("urllib.request.urlopen", return_value=_FakeResp({"models": [{"name": "qwen2.5:1.5b"}, {"name": "moondream"}]})):
        d = discover_local_models("http://127.0.0.1:11434")
        assert d["ok"] is True
        assert "qwen2.5:1.5b" in d["models"]

    with patch("urllib.request.urlopen", return_value=_FakeResp({"data": [{"id": "llama-3.2-1b"}]})):
        d2 = discover_local_models("http://127.0.0.1:1234/v1")
        assert d2["ok"] is True and d2["models"] == ["llama-3.2-1b"]

    with patch("urllib.request.urlopen", side_effect=lambda *a, **kw: _FakeResp({"message": {"content": "Oi humano!"}})):
        b = benchmark_local_model({"mode": "ollama", "ollama_url": "http://127.0.0.1:11434", "ollama_model": "qwen2.5:0.5b"})
        assert b["ok"] is True and "Oi" in b["reply"]

        sess = PetChatSession({"mode": "ollama", "ollama_url": "http://127.0.0.1:11434", "ollama_model": "moondream"})
        txt, prov = sess.quick_reaction("sys", "Descreva a tela", image_b64="AAAA")
        assert prov == "ollama" and txt == "Oi humano!"


def test_app_v3_full_integration_bubble_slingshot_and_hub(tmp_path, monkeypatch):
    _qapp()
    paths = Paths(root=tmp_path)
    paths.pets.mkdir(parents=True, exist_ok=True)
    write_json(paths.definicao("bryan"), {"nome": "Pet", "seed": 7})
    store = SettingsStore(paths)
    pet_app = PestinhaApp(store, paths)
    try:
        pet_app.say("Olá mundo v3!", icon="🎵", duration=4.0)
        pet_app.set_hd_art(False)
        assert pet_app.pet.hd_art_enabled is False
        pet_app.set_hd_art(True)
        assert pet_app.pet.hd_art_enabled is True

        monkeypatch.setattr(
            pet_app.media_listener,
            "snapshot",
            lambda: {
                "sessions": [{"process": "Spotify.exe", "peak": 0.4, "titles": ["Numb - Linkin Park"]}],
                "gsmtc": {"status": "Playing", "title": "Numb", "artist": "Linkin Park", "app_id": "Spotify.exe"},
            },
        )
        mres = pet_app.comment_current_media(force=False)
        assert mres is not None and mres["event"]["kind"] == "music"
        assert pet_app.cognitive.favorite_tracks(1)[0]["title"] == "Numb"

        evo = pet_app.periodic_evolve()
        assert evo["evolution_cycles"] >= 1

        bubble = PetSpeechBubble()
        bubble.say("Teste balão", QColor("#63e56f"), icon="👀", duration=3.0)
        bubble.follow(500.0, 500.0, [(0.0, 0.0, 1920.0, 1080.0)], time.monotonic(), pet_visible=True, hidden_behind=False)
        assert bubble.isVisible()
        bubble.close()

        sling = SlingshotGameWindow(
            pet_app.pet.aparencia,
            pet_app.nome,
            pet_id="bryan",
            hd_art=True,
            art_dir=Paths(root=ROOT).art,
            screen_rect=(0.0, 0.0, 1280.0, 720.0),
        )
        sling.show()
        sling.close()

        hub = PlusHubDialog(pet_app, initial_tab=7)
        hub.refresh_all()
        assert hub.tabs.count() == 9
        assert "1.340" in hub.lbl_brain_v3.text()
        assert hasattr(hub, "chk_visao_ia")
        assert hasattr(hub, "chk_esconder_janelas")
        assert hasattr(hub, "cmb_local_profile")
        hub.close()
    finally:
        pet_app.quit()
        assert config.APP_VERSAO == "3.0.0"
