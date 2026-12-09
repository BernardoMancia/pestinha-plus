from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

from ..paths import pet_id_valido
from ..store import _sem_nan
from .pet_studio import BUILTIN_IDS, build_pet_definition

_APPLY_LOCKS_GUARD = threading.Lock()
_APPLY_LOCKS: dict[str, threading.RLock] = {}


def _dir_lock(dest_dir: Path) -> threading.RLock:
    key = str(dest_dir.resolve())
    with _APPLY_LOCKS_GUARD:
        lk = _APPLY_LOCKS.get(key)
        if lk is None:
            lk = threading.RLock()
            _APPLY_LOCKS[key] = lk
        return lk

BRAIN_FILES = (
    "nervous.json",
    "drives.json",
    "conditioning.json",
    "protest.json",
    "sad_protest.json",
    "preferences.json",
    "episodes.jsonl",
    "castigo.json",
    "android.json",
    "snapshot.json",
    "progression.json",
    "appearance.json",
    "care.json",
    "cognitive_v3.json",
    "inventory.json",
    "shop.json",
    "daily_reports.json",
    "self_identity.json",
    "meme_state.json",
    "self_modules_index.json",
)

FORMAT_V2 = "pestinha-plus"
VERSION_V2 = 2
FORMAT_LEGACY = "pestinha-android"
MAX_BUNDLE_BYTES = 12 * 1024 * 1024
MAX_SINGLE_FILE_BYTES = 4 * 1024 * 1024


def _read_text_safe(path: Path) -> str | None:
    if not path.is_file():
        return None
    if path.stat().st_size > MAX_SINGLE_FILE_BYTES:
        raise ValueError(f"Arquivo excede o limite de 4 MB: {path.name}")
    return path.read_text(encoding="utf-8")


def recover_interrupted_atomic_apply(base_dir: Path) -> list[str]:
    base_dir = Path(base_dir)
    recovered: list[str] = []
    if not base_dir.is_dir():
        return recovered
    for entry in sorted(base_dir.iterdir()):
        if not entry.is_dir():
            continue
        name = entry.name
        if name.startswith(".stage-"):
            shutil.rmtree(entry, ignore_errors=True)
        elif name.startswith(".prev-"):
            rest = name[len(".prev-"):]
            parts = rest.rsplit("-", 1)
            target_name = parts[0] if len(parts) == 2 else ""
            if target_name and pet_id_valido(target_name):
                target = base_dir / target_name
                if not target.exists():
                    try:
                        entry.rename(target)
                        recovered.append(target_name)
                    except OSError:
                        pass
                else:
                    shutil.rmtree(entry, ignore_errors=True)
    return recovered


def export_bundle(
    pet_id: str,
    memory_dir: Path,
    origin: str = "pc",
    pet_definition: dict | None = None,
    appearance: dict | None = None,
    progression: dict | None = None,
    care: dict | None = None,
    routine: dict | None = None,
    custom_pets: dict[str, dict] | None = None,
    scope: str = "pet",
    custom_name: str = "",
) -> dict:
    if not pet_id_valido(pet_id):
        raise ValueError(f"ID de pet inválido: {pet_id!r}")
    memory_dir = Path(memory_dir)
    brain_files: dict[str, str] = {}
    if memory_dir.is_dir():
        for fname in BRAIN_FILES:
            text = _read_text_safe(memory_dir / fname)
            if text is not None:
                brain_files[fname] = text

    return {
        "format": FORMAT_V2,
        "version": VERSION_V2,
        "origin": str(origin or "pc"),
        "exported_at": int(time.time() * 1000),
        "scope": "full" if scope == "full" else "pet",
        "pet_id": pet_id,
        "custom_name": str(custom_name or "").strip()[:32],
        "pet_definition": pet_definition if isinstance(pet_definition, dict) else {},
        "brain_files": brain_files,
        "appearance": appearance if isinstance(appearance, dict) else {},
        "progression": progression if isinstance(progression, dict) else {},
        "care": care if isinstance(care, dict) else {},
        "routine": routine if isinstance(routine, dict) else {},
        "custom_pets": custom_pets if isinstance(custom_pets, dict) else {},
    }


def _validate_file_map(files: dict, expected_seed: int | None = None) -> dict[str, str]:
    if not isinstance(files, dict):
        raise ValueError("Mapa de arquivos inválido no backup.")
    allowed = set(BRAIN_FILES)
    cleaned: dict[str, str] = {}
    total_bytes = 0
    for key, val in files.items():
        if key not in allowed:
            raise ValueError(f"Entrada não permitida no backup: {key!r}")
        if not isinstance(val, str):
            raise ValueError(f"Conteúdo inválido em {key!r}")
        size = len(val.encode("utf-8"))
        if size > MAX_SINGLE_FILE_BYTES:
            raise ValueError(f"Arquivo excede o limite de 4 MB no backup: {key!r}")
        total_bytes += size
        if total_bytes > MAX_BUNDLE_BYTES:
            raise ValueError("Pacote excede o limite máximo de 12 MB.")
        if key.endswith(".json"):
            parsed = json.loads(val, parse_constant=_sem_nan)
            if not isinstance(parsed, dict):
                raise ValueError(f"Objeto JSON esperado em {key!r}")
        elif key.endswith(".jsonl"):
            for line in val.splitlines():
                if line.strip():
                    json.loads(line, parse_constant=_sem_nan)
        cleaned[key] = val

    if "nervous.json" in cleaned and expected_seed is not None:
        neural = json.loads(cleaned["nervous.json"], parse_constant=_sem_nan)
        seed = neural.get("seed")
        if seed is not None and int(seed) != int(expected_seed):
            raise ValueError(f"Semente da rede incompatível (esperada {expected_seed}, recebida {seed}).")
    return cleaned


def _sanitize_custom_pet(cid: str, cdef: dict) -> tuple[str, dict] | None:
    if not pet_id_valido(cid) or cid in BUILTIN_IDS or not isinstance(cdef, dict):
        return None
    nome = str(cdef.get("nome") or "").strip()
    if not nome:
        return None
    ap = cdef.get("aparencia") if isinstance(cdef.get("aparencia"), dict) else {}
    raw_seed = cdef.get("seed")
    seed_val = raw_seed if isinstance(raw_seed, int) and not isinstance(raw_seed, bool) and raw_seed > 0 else None
    frases = cdef.get("frases") if isinstance(cdef.get("frases"), list) else []
    cartazes = cdef.get("cartazes") if isinstance(cdef.get("cartazes"), list) else []
    try:
        san_id, san_def = build_pet_definition(
            nome=nome,
            pet_id=cid,
            descricao=str(cdef.get("descricao") or ""),
            cores=ap,
            acessorios=ap.get("acessorios"),
            temperamento=cdef.get("temperamento") if isinstance(cdef.get("temperamento"), dict) else None,
            frases=[str(x) for x in frases if isinstance(x, str)],
            cartazes=[str(x) for x in cartazes if isinstance(x, str)],
            reacao_notebook=str(cdef.get("reacao_notebook") or "bravo"),
            seed=seed_val,
        )
        return san_id, san_def
    except Exception:
        return None


def validate_bundle(raw: dict | str, expected_pet_id: str | None = None, expected_seed: int | None = None) -> dict:
    if isinstance(raw, str):
        if len(raw.encode("utf-8")) > MAX_BUNDLE_BYTES:
            raise ValueError("Arquivo de backup maior que o limite de 12 MB.")
        data = json.loads(raw, parse_constant=_sem_nan)
    elif isinstance(raw, dict):
        serialized = json.dumps(raw, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(serialized) > MAX_BUNDLE_BYTES:
            raise ValueError("Pacote de backup maior que o limite de 12 MB.")
        data = raw
    else:
        raise ValueError("Formato de backup inválido.")

    if not isinstance(data, dict):
        raise ValueError("Formato de backup inválido.")

    fmt = data.get("format")
    ver = data.get("version")

    if fmt == FORMAT_LEGACY and ver == 1:
        pet_id = str(data.get("pet", ""))
        if not pet_id_valido(pet_id):
            raise ValueError("ID de personagem inválido no backup v1.")
        if expected_pet_id and pet_id != expected_pet_id:
            raise ValueError(f"Backup é do pet '{pet_id}', mas o destino é '{expected_pet_id}'.")
        files = _validate_file_map(data.get("files", {}), expected_seed=expected_seed)
        if "nervous.json" not in files or "drives.json" not in files:
            raise ValueError("Backup v1 incompleto (nervous.json ou drives.json ausente).")
        return {
            "format": FORMAT_V2,
            "version": VERSION_V2,
            "origin": "android-v1",
            "exported_at": int(data.get("exported_at", 0) or 0),
            "scope": "pet",
            "pet_id": pet_id,
            "pet_definition": {},
            "brain_files": files,
            "appearance": {},
            "progression": {},
            "care": {},
            "routine": {},
            "custom_pets": {},
        }

    if fmt != FORMAT_V2 or ver != VERSION_V2:
        raise ValueError(f"Formato ou versão de backup não suportado: {fmt!r} v{ver!r}")

    pet_id = str(data.get("pet_id", ""))
    if not pet_id_valido(pet_id):
        raise ValueError(f"ID de personagem inválido no backup: {pet_id!r}")
    if expected_pet_id and pet_id != expected_pet_id:
        raise ValueError(f"Backup pertence ao pet '{pet_id}', não a '{expected_pet_id}'.")

    files = _validate_file_map(data.get("brain_files", {}), expected_seed=expected_seed)

    custom_pets = {}
    raw_custom = data.get("custom_pets", {})
    if isinstance(raw_custom, dict):
        for cid, cdef in raw_custom.items():
            san = _sanitize_custom_pet(str(cid), cdef)
            if san is not None:
                custom_pets[san[0]] = san[1]

    try:
        exp_ts = int(data.get("exported_at", 0) or 0)
    except (TypeError, ValueError):
        exp_ts = 0

    return {
        "format": FORMAT_V2,
        "version": VERSION_V2,
        "origin": str(data.get("origin", "unknown")),
        "exported_at": exp_ts,
        "scope": "full" if data.get("scope") == "full" else "pet",
        "pet_id": pet_id,
        "custom_name": str(data.get("custom_name") or "").strip()[:32],
        "pet_definition": data.get("pet_definition") if isinstance(data.get("pet_definition"), dict) else {},
        "brain_files": files,
        "appearance": data.get("appearance") if isinstance(data.get("appearance"), dict) else {},
        "progression": data.get("progression") if isinstance(data.get("progression"), dict) else {},
        "care": data.get("care") if isinstance(data.get("care"), dict) else {},
        "routine": data.get("routine") if isinstance(data.get("routine"), dict) else {},
        "custom_pets": custom_pets,
    }


def _merge_progression_dicts(a: dict, b: dict) -> dict:
    from .progression import ProgressionState
    pa = ProgressionState(raw=a if isinstance(a, dict) else {})
    pb = ProgressionState(raw=b if isinstance(b, dict) else {})
    merged = ProgressionState(raw=pa.to_dict())
    merged.xp = max(pa.xp, pb.xp)
    for k, v in pb.stats.items():
        merged.stats[k] = max(int(merged.stats.get(k, 0)), int(v))
    for k, ts in pb.unlocked.items():
        if k not in merged.unlocked:
            merged.unlocked[k] = ts
        else:
            merged.unlocked[k] = min(merged.unlocked[k], ts)
    seen = {(j.get("ts"), j.get("kind"), j.get("title")) for j in merged.journal}
    for j in pb.journal:
        sig = (j.get("ts"), j.get("kind"), j.get("title"))
        if sig not in seen:
            seen.add(sig)
            merged.journal.append(dict(j))
    merged.journal.sort(key=lambda item: float(item.get("ts", 0.0)))
    merged.journal = merged.journal[-120:]
    if pb.daily_date >= merged.daily_date and pb.daily_missions:
        if pb.daily_date > merged.daily_date:
            merged.daily_date = pb.daily_date
            merged.daily_missions = list(pb.daily_missions)
        else:
            by_id = {m["id"]: dict(m) for m in merged.daily_missions}
            for m in pb.daily_missions:
                mid = m.get("id")
                if mid in by_id:
                    by_id[mid]["progress"] = max(by_id[mid]["progress"], int(m.get("progress", 0)))
                    by_id[mid]["done"] = bool(by_id[mid]["done"] or m.get("done", False))
            merged.daily_missions = list(by_id.values())
    return merged.to_dict()


def _merge_cognitive_dicts(a: dict, b: dict, pet_id: str) -> dict:
    from .cognitive_brain import CognitiveBrain
    ca = CognitiveBrain(raw=a if isinstance(a, dict) else {}, pet_id=pet_id)
    cb = CognitiveBrain(raw=b if isinstance(b, dict) else {}, pet_id=pet_id)
    out = CognitiveBrain(raw=ca.to_dict(), pet_id=pet_id)
    for k in out.traits:
        out.traits[k] = round((ca.traits[k] + cb.traits[k]) * 0.5, 2)
    for k in out.habit_scores:
        out.habit_scores[k] = round(max(ca.habit_scores[k], cb.habit_scores[k]), 2)
    for slot, cats in list(cb.routine_grid.items())[:24]:
        dst = out.routine_grid.setdefault(slot, {})
        for cat, cnt in list(cats.items())[:16]:
            dst[cat] = max(int(dst.get(cat, 0)), int(cnt))
    for k, rec in cb.bandit.items():
        if k not in out.bandit or rec.get("n", 0) > out.bandit[k].get("n", 0):
            out.bandit[k] = dict(rec)
    for k, tr in list(cb.tricks.items())[:40]:
        if k not in out.tricks:
            if len(out.tricks) < 40:
                out.tricks[k] = dict(tr)
        else:
            out.tricks[k]["uses"] = max(int(out.tricks[k].get("uses", 0)), int(tr.get("uses", 0)))
    for k, v in list(cb.owner_facts.items())[:40]:
        if len(out.owner_facts) < 40:
            out.owner_facts.setdefault(k, v)
    out.sleep_consolidations = max(ca.sleep_consolidations, cb.sleep_consolidations)
    out.evolution_cycles = max(ca.evolution_cycles, cb.evolution_cycles)
    out.age_minutes = max(ca.age_minutes, cb.age_minutes)
    out.cognitive_xp = max(ca.cognitive_xp, cb.cognitive_xp)
    for w, cnt in cb.learned_slang.items():
        out.learned_slang[w] = max(int(out.learned_slang.get(w, 0)), int(cnt))
    if len(out.learned_slang) > 80:
        top_slang = sorted(out.learned_slang.items(), key=lambda kv: kv[1], reverse=True)[:80]
        out.learned_slang = dict(top_slang)
    tracks = out.media_memory.setdefault("tracks", {})
    for tk, tv in (cb.media_memory.get("tracks") or {}).items():
        if tk not in tracks:
            tracks[tk] = dict(tv)
        else:
            tracks[tk]["plays"] = max(int(tracks[tk].get("plays", 0)), int(tv.get("plays", 0)))
            tracks[tk]["last_at"] = max(float(tracks[tk].get("last_at", 0.0)), float(tv.get("last_at", 0.0)))
    if len(tracks) > 60:
        top_tracks = sorted(tracks.items(), key=lambda kv: (kv[1].get("plays", 0), kv[1].get("last_at", 0.0)), reverse=True)[:60]
        out.media_memory["tracks"] = dict(top_tracks)
    vids = out.media_memory.setdefault("videos", {})
    for vk, vc in (cb.media_memory.get("videos") or {}).items():
        vids[vk] = max(int(vids.get(vk, 0)), int(vc))
    if len(vids) > 60:
        out.media_memory["videos"] = dict(sorted(vids.items(), key=lambda kv: kv[1], reverse=True)[:60])
    for num_key in ("whatsapp_audios", "telegram_audios", "total_music_plays"):
        out.media_memory[num_key] = max(
            int(ca.media_memory.get(num_key, 0)),
            int(cb.media_memory.get(num_key, 0)),
        )
    if hasattr(out, "transition_matrix") and hasattr(cb, "transition_matrix"):
        for src, dsts in list(cb.transition_matrix.items())[:24]:
            row = out.transition_matrix.setdefault(src, {})
            for dst, cnt in list(dsts.items())[:24]:
                row[dst] = max(int(row.get(dst, 0)), int(cnt))
    if hasattr(out, "concept_graph") and hasattr(cb, "concept_graph"):
        for nk, ninfo in cb.concept_graph.items():
            if not isinstance(ninfo, dict):
                continue
            dst = out.concept_graph.get(nk)
            if not isinstance(dst, dict):
                out.concept_graph[nk] = {
                    "w": round(float(ninfo.get("w", 0.0)), 3),
                    "last": float(ninfo.get("last", 0.0)),
                    "edges": dict(ninfo.get("edges") or {}),
                }
            else:
                dst["w"] = round(max(float(dst.get("w", 0.0)), float(ninfo.get("w", 0.0))), 3)
                dst["last"] = max(float(dst.get("last", 0.0)), float(ninfo.get("last", 0.0)))
                de = dst.setdefault("edges", {})
                for ek, ev in (ninfo.get("edges") or {}).items():
                    de[ek] = round(max(float(de.get(ek, 0.0)), float(ev)), 3)
        if len(out.concept_graph) > 80:
            ranked = sorted(out.concept_graph.items(), key=lambda kv: -float((kv[1] or {}).get("w", 0.0)))[:80]
            keep = {k for k, _ in ranked}
            out.concept_graph = {
                k: {
                    "w": v["w"],
                    "last": v["last"],
                    "edges": {ek: ev for ek, ev in (v.get("edges") or {}).items() if ek in keep},
                }
                for k, v in ranked
            }
        out.semantic_hierarchy.rebuild(out.concept_graph)
    if hasattr(out, "poll_history") and hasattr(cb, "poll_history"):
        seen_p = {(p.get("t"), p.get("kind"), p.get("choice")) for p in out.poll_history}
        for p in cb.poll_history:
            sig = (p.get("t"), p.get("kind"), p.get("choice"))
            if sig not in seen_p:
                seen_p.add(sig)
                out.poll_history.append(dict(p))
        out.poll_history.sort(key=lambda r: float(r.get("t", 0.0)))
        out.poll_history = out.poll_history[-60:]
    if hasattr(out, "working_memory") and hasattr(cb, "working_memory"):
        for item in cb.working_memory.slots:
            out.working_memory.push(
                item.get("kind", "ctx"),
                item.get("key", ""),
                item.get("summary", ""),
                salience=float(item.get("salience", 0.5)),
                now=float(item.get("ts", 0.0)),
            )
    if hasattr(out, "goal_stack") and hasattr(cb, "goal_stack"):
        out.goal_stack.total_completed = max(out.goal_stack.total_completed, cb.goal_stack.total_completed)
        seen_c = {(g.get("id"), g.get("completed_at")) for g in out.goal_stack.completed}
        for g in cb.goal_stack.completed:
            sig = (g.get("id"), g.get("completed_at"))
            if sig not in seen_c:
                seen_c.add(sig)
                out.goal_stack.completed.append(dict(g))
        out.goal_stack.completed.sort(key=lambda r: float(r.get("completed_at", 0.0)))
        out.goal_stack.completed = out.goal_stack.completed[-out.goal_stack.MAX_COMPLETED:]
        by_id = {g["id"]: g for g in out.goal_stack.active}
        for g in cb.goal_stack.active:
            gid = g.get("id")
            if gid in by_id:
                by_id[gid]["progress"] = max(float(by_id[gid].get("progress", 0.0)), float(g.get("progress", 0.0)))
            elif len(out.goal_stack.active) < out.goal_stack.MAX_ACTIVE:
                out.goal_stack.active.append(dict(g))
    if hasattr(out, "owner_model") and hasattr(cb, "owner_model"):
        if cb.owner_model.updated_at > out.owner_model.updated_at:
            out.owner_model.from_dict(cb.owner_model.to_dict())
        for k, cnt in cb.owner_model.state_counts.items():
            out.owner_model.state_counts[k] = max(int(out.owner_model.state_counts.get(k, 0)), int(cnt))
    if hasattr(out, "metacognition") and hasattr(cb, "metacognition"):
        if cb.metacognition.updated_at > out.metacognition.updated_at:
            out.metacognition.from_dict(cb.metacognition.to_dict())
        out.metacognition.insight_count = max(out.metacognition.insight_count, cb.metacognition.insight_count)
    if hasattr(out, "dream_engine") and hasattr(cb, "dream_engine"):
        out.dream_engine.total_dreams = max(out.dream_engine.total_dreams, cb.dream_engine.total_dreams)
        seen_d = {(d.get("title"), d.get("ts")) for d in out.dream_engine.dreams}
        for d in cb.dream_engine.dreams:
            sig = (d.get("title"), d.get("ts"))
            if sig not in seen_d:
                seen_d.add(sig)
                out.dream_engine.dreams.append(dict(d))
        out.dream_engine.dreams.sort(key=lambda r: float(r.get("ts", 0.0)))
        out.dream_engine.dreams = out.dream_engine.dreams[-out.dream_engine.MAX_DREAMS:]
    seen_mem = {m.get("text") for m in out.life_memories}
    for m in cb.life_memories:
        if m.get("text") and m["text"] not in seen_mem:
            seen_mem.add(m["text"])
            out.life_memories.append(dict(m))
    out.life_memories.sort(key=lambda item: float(item.get("t", 0.0)))
    out.life_memories = out.life_memories[-120:]
    return out.to_dict()


def merge_unified_bundles(local_bundle: dict, remote_bundle: dict) -> dict:
    loc = validate_bundle(local_bundle)
    rem = validate_bundle(remote_bundle)
    if loc["pet_id"] != rem["pet_id"]:
        primary = rem if rem["exported_at"] >= loc["exported_at"] else loc
        secondary = loc if primary is rem else rem
        merged_custom = {**secondary.get("custom_pets", {}), **primary.get("custom_pets", {})}
        out = dict(primary)
        out["custom_pets"] = merged_custom
        out["exported_at"] = int(time.time() * 1000)
        return out

    newer = rem if rem["exported_at"] >= loc["exported_at"] else loc
    older = loc if newer is rem else rem
    pet_id = newer["pet_id"]

    files = dict(older.get("brain_files") or {})
    files.update(newer.get("brain_files") or {})

    prog_a = loc.get("progression") or (json.loads(loc["brain_files"]["progression.json"]) if "progression.json" in loc.get("brain_files", {}) else {})
    prog_b = rem.get("progression") or (json.loads(rem["brain_files"]["progression.json"]) if "progression.json" in rem.get("brain_files", {}) else {})
    merged_prog = _merge_progression_dicts(prog_a, prog_b)
    files["progression.json"] = json.dumps(merged_prog, ensure_ascii=False, allow_nan=False)

    cog_a = json.loads(loc["brain_files"]["cognitive_v3.json"]) if "cognitive_v3.json" in loc.get("brain_files", {}) else {}
    cog_b = json.loads(rem["brain_files"]["cognitive_v3.json"]) if "cognitive_v3.json" in rem.get("brain_files", {}) else {}
    merged_cog = _merge_cognitive_dicts(cog_a, cog_b, pet_id)
    files["cognitive_v3.json"] = json.dumps(merged_cog, ensure_ascii=False, allow_nan=False)

    if "inventory.json" in loc.get("brain_files", {}) or "inventory.json" in rem.get("brain_files", {}):
        from .inventory import merge_inventory_dicts
        inv_a = json.loads(loc["brain_files"]["inventory.json"]) if "inventory.json" in loc.get("brain_files", {}) else {}
        inv_b = json.loads(rem["brain_files"]["inventory.json"]) if "inventory.json" in rem.get("brain_files", {}) else {}
        files["inventory.json"] = json.dumps(merge_inventory_dicts(inv_a, inv_b), ensure_ascii=False, allow_nan=False)

    if "shop.json" in loc.get("brain_files", {}) or "shop.json" in rem.get("brain_files", {}):
        from .shop import merge_shop_dicts
        sh_a = json.loads(loc["brain_files"]["shop.json"]) if "shop.json" in loc.get("brain_files", {}) else {}
        sh_b = json.loads(rem["brain_files"]["shop.json"]) if "shop.json" in rem.get("brain_files", {}) else {}
        files["shop.json"] = json.dumps(merge_shop_dicts(sh_a, sh_b), ensure_ascii=False, allow_nan=False)

    if "daily_reports.json" in loc.get("brain_files", {}) or "daily_reports.json" in rem.get("brain_files", {}):
        dr_a = json.loads(loc["brain_files"]["daily_reports.json"]) if "daily_reports.json" in loc.get("brain_files", {}) else {}
        dr_b = json.loads(rem["brain_files"]["daily_reports.json"]) if "daily_reports.json" in rem.get("brain_files", {}) else {}
        by_date: dict[str, dict] = {}
        for row in (dr_a.get("reports") or []) + (dr_b.get("reports") or []):
            if isinstance(row, dict) and row.get("date"):
                day = str(row["date"])
                prev = by_date.get(day)
                if prev is None or float(row.get("created_at", 0.0)) >= float(prev.get("created_at", 0.0)):
                    by_date[day] = dict(row)
        merged_dr = {"version": 1, "reports": [by_date[d] for d in sorted(by_date.keys())[-30:]]}
        files["daily_reports.json"] = json.dumps(merged_dr, ensure_ascii=False, allow_nan=False)

    merged_custom = {**older.get("custom_pets", {}), **newer.get("custom_pets", {})}
    merged_routine = dict(older.get("routine") or {})
    for rk, rv in (newer.get("routine") or {}).items():
        if rk == "water_today":
            merged_routine[rk] = max(int(merged_routine.get(rk, 0) or 0), int(rv or 0))
        elif rk == "arcade_records" and isinstance(rv, dict):
            ar = dict(merged_routine.get(rk) or {}) if isinstance(merged_routine.get(rk), dict) else {}
            for ak, av in rv.items():
                ar[ak] = max(int(ar.get(ak, 0) or 0), int(av or 0))
            merged_routine[rk] = ar
        else:
            merged_routine[rk] = rv

    return {
        "format": FORMAT_V2,
        "version": VERSION_V2,
        "origin": "sync-merged",
        "exported_at": int(time.time() * 1000),
        "scope": "full" if (loc["scope"] == "full" or rem["scope"] == "full") else "pet",
        "pet_id": pet_id,
        "custom_name": newer.get("custom_name") or older.get("custom_name") or "",
        "pet_definition": newer.get("pet_definition") or older.get("pet_definition") or {},
        "brain_files": files,
        "appearance": newer.get("appearance") or older.get("appearance") or {},
        "progression": merged_prog,
        "care": newer.get("care") or older.get("care") or {},
        "routine": merged_routine,
        "custom_pets": merged_custom,
    }


def apply_brain_files_atomic(dest_dir: Path, brain_files: dict[str, str], merge: bool = False) -> None:
    dest_dir = Path(dest_dir)
    with _dir_lock(dest_dir):
        parent = dest_dir.parent
        parent.mkdir(parents=True, exist_ok=True)
        recover_interrupted_atomic_apply(parent)
        stamp = time.time_ns()
        stage = parent / f".stage-{dest_dir.name}-{stamp}"
        backup_prev = parent / f".prev-{dest_dir.name}-{stamp}"
        stage.mkdir(parents=True, exist_ok=False)

        try:
            if merge and dest_dir.is_dir():
                for existing in dest_dir.iterdir():
                    if existing.is_file():
                        shutil.copy2(existing, stage / existing.name)
            for name, content in brain_files.items():
                target = stage / name
                with open(target, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())

            had_dest = dest_dir.exists()
            if had_dest:
                dest_dir.rename(backup_prev)
            try:
                stage.rename(dest_dir)
            except Exception:
                if had_dest and backup_prev.exists() and not dest_dir.exists():
                    backup_prev.rename(dest_dir)
                raise
            if had_dest and backup_prev.exists():
                shutil.rmtree(backup_prev, ignore_errors=True)
        except Exception:
            if stage.exists():
                shutil.rmtree(stage, ignore_errors=True)
            raise
