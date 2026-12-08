from __future__ import annotations

import copy
import os
import time
from concurrent.futures import ThreadPoolExecutor

from ..body.desenho_rosto import aparencia_de, aparencia_para_dict
from ..core.care_state import CareState
from ..core.pet_studio import list_custom_pets, save_custom_pet
from ..core.progression import ProgressionState
from ..core.unified_backup import apply_brain_files_atomic, export_bundle
from ..log import log
from ..store import write_json


class PersistenceService:
    def __init__(self, app_ref):
        self.app = app_ref
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pestinha-io")
        self.save_inflight = False

    def save_plus_state(self):
        app = self.app
        if getattr(app, "wiping", False):
            return
        try:
            app.pet_paths.base.mkdir(parents=True, exist_ok=True)
            write_json(app.pet_paths.care, app.care.snapshot())
            app.progression.save()
            app.cognitive.save()
            if hasattr(app, "inventory"):
                app.inventory.save()
            if hasattr(app, "shop"):
                app.shop.save()
            if hasattr(app, "pet_computer_svc"):
                app.pet_computer_svc.save()
            write_json(app.paths.routine, app.routine)
            write_json(app.paths.plus_prefs, app.plus_prefs)
        except Exception as err:
            log(f"[plus] erro ao salvar estado extra: {err}")

    def save(self):
        app = self.app
        if app.wiping:
            return
        try:
            app.brain.save(str(app.state_file))
        except Exception as error:
            log(f"[app] não salvou o cérebro: {error}")
        try:
            app.drives.save(app.pet_paths.drives)
        except OSError as error:
            log(f"[app] não salvou a homeostase: {error}")
        app.memory.save()
        app.castigo.salvar()
        try:
            app.conditioning.save()
        except OSError as error:
            log(f"[app] não salvou o condicionamento: {error}")
        try:
            app.protest_ctl.save()
            app.sad.save()
        except OSError as error:
            log(f"[app] não salvou o protesto: {error}")
        self.save_plus_state()
        if hasattr(app, "duo") and app.duo.active:
            app.duo.save()
        if app.perms["modo_teste"]:
            sleeping = "  (dormindo)" if app.asleep else ""
            log(f"[homeostase] {app.drives.describe()}{sleeping}")
            log("[condicionamento] " + "  ".join(f"{k} {v:.2f}" for k, v in app.conditioning.V.items()))
            learned = app.brain.learned_summary()
            if learned:
                log("[aprendizado] " + "  ".join(f"{c}->{post} {w:+.3f}" for c, post, w in learned))

    def save_async(self):
        app = self.app
        if app.wiping or self.save_inflight:
            return
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            self.save()
            return
        try:
            tasks = []
            if getattr(app.brain, "dirty", True):
                brain_payload = app.brain.to_state_dict() if hasattr(app.brain, "to_state_dict") else None
                if brain_payload is not None:
                    tasks.append((str(app.state_file), copy.deepcopy(brain_payload), app.brain, True))
                else:
                    app.brain.save(str(app.state_file))
            drives_data = {
                "energy": float(app.drives.energy),
                "stimulation": float(app.drives.stimulation),
                "contact": float(app.drives.contact),
                "saved_at": time.time(),
            }
            tasks.append((app.pet_paths.drives, drives_data, None, True))
            app.memory.save()
            app.castigo.salvar()
            tasks.append((app.conditioning.path, {"V": dict(app.conditioning.V)}, None, True))
            app.protest_ctl.save()
            app.sad.save()
            if hasattr(app, "duo") and app.duo.active:
                app.duo.save()
            tasks.append((app.pet_paths.care, copy.deepcopy(app.care.snapshot()), None, True))
            if getattr(app.progression, "dirty", True):
                tasks.append((app.progression.path, copy.deepcopy(app.progression.to_dict()), app.progression, True))
            if getattr(app.cognitive, "dirty", True):
                tasks.append((app.cognitive.path, copy.deepcopy(app.cognitive.to_dict()), app.cognitive, True))
            if hasattr(app, "inventory") and getattr(app.inventory, "dirty", False):
                tasks.append((app.inventory.path, copy.deepcopy(app.inventory.to_dict()), app.inventory, True))
            if hasattr(app, "shop") and getattr(app.shop, "dirty", False):
                tasks.append((app.shop.path, copy.deepcopy(app.shop.to_dict()), app.shop, True))
            if hasattr(app, "pet_computer_svc"):
                pcs = app.pet_computer_svc
                if pcs.daily_reports.dirty:
                    tasks.append((pcs.daily_reports.path, copy.deepcopy(pcs.daily_reports.to_dict()), pcs.daily_reports, True))
                if pcs.news_radar.dirty:
                    tasks.append((pcs.news_radar.path, copy.deepcopy(pcs.news_radar.to_dict()), pcs.news_radar, True))
            tasks.append((app.paths.routine, copy.deepcopy(app.routine), None, True))
            tasks.append((app.paths.plus_prefs, copy.deepcopy(app.plus_prefs), None, True))
        except Exception:
            self.save()
            return
        self.save_inflight = True

        def _flush_bg():
            try:
                for dst, data, owner, keep_bak in tasks:
                    if app.wiping:
                        return
                    try:
                        write_json(dst, data, keep_backup=keep_bak)
                        if owner is not None:
                            owner.dirty = False
                    except Exception as err:
                        if owner is not None:
                            owner.dirty = True
                        log(f"[app] erro ao salvar assíncrono ({dst}): {err}")
            finally:
                self.save_inflight = False

        try:
            self.executor.submit(_flush_bg)
        except RuntimeError:
            self.save_inflight = False

    def build_unified_bundle(self, scope: str = "full") -> dict:
        app = self.app
        self.save()
        custom_names = app.plus_prefs.get("custom_names") if isinstance(app.plus_prefs.get("custom_names"), dict) else {}
        return export_bundle(
            pet_id=app.pet_id,
            memory_dir=app.pet_paths.base,
            origin="pc",
            pet_definition=app.pet_def,
            appearance=aparencia_para_dict(app.pet.aparencia),
            progression=app.progression.to_dict(),
            care=app.care.snapshot(),
            routine=app.routine,
            custom_pets=list_custom_pets(app.paths.writable_pets) if scope == "full" else {},
            scope=scope,
            custom_name=str(custom_names.get(app.pet_id, "") or ""),
        )

    def restore_unified_bundle(self, bundle: dict):
        app = self.app
        for cid, cdef in (bundle.get("custom_pets") or {}).items():
            try:
                save_custom_pet(app.paths.writable_pets, cid, cdef)
            except Exception as err:
                log(f"[restore] erro ao salvar pet customizado {cid!r}: {err}")
        target_id = bundle["pet_id"]
        pet_def = bundle.get("pet_definition")
        if isinstance(pet_def, dict) and pet_def.get("nome") and target_id not in ("bryan", "jorge", "mimir", "luna", "lula"):
            try:
                save_custom_pet(app.paths.writable_pets, target_id, pet_def)
            except Exception:
                pass
        custom_name = str(bundle.get("custom_name") or "").strip()
        if custom_name:
            names_map = app.plus_prefs.setdefault("custom_names", {})
            if isinstance(names_map, dict):
                names_map[target_id] = custom_name[:32]
                write_json(app.paths.plus_prefs, app.plus_prefs)
            if target_id == app.pet_id and hasattr(app, "rename_pet"):
                app.rename_pet(custom_name)
        is_current = target_id == app.pet_id
        target_paths = app.pet_paths if is_current else app.paths.pet(target_id)
        if bundle.get("brain_files"):
            apply_brain_files_atomic(target_paths.base, bundle["brain_files"], merge=True)
        if bundle.get("appearance"):
            write_json(target_paths.appearance, bundle["appearance"])
            if is_current:
                app.pet.aparencia = aparencia_de(bundle["appearance"])
        if bundle.get("care"):
            write_json(target_paths.care, bundle["care"])
            if is_current:
                app.care = CareState(bundle["care"])
        if bundle.get("progression"):
            prog_obj = ProgressionState(target_paths.progression, raw=bundle["progression"])
            prog_obj.save()
            if is_current:
                app.progression = prog_obj
        if bundle.get("routine"):
            app.routine.update(bundle["routine"])
            write_json(app.paths.routine, app.routine)
        if is_current:
            app.brain.load(str(app.state_file))
            app.drives.load(app.pet_paths.drives, app.prof)
            app.memory.load()
            app.conditioning.load()
            app.protest.load(app.prof)
            app.sad.load(app.prof)
            app.castigo.recarregar()
            app.cognitive.load()
            if hasattr(app, "inventory"):
                app.inventory.load()
            if hasattr(app, "shop"):
                app.shop.load()
                app.mesa.caderno.set_theme(app.shop.notebook_theme)
                app.pet.has_umbrella = app.shop.has_item("guarda_chuva")
                app.pet.has_scarf = app.shop.has_item("cachecol")
                app.pet.star_fx_enabled = app.shop.has_item("efeito_estelar")
            if hasattr(app, "pet_computer_svc"):
                app.pet_computer_svc.reload_for_pet()
            app.pet.update()

    def shutdown(self):
        try:
            self.executor.shutdown(wait=True)
        except Exception:
            pass
