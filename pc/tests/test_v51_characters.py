from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from pestinha import config
from pestinha.body.desenho_rosto import (
    ACESSORIOS,
    COR_PADRAO_ACESSORIO,
    aparencia_de,
    draw_face,
)
from pestinha.body.pet_art import (
    BAKED_ACCESSORIES,
    BUILTIN_ART_IDS,
    EYE_OFFSETS,
    SIGNATURE_ACCESSORIES,
    STANDALONE_ART_FILES,
    load_pet_art,
    resolve_art_id,
)
from pestinha.core.ai_chat import PERSONA_PROMPTS, build_system_prompt, offline_reply
from pestinha.core.cognitive_brain import PET_DEFAULT_TRAITS, CognitiveBrain
from pestinha.core.comedy_engine import JOKES_BY_PET, tell_joke
from pestinha.core.emotion import EYE_SHAPES
from pestinha.core.media_classifier import comment_for_media
from pestinha.core.minigames import QUIZ_BANK
from pestinha.core.news_radar import comment_headline
from pestinha.core.pet_studio import (
    ALL_ACCESSORIES,
    BUILTIN_IDS,
    BUILTIN_SEEDS,
    DEFAULT_ACCESSORY_COLORS,
)
from pestinha.core.progression import UNLOCKABLE_ACCESSORIES, ProgressionState
from pestinha.core.self_identity import CANONICAL_IDENTITIES, AutonomousPreferenceEngine
from pestinha.core.vision_context import describe_local_scene
from pestinha.paths import Paths
from pestinha.services.voice_engine import (
    CHARACTER_VOICE_SIGNATURES,
    PetVoiceEngine,
    apply_emotion_dsp,
)
from pestinha.ui.plus_hub.styles import ACCESSORY_LABELS

PC_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PC_ROOT.parent
ANDROID_ROOT = REPO_ROOT / "android"
NEW_CHARACTERS = ("palacio", "lupy", "dokkie", "delphy", "luke")
NEW_ACCESSORIES = ("colar_pizza", "juba_neon", "coleira_goodboy", "chapeu_chef", "chifres_dragao")


_QT_APP = None


def _qapp():
    global _QT_APP
    _QT_APP = QApplication.instance() or QApplication([])
    return _QT_APP


def test_builtin_ten_characters_definitions_seeds_and_android_parity():
    assert len(BUILTIN_IDS) == 10
    assert len(BUILTIN_SEEDS) == 10
    assert tuple(BUILTIN_ART_IDS) == tuple(BUILTIN_IDS)
    paths = Paths(root=PC_ROOT)
    listed = config.list_pets(paths)
    seeds_seen: set[int] = set()
    for pid in BUILTIN_IDS:
        assert pid in listed
        pc_json = PC_ROOT / "pets" / f"{pid}.json"
        and_json = ANDROID_ROOT / "pets" / f"{pid}.json"
        assert pc_json.is_file()
        assert and_json.is_file()
        pc_data = json.loads(pc_json.read_text(encoding="utf-8"))
        and_data = json.loads(and_json.read_text(encoding="utf-8"))
        assert pc_data == and_data
        assert pc_data["nome"]
        assert isinstance(pc_data["seed"], int)
        assert pc_data["seed"] in BUILTIN_SEEDS
        assert pc_data["seed"] not in seeds_seen
        seeds_seen.add(pc_data["seed"])

    for pid in NEW_CHARACTERS:
        folder = PC_ROOT / "pets" / pid
        assert (folder / "recadinhos.txt").is_file()
        assert (folder / "cartazes.txt").is_file()
        assert (folder / "recadinhos_tristes.txt").is_file()
        notes = [ln.strip() for ln in (folder / "recadinhos.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(notes) >= 12


def test_hd_arts_exist_on_pc_and_android_and_render_all_18_emotions():
    _qapp()
    pc_art = Paths(root=PC_ROOT).art
    and_art = ANDROID_ROOT / "app" / "src" / "main" / "assets" / "art"
    for pid in NEW_CHARACTERS:
        fname = STANDALONE_ART_FILES[pid]
        pc_file = pc_art / fname
        and_file = and_art / fname
        assert pc_file.is_file()
        assert and_file.is_file()
        assert pc_file.read_bytes() == and_file.read_bytes()
        assert pid in EYE_OFFSETS
        assert pid in SIGNATURE_ACCESSORIES and len(SIGNATURE_ACCESSORIES[pid]) == 1
        sig = next(iter(SIGNATURE_ACCESSORIES[pid]))
        expected_baked = set(BAKED_ACCESSORIES.get(pid, {sig}))
        assert resolve_art_id(pid, ((sig, QColor("#ffffff")),)) == (pid, expected_baked)
        pm = load_pet_art(pid, QColor("#ffffff"), art_dir=pc_art, size=220)
        assert pm is not None and not pm.isNull()
        img = pm.toImage().convertToFormat(QImage.Format_RGBA8888)
        arr = np.frombuffer(img.constBits(), dtype=np.uint8).reshape((img.height(), img.bytesPerLine()))
        alpha = arr[:, 3::4]
        assert int(alpha[0, 0]) == 0
        assert int(alpha.max()) >= 250

        pet_def = config.load_pet(Paths(root=PC_ROOT), pid)
        ap = aparencia_de(pet_def.get("aparencia"))
        assert len(EYE_SHAPES) == 18
        for emotion in EYE_SHAPES:
            canvas = QImage(220, 220, QImage.Format_ARGB32)
            canvas.fill(0)
            painter = QPainter(canvas)
            painter.translate(110, 110)
            draw_face(
                painter,
                dict(EYE_SHAPES[emotion]),
                (0.2, -0.1),
                1.0,
                emotion,
                aparencia=ap,
                pet_id=pid,
                hd_art=True,
                art_dir=pc_art,
            )
            painter.end()
            bits = np.frombuffer(canvas.constBits(), dtype=np.uint8)
            assert int(bits.max()) > 0


def test_thirty_accessories_all_unlocked_and_vector_rendered():
    _qapp()
    assert len(ACESSORIOS) == 30
    assert set(ACESSORIOS) == set(ALL_ACCESSORIES)
    assert set(ACESSORIOS) == set(COR_PADRAO_ACESSORIO.keys())
    assert set(ACESSORIOS) == set(DEFAULT_ACCESSORY_COLORS.keys())
    assert set(ACESSORIOS) == set(ACCESSORY_LABELS.keys())
    prog = ProgressionState()
    for acc in NEW_ACCESSORIES:
        assert acc in UNLOCKABLE_ACCESSORIES
        assert prog.is_accessory_unlocked(acc) is True
        ap = aparencia_de({"acessorios": {acc: COR_PADRAO_ACESSORIO[acc]}})
        canvas = QImage(220, 220, QImage.Format_ARGB32)
        canvas.fill(0)
        painter = QPainter(canvas)
        painter.translate(110, 110)
        draw_face(painter, dict(EYE_SHAPES["feliz"]), (0.0, 0.0), 1.0, "feliz", aparencia=ap, pet_id="bryan", hd_art=False)
        painter.end()
        assert int(np.frombuffer(canvas.constBits(), dtype=np.uint8).max()) > 0


def test_canonical_self_identity_personas_jokes_and_voice_signatures():
    for pid in NEW_CHARACTERS:
        assert pid in CANONICAL_IDENTITIES
        assert pid in PERSONA_PROMPTS
        assert pid in PET_DEFAULT_TRAITS
        assert pid in JOKES_BY_PET
        assert pid in CHARACTER_VOICE_SIGNATURES
        assert len(JOKES_BY_PET[pid]) == 6

        ident = AutonomousPreferenceEngine(pet_id=pid, seed=49979687)
        summary = ident.prompt_summary()
        assert summary
        sys_prompt = build_system_prompt(pid, pid.title(), state={"emotion": "feliz"}, self_identity=ident)
        assert pid.title() in sys_prompt
        reply = offline_reply(pid, pid.title(), "oi!", state={"emotion": "feliz"})
        assert reply
        joke = tell_joke(pid, CognitiveBrain(pet_id=pid))
        assert joke["texto"]
        headline = comment_headline({"publisher": "Tech", "title": "Novidade legal"}, pet_id=pid, pet_name=pid.title())
        assert "Novidade legal" in headline
        media_msg = comment_for_media({"kind": "music", "title": "Synth Track", "artist": "DJ"}, pid, pid.title())
        assert "Synth Track" in media_msg
        scene = describe_local_scene("Code.exe", "main.py", 0.2, 0.2, 0.1, "PROGRAMMING", pid)
        assert scene["allowed"] is True and scene["comment"]

    pal = AutonomousPreferenceEngine(pet_id="palacio", seed=49979687)
    assert pal.get_affinity("signature", "pizza") >= 0.9
    assert pal.get_affinity("signature", "dnd") >= 0.85
    assert pal.get_affinity("signature", "pudim") <= -0.85
    assert pal.get_affinity("signature", "remedio") <= -0.85

    lup = AutonomousPreferenceEngine(pet_id="lupy", seed=67867967)
    assert lup.get_affinity("music", "synthwave") >= 0.9
    assert lup.get_affinity("signature", "producao_musical") >= 0.9

    dok = AutonomousPreferenceEngine(pet_id="dokkie", seed=73856093)
    assert dok.get_affinity("toys", "ball") >= 0.9
    assert dok.get_affinity("signature", "carinho") >= 0.9

    delp = AutonomousPreferenceEngine(pet_id="delphy", seed=86028121)
    assert delp.get_affinity("signature", "impressao_3d") >= 0.9
    assert delp.get_affinity("signature", "culinaria") >= 0.9

    luk = AutonomousPreferenceEngine(pet_id="luke", seed=98245153)
    assert luk.get_affinity("signature", "abracos") >= 0.9
    assert luk.get_affinity("signature", "amigos") >= 0.9

    luke_def = json.loads((PC_ROOT / "pets" / "luke.json").read_text(encoding="utf-8"))
    assert luke_def["aparencia"]["acessorios"].get("coleira_goodboy") == "#ff69b4"
    assert luke_def["aparencia"]["acessorios"].get("chifres_dragao") == "#d4eefc"
    assert "coleira_goodboy" in BAKED_ACCESSORIES["luke"]

    sample = (np.sin(np.linspace(0, 40.0, 4410, dtype=np.float32)) * 16000.0).astype(np.int16)
    p_pal, _ = apply_emotion_dsp(sample, 22050, emotion="observando", pet_id="palacio")
    p_dok, _ = apply_emotion_dsp(sample, 22050, emotion="observando", pet_id="dokkie")
    assert p_pal.size > p_dok.size

    ve = PetVoiceEngine(enabled=True, engine_preference="synth", pet_id="lupy")
    assert ve.speak("Solta o beat!", emotion="empolgado") is True
    assert len(QUIZ_BANK) >= 35
