import json
import urllib.error
from io import BytesIO
from unittest.mock import patch

import pytest

from pestinha.core.ai_chat import (
    PetChatSession,
    _friendly_ai_error,
    _is_embedding_model,
    _partition_local_models,
    benchmark_local_model,
    build_system_prompt,
    discover_local_models,
    offline_reply,
)
from pestinha.core.care_state import CareState
from pestinha.core.lan_sync import (
    LanSyncServer,
    encode_qr_matrix,
    pairing_uri,
    parse_pairing_input,
    pull_bundle_from_peer,
    send_bundle_to_peer,
)
from pestinha.core.pet_studio import (
    BUILTIN_SEEDS,
    build_pet_definition,
    delete_custom_pet,
    list_custom_pets,
    save_custom_pet,
    slugify_pet_id,
)
from pestinha.core.progression import ACHIEVEMENTS, ProgressionState, level_from_xp, xp_for_level
from pestinha.core.unified_backup import apply_brain_files_atomic, export_bundle, validate_bundle


def test_care_state_bounds_and_actions():
    c = CareState({"hunger": 0.9, "illness": 0.5, "temperature": -0.9})
    assert c.comfort_label() == "frio"
    assert "Lanchinho" in c.act("feed")
    assert c.hunger == pytest.approx(0.55)
    c.act("treat")
    c.act("warm")
    assert c.illness == pytest.approx(0.2)
    assert c.temperature > -0.9
    c.tick(3600)
    assert 0.0 <= c.hunger <= 1.0


def test_progression_xp_levels_achievements_and_unlockables(tmp_path):
    p = ProgressionState(tmp_path / "progression.json")
    assert p.level == 1
    assert xp_for_level(1) == 0
    assert level_from_xp(xp_for_level(5)) == 5
    assert len(ACHIEVEMENTS) == 34

    r1 = p.record_event("caress")
    assert any(a["id"] == "primeiro_carinho" for a in r1["new_achievements"])
    r2 = p.record_event("focus_done")
    assert any(a["id"] == "mestre_foco" for a in r2["new_achievements"])
    assert p.is_accessory_unlocked("fone_gamer")
    assert not p.is_accessory_unlocked("aura_neon")

    p.record_event("game_win")
    assert p.is_accessory_unlocked("oculos_escuros")
    p.award_xp(2500, "teste nível 5")
    assert p.level >= 5
    assert p.is_accessory_unlocked("coroa")
    assert p.is_accessory_unlocked("aura_neon")

    p.save()
    restored = ProgressionState(tmp_path / "progression.json")
    assert restored.xp == p.xp
    assert restored.unlocked == p.unlocked
    assert len(restored.journal) == len(p.journal)


def test_pet_studio_crud_and_seed_uniqueness(tmp_path):
    assert slugify_pet_id("Café com Leite!") == "cafe-com-leite"
    pid, data = build_pet_definition(
        nome="Fênix",
        descricao="Pet de fogo amigável",
        cores={"moldura": "#ff6600", "olho": "#ffee58"},
        acessorios=["coroa", "oculos", "invalido"],
        temperamento={"CURIOUS": 1.8, "PLAYFUL": 99},
        frases=["Olá fogo!", "Vamos jogar?"],
        cartazes=["FOGO NA GREVE"],
    )
    assert pid == "fenix"
    assert data["seed"] not in BUILTIN_SEEDS
    assert data["temperamento"]["PLAYFUL"] == 2.0
    assert set(data["aparencia"]["acessorios"].keys()) == {"coroa", "oculos"}

    save_custom_pet(tmp_path, pid, data)
    listed = list_custom_pets(tmp_path)
    assert pid in listed
    assert (tmp_path / pid / "recadinhos.txt").is_file()
    assert (tmp_path / pid / "cartazes.txt").is_file()
    assert delete_custom_pet(tmp_path, pid) is True
    assert delete_custom_pet(tmp_path, "bryan") is False
    assert pid not in list_custom_pets(tmp_path)


def test_unified_backup_v2_and_legacy_v1_compat(tmp_path):
    src = tmp_path / "mem_src"
    src.mkdir()
    (src / "nervous.json").write_text(json.dumps({"version": 1, "seed": 7}), encoding="utf-8")
    (src / "drives.json").write_text(json.dumps({"energy": 0.9}), encoding="utf-8")
    (src / "episodes.jsonl").write_text('{"acao":"bilhete"}\n', encoding="utf-8")

    bundle = export_bundle(
        pet_id="bryan",
        memory_dir=src,
        origin="pc",
        appearance={"moldura": "#112233", "acessorios": {"coroa": "#ffd54f"}},
        progression={"xp": 300, "level": 3},
        routine={"water": 5, "tasks": [{"title": "Estudar"}]},
        scope="full",
    )
    validated = validate_bundle(json.dumps(bundle), expected_pet_id="bryan", expected_seed=7)
    assert validated["routine"]["water"] == 5

    dest = tmp_path / "mem_dest"
    dest.mkdir()
    (dest / "custom-meme.png").write_bytes(b"PNG")
    apply_brain_files_atomic(dest, validated["brain_files"], merge=True)
    assert (dest / "custom-meme.png").is_file()
    assert json.loads((dest / "drives.json").read_text(encoding="utf-8"))["energy"] == 0.9

    v1 = {
        "format": "pestinha-android",
        "version": 1,
        "pet": "bryan",
        "files": {
            "nervous.json": json.dumps({"version": 1, "seed": 7}),
            "drives.json": json.dumps({"energy": 0.5}),
        },
    }
    v1_norm = validate_bundle(v1, expected_pet_id="bryan", expected_seed=7)
    assert v1_norm["format"] == "pestinha-plus"
    assert v1_norm["version"] == 2

    with pytest.raises(ValueError):
        validate_bundle({**bundle, "brain_files": {"../evil.json": "{}"}})


def test_ai_chat_offline_and_mocked_providers():
    prompt = build_system_prompt("mimir", "Mimir", {"emotion": "curioso", "energy": 0.75, "level": 3})
    assert "Mimir" in prompt and "curioso" in prompt

    off = offline_reply("lula", "Presidente", "Estou com fome", {"hunger": 0.8})
    assert "Companheiro" in off and "80%" in off

    class FakeResp(BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    gemini_payload = json.dumps({"candidates": [{"content": {"parts": [{"text": "Olá do Gemini!"}]}}]}).encode()
    sess = PetChatSession({"mode": "gemini", "gemini_api_key": "fake-key-for-unit-test"})
    with patch("urllib.request.urlopen", return_value=FakeResp(gemini_payload)):
        res = sess.send("bryan", "Bryan", "Oi!")
    assert res["provider"] == "gemini"
    assert res["reply"] == "Olá do Gemini!"

    ollama_payload = json.dumps({"message": {"content": "Olá do Ollama local!"}}).encode()
    sess.update_config({"mode": "ollama", "ollama_url": "http://127.0.0.1:11434", "ollama_model": "llama3.2"})
    with patch("urllib.request.urlopen", return_value=FakeResp(ollama_payload)):
        res2 = sess.send("mimir", "Mimir", "Qual a boa?")
    assert res2["provider"] == "ollama"
    assert "Ollama" in res2["reply"]

    with patch("urllib.request.urlopen", side_effect=OSError("sem rede")):
        res3 = sess.send("luna", "Luna", "Bora focar?")
    assert res3["provider"] == "offline"
    assert res3["fallback_reason"]


def test_ai_local_discovery_autostart_filtering_and_benchmark():
    assert _is_embedding_model("nomic-embed-text:latest") is True
    assert _is_embedding_model("bge-m3:latest") is True
    assert _is_embedding_model("qwen3:latest") is False

    chats, embeds = _partition_local_models([
        "nomic-embed-text:latest",
        "mannix/llama3.1-8b-abliterated:latest",
        "qwen3:latest",
    ])
    assert chats == ["qwen3:latest", "mannix/llama3.1-8b-abliterated:latest"]
    assert embeds == ["nomic-embed-text:latest"]

    class FakeResp(BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    tags_body = json.dumps({
        "models": [
            {"name": "nomic-embed-text:latest", "capabilities": ["embedding"]},
            {"name": "mannix/llama3.1-8b-abliterated:latest", "capabilities": ["completion"]},
            {"name": "qwen3:latest", "capabilities": ["completion", "thinking"]},
            {"name": "custom-vec:latest", "capabilities": ["embedding"]},
        ]
    }).encode("utf-8")

    refused = urllib.error.URLError(ConnectionRefusedError(10061, "Connection refused"))
    calls = {"n": 0}

    def fake_urlopen_autostart(req, timeout=2.5):
        calls["n"] += 1
        if calls["n"] == 1:
            raise refused
        return FakeResp(tags_body)

    with patch("pestinha.core.ai_chat.find_ollama_executable", return_value="C:/Ollama/ollama.exe"), \
         patch("pestinha.core.ai_chat.ensure_local_ollama_running", return_value=(True, "started")), \
         patch("urllib.request.urlopen", side_effect=fake_urlopen_autostart):
        disc = discover_local_models("http://127.0.0.1:11434")
    assert disc["ok"] is True
    assert disc["auto_started"] is True
    assert disc["models"] == ["qwen3:latest", "mannix/llama3.1-8b-abliterated:latest"]
    assert "nomic-embed-text:latest" in disc["embed_models"]
    assert "custom-vec:latest" in disc["embed_models"]

    with patch("pestinha.core.ai_chat.find_ollama_executable", return_value=None), \
         patch("urllib.request.urlopen", side_effect=refused):
        disc_fail = discover_local_models("http://127.0.0.1:11434")
    assert disc_fail["ok"] is False
    assert "WinError" not in disc_fail["error"]
    assert "Offline" in disc_fail["error"]

    b_off = benchmark_local_model({"mode": "off"})
    assert b_off["ok"] is True
    assert b_off["provider"] == "offline"
    assert "LIF v6" in b_off["resolved_model"]

    def fake_urlopen_bench(req, timeout=2.5):
        if req.full_url.endswith("/api/tags"):
            return FakeResp(tags_body)
        payload = json.loads(req.data.decode("utf-8"))
        assert payload["model"] == "qwen3:latest"
        assert payload.get("think") is False
        return FakeResp(json.dumps({"message": {"content": "<think>ok</think>Oi humano!"}}).encode("utf-8"))

    with patch("urllib.request.urlopen", side_effect=fake_urlopen_bench):
        b_ol = benchmark_local_model({
            "mode": "ollama",
            "ollama_url": "http://127.0.0.1:11434",
            "ollama_model": "qwen2.5:1.5b",
        })
    assert b_ol["ok"] is True
    assert b_ol["resolved_model"] == "qwen3:latest"
    assert b_ol["reply"] == "Oi humano!"

    only_embed = json.dumps({"models": [{"name": "nomic-embed-text:latest", "capabilities": ["embedding"]}]}).encode("utf-8")
    with patch("urllib.request.urlopen", return_value=FakeResp(only_embed)):
        b_emb = benchmark_local_model({
            "mode": "ollama",
            "ollama_url": "http://127.0.0.1:11434",
            "ollama_model": "nomic-embed-text:latest",
        })
    assert b_emb["ok"] is False
    assert "embedding" in b_emb["error"].lower()

    err_msg = _friendly_ai_error(refused, url="http://127.0.0.1:11434", ollama_installed=True)
    assert "ollama serve" in err_msg and "WinError" not in err_msg


def test_lan_sync_teleport_and_sync_and_qr(tmp_path):
    received = []
    srv = LanSyncServer(
        device_name="Pestinha+ Test",
        mode="teleport",
        role="receive",
        on_receive=lambda bundle, mode: received.append((bundle, mode)),
        bind_host="127.0.0.1",
        timeout_seconds=60,
        pin="246810",
    )
    info = srv.start()
    try:
        uri = pairing_uri("127.0.0.1", info["port"], info["pin"], "teleport", "receive")
        parsed = parse_pairing_input(uri)
        assert parsed["port"] == info["port"] and parsed["pin"] == "246810"

        mat = encode_qr_matrix(uri)
        assert len(mat) in (21, 25, 29, 33, 37, 41)
        assert len(mat) == len(mat[0])
        assert mat[0][0] is True and mat[6][6] is True

        mem = tmp_path / "m"
        mem.mkdir()
        (mem / "nervous.json").write_text(json.dumps({"version": 1, "seed": 7}), encoding="utf-8")
        (mem / "drives.json").write_text(json.dumps({"energy": 0.88}), encoding="utf-8")
        bundle = export_bundle("bryan", mem, origin="pc")

        with pytest.raises(urllib.error.HTTPError) as exc:
            send_bundle_to_peer("127.0.0.1", info["port"], "000000", bundle, mode="teleport")
        assert exc.value.code == 403

        resp = send_bundle_to_peer("127.0.0.1", info["port"], "246810", bundle, mode="teleport")
        assert resp["ok"] is True
        assert len(received) == 1
        assert received[0][0]["pet_id"] == "bryan"
        assert received[0][1] == "teleport"
    finally:
        srv.stop()

    srv_send = LanSyncServer(
        device_name="Sender",
        mode="sync",
        role="send",
        bundle_provider=lambda: bundle,
        bind_host="127.0.0.1",
        timeout_seconds=60,
        pin="135790",
    )
    info2 = srv_send.start()
    try:
        pulled = pull_bundle_from_peer("127.0.0.1", info2["port"], "135790")
        assert pulled["ok"] is True
        assert pulled["mode"] == "sync"
        assert pulled["bundle"]["pet_id"] == "bryan"
    finally:
        srv_send.stop()
