from __future__ import annotations

import atexit
from contextlib import contextmanager
import ctypes
from ctypes import POINTER, byref, c_float, c_long, c_uint, c_void_p, c_wchar_p
import sys
import threading

from .audio_outputs import _GUID, _make_guid, _safe_release, _vtbl_call

if sys.platform == "win32":
    _CLSID_MMDEVICE_ENUM = _make_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    _IID_IMMDEVICE_ENUM = _make_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _IID_IAUDIO_ENDPOINT_VOL = _make_guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")


def list_qt_audio_outputs() -> list[dict]:
    try:
        from PySide6.QtMultimedia import QMediaDevices
        default_dev = QMediaDevices.defaultAudioOutput()
        def_id = bytes(default_dev.id()).decode("utf-8", errors="ignore") if default_dev and not default_dev.isNull() else ""
        out = []
        for dev in QMediaDevices.audioOutputs():
            did = bytes(dev.id()).decode("utf-8", errors="ignore")
            out.append({
                "id": did,
                "name": str(dev.description()),
                "is_default": did == def_id,
                "qt_device": dev,
            })
        return out
    except Exception:
        return []


def resolve_active_audio_output(audio_snapshot: dict | None = None, preferred_name: str = "") -> dict:
    outputs = list_qt_audio_outputs()
    wasapi_id = ""
    active_name = str(preferred_name or "").strip()

    if not active_name and isinstance(audio_snapshot, dict):
        snap_active = str(audio_snapshot.get("active_device") or "").strip()
        devices = list(audio_snapshot.get("devices") or [])
        best = None
        for d in devices:
            if snap_active and str(d.get("name", "")) == snap_active:
                best = d
                break
        if best is None and devices:
            best = max(devices, key=lambda d: (float(d.get("peak", d.get("level", 0.0)) or 0.0), 1 if d.get("is_default") else 0))
        if best is not None:
            active_name = str(best.get("name") or "")
            wasapi_id = str(best.get("id") or "")

    chosen_qt = None
    chosen_name = active_name
    if outputs:
        if active_name:
            low = active_name.lower()
            for item in outputs:
                if item["name"].lower() == low or low in item["name"].lower() or item["name"].lower() in low:
                    chosen_qt = item["qt_device"]
                    chosen_name = item["name"]
                    break
        if chosen_qt is None:
            for item in outputs:
                if item["is_default"]:
                    chosen_qt = item["qt_device"]
                    chosen_name = item["name"]
                    break
        if chosen_qt is None:
            chosen_qt = outputs[0]["qt_device"]
            chosen_name = outputs[0]["name"]

    return {
        "name": chosen_name or "Saída Padrão",
        "wasapi_id": wasapi_id,
        "qt_device": chosen_qt,
        "available_outputs": [o["name"] for o in outputs],
    }


def _with_endpoint_volume(wasapi_device_id: str, fn):
    if sys.platform != "win32":
        return None
    ole32 = ctypes.windll.ole32
    hr_init = ole32.CoInitializeEx(None, 0x0)
    co_inited = hr_init in (0, 1)
    enum_ptr = c_void_p()
    dev_ptr = c_void_p()
    vol_ptr = c_void_p()
    try:
        hr = ole32.CoCreateInstance(
            byref(_CLSID_MMDEVICE_ENUM),
            None,
            23,
            byref(_IID_IMMDEVICE_ENUM),
            byref(enum_ptr),
        )
        if hr != 0 or not enum_ptr.value:
            return None
        if wasapi_device_id:
            hr_dev = _vtbl_call(enum_ptr, 5, c_long, (c_wchar_p, wasapi_device_id), (POINTER(c_void_p), byref(dev_ptr)))
        else:
            hr_dev = -1
        if hr_dev != 0 or not dev_ptr.value:
            hr_dev = _vtbl_call(enum_ptr, 4, c_long, (c_uint, 0), (c_uint, 0), (POINTER(c_void_p), byref(dev_ptr)))
        if hr_dev != 0 or not dev_ptr.value:
            return None
        hr_act = _vtbl_call(
            dev_ptr,
            3,
            c_long,
            (POINTER(_GUID), byref(_IID_IAUDIO_ENDPOINT_VOL)),
            (c_uint, 23),
            (c_void_p, None),
            (POINTER(c_void_p), byref(vol_ptr)),
        )
        if hr_act != 0 or not vol_ptr.value:
            return None
        return fn(vol_ptr)
    except Exception:
        return None
    finally:
        _safe_release(vol_ptr)
        _safe_release(dev_ptr)
        _safe_release(enum_ptr)
        if co_inited:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


def get_endpoint_volume_scalar(wasapi_device_id: str = "") -> float | None:
    def _read(vol_ptr):
        lvl = c_float(0.0)
        if _vtbl_call(vol_ptr, 9, c_long, (POINTER(c_float), byref(lvl))) == 0:
            return max(0.0, min(1.0, float(lvl.value)))
        return None
    return _with_endpoint_volume(wasapi_device_id, _read)


def set_endpoint_volume_scalar(level: float, wasapi_device_id: str = "") -> bool:
    clamped = max(0.0, min(1.0, float(level)))

    def _write(vol_ptr):
        rc = _vtbl_call(vol_ptr, 7, c_long, (c_float, clamped), (c_void_p, None))
        return rc == 0

    return bool(_with_endpoint_volume(wasapi_device_id, _write))


class VolumeGuard:
    def __init__(
        self,
        *,
        get_vol_fn=None,
        set_vol_fn=None,
        max_shout_cap: float = 0.85,
        max_shout_boost: float = 0.20,
        whisper_scale: float = 0.45,
        max_hold_s: float = 18.0,
    ):
        self._get_vol = get_vol_fn or get_endpoint_volume_scalar
        self._set_vol = set_vol_fn or set_endpoint_volume_scalar
        self.max_shout_cap = max(0.30, min(1.0, float(max_shout_cap)))
        self.max_shout_boost = max(0.05, min(0.35, float(max_shout_boost)))
        self.whisper_scale = max(0.15, min(0.80, float(whisper_scale)))
        self.max_hold_s = max(2.0, float(max_hold_s))
        self._lock = threading.Lock()
        self._saved: tuple[str, float] | None = None
        self._watchdog: threading.Timer | None = None
        self.last_record: dict = {}
        atexit.register(self.emergency_restore)

    def emergency_restore(self):
        with self._lock:
            saved = self._saved
            wd = self._watchdog
            self._saved = None
            self._watchdog = None
        if wd is not None:
            try:
                wd.cancel()
            except Exception:
                pass
        if saved is not None:
            dev_id, orig = saved
            try:
                self._set_vol(orig, dev_id)
            except Exception:
                pass

    def compute_target_volume(self, original: float, delivery: str) -> float:
        orig = max(0.0, min(1.0, float(original)))
        mode = str(delivery or "normal").strip().lower()
        if mode == "whisper":
            return round(max(0.08, min(orig, orig * self.whisper_scale)), 4)
        if mode == "shout":
            boosted = min(self.max_shout_cap, orig + self.max_shout_boost)
            return round(max(orig, boosted), 4)
        return round(orig, 4)

    @contextmanager
    def guarded(
        self,
        delivery: str = "normal",
        *,
        wasapi_device_id: str = "",
        allow_volume_shift: bool = True,
    ):
        mode = str(delivery or "normal").strip().lower()
        if not allow_volume_shift or mode not in ("whisper", "shout"):
            self.last_record = {"delivery": mode, "changed": False}
            yield self.last_record
            return

        orig = self._get_vol(wasapi_device_id)
        if orig is None:
            self.last_record = {"delivery": mode, "changed": False, "reason": "endpoint_unavailable"}
            yield self.last_record
            return

        target = self.compute_target_volume(orig, mode)
        changed = abs(target - orig) >= 0.005
        rec = {
            "delivery": mode,
            "device_id": wasapi_device_id,
            "original": round(orig, 4),
            "target": round(target, 4),
            "changed": changed,
            "restored": False,
        }
        with self._lock:
            self._saved = (wasapi_device_id, orig)
            if self._watchdog is not None:
                try:
                    self._watchdog.cancel()
                except Exception:
                    pass
            wd = threading.Timer(self.max_hold_s, self.emergency_restore)
            wd.daemon = True
            wd.start()
            self._watchdog = wd
        try:
            if changed:
                self._set_vol(target, wasapi_device_id)
            self.last_record = rec
            yield rec
        finally:
            restored = False
            try:
                if changed:
                    restored = bool(self._set_vol(orig, wasapi_device_id))
                else:
                    restored = True
            finally:
                with self._lock:
                    wd_cur = self._watchdog
                    self._watchdog = None
                    self._saved = None
                if wd_cur is not None:
                    try:
                        wd_cur.cancel()
                    except Exception:
                        pass
                rec["restored"] = restored
                self.last_record = rec
