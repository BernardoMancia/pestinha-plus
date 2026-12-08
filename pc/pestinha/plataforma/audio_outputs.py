from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
import uuid
from ctypes import POINTER, Structure, byref, c_float, c_long, c_uint, c_ulong, c_void_p, c_wchar_p


class _GUID(Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _PROPERTYKEY(Structure):
    _fields_ = [("fmtid", _GUID), ("pid", ctypes.c_ulong)]


class _PROPVARIANT(Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("r1", ctypes.c_ushort),
        ("r2", ctypes.c_ushort),
        ("r3", ctypes.c_ushort),
        ("val", ctypes.c_void_p),
        ("val2", ctypes.c_void_p),
    ]


def _make_guid(text: str) -> _GUID:
    g = _GUID()
    ctypes.memmove(byref(g), uuid.UUID(text).bytes_le, 16)
    return g


if sys.platform == "win32":
    _CLSID_MMDEVICE_ENUM = _make_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    _IID_IMMDEVICE_ENUM = _make_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _IID_IAUDIO_METER = _make_guid("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
    _PKEY_FRIENDLY_NAME = _PROPERTYKEY(_make_guid("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), 14)


_AUDIO_PROTO_CACHE: dict[tuple, object] = {}


def _vtbl_call(ptr: c_void_p, index: int, restype, *pairs):
    vtbl = ctypes.cast(ptr, POINTER(POINTER(c_void_p)))[0]
    argtypes = tuple(a for a, _ in pairs)
    key = (restype, argtypes)
    proto = _AUDIO_PROTO_CACHE.get(key)
    if proto is None:
        proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
        _AUDIO_PROTO_CACHE[key] = proto
    fn = proto(vtbl[index])
    return fn(ptr, *[v for _, v in pairs])


def _safe_release(ptr: c_void_p | None):
    if ptr is not None and ptr.value:
        try:
            _vtbl_call(ptr, 2, c_ulong)
        except Exception:
            pass
        ptr.value = None


class SystemAudioListener:
    def __init__(self, poll_interval: float = 0.05, refresh_interval: float = 20.0):
        self.poll_interval = max(0.02, float(poll_interval))
        self.refresh_interval = max(0.5, float(refresh_interval))
        self._lock = threading.Lock()
        self._stop_ev = threading.Event()
        self._refresh_ev = threading.Event()
        self._thread: threading.Thread | None = None
        self._running = False
        self._available = sys.platform == "win32"
        self._snapshot: dict = {
            "available": self._available,
            "running": False,
            "devices": [],
            "max_peak": 0.0,
            "active_count": 0,
            "active_device": "",
            "updated_at": 0.0,
        }

    @property
    def running(self) -> bool:
        return self._running

    def start(self, force: bool = False) -> bool:
        if self._running and self._thread is not None and self._thread.is_alive():
            return True
        if not self._available:
            return False
        if not force and os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return False
        if self._thread is not None and self._thread.is_alive():
            self._stop_ev.set()
            self._thread.join(timeout=1.0)
        stop_ev = threading.Event()
        self._stop_ev = stop_ev
        self._refresh_ev.set()
        self._running = True
        self._thread = threading.Thread(
            target=self._loop,
            args=(stop_ev,),
            name="PestinhaAudioOutputs",
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        self._stop_ev.set()
        thr = self._thread
        if thr is not None and thr.is_alive():
            thr.join(timeout=1.5)
        self._thread = None
        with self._lock:
            self._snapshot = {
                "available": self._available,
                "running": False,
                "devices": [],
                "max_peak": 0.0,
                "active_count": 0,
                "active_device": "",
                "updated_at": time.monotonic(),
            }

    def refresh_devices(self):
        self._refresh_ev.set()

    def snapshot(self) -> dict:
        with self._lock:
            snap = dict(self._snapshot)
            snap["devices"] = [dict(d) for d in self._snapshot["devices"]]
            return snap

    def _enumerate_meters(self, ole32, enum_ptr: c_void_p) -> list[dict]:
        default_id = ""
        def_dev = c_void_p()
        try:
            if _vtbl_call(
                enum_ptr, 4, c_long,
                (c_uint, 0), (c_uint, 0), (POINTER(c_void_p), byref(def_dev)),
            ) == 0 and def_dev.value:
                w_id = c_wchar_p()
                if _vtbl_call(def_dev, 5, c_long, (POINTER(c_wchar_p), byref(w_id))) == 0 and w_id.value:
                    default_id = str(w_id.value)
                    ole32.CoTaskMemFree(w_id)
        except Exception:
            pass
        finally:
            _safe_release(def_dev)

        entries: list[dict] = []
        coll_ptr = c_void_p()
        try:
            hr = _vtbl_call(
                enum_ptr, 3, c_long,
                (c_uint, 0), (c_uint, 1), (POINTER(c_void_p), byref(coll_ptr)),
            )
            if hr != 0 or not coll_ptr.value:
                return entries
            count = c_uint(0)
            if _vtbl_call(coll_ptr, 3, c_long, (POINTER(c_uint), byref(count))) != 0:
                return entries
            for i in range(count.value):
                dev = c_void_p()
                try:
                    if _vtbl_call(coll_ptr, 4, c_long, (c_uint, i), (POINTER(c_void_p), byref(dev))) != 0 or not dev.value:
                        continue
                    w_id = c_wchar_p()
                    dev_id = f"out_{i}"
                    if _vtbl_call(dev, 5, c_long, (POINTER(c_wchar_p), byref(w_id))) == 0 and w_id.value:
                        dev_id = str(w_id.value)
                        ole32.CoTaskMemFree(w_id)

                    name = f"Saída {i + 1}"
                    pstore = c_void_p()
                    try:
                        if _vtbl_call(dev, 4, c_long, (c_uint, 0), (POINTER(c_void_p), byref(pstore))) == 0 and pstore.value:
                            pv = _PROPVARIANT()
                            if _vtbl_call(
                                pstore, 5, c_long,
                                (POINTER(_PROPERTYKEY), byref(_PKEY_FRIENDLY_NAME)),
                                (POINTER(_PROPVARIANT), byref(pv)),
                            ) == 0:
                                if pv.vt == 31 and pv.val:
                                    name = ctypes.wstring_at(pv.val)
                                ole32.PropVariantClear(byref(pv))
                    except Exception:
                        pass
                    finally:
                        _safe_release(pstore)

                    meter = c_void_p()
                    hr_act = _vtbl_call(
                        dev, 3, c_long,
                        (POINTER(_GUID), byref(_IID_IAUDIO_METER)),
                        (c_uint, 23), (c_void_p, None), (POINTER(c_void_p), byref(meter)),
                    )
                    if hr_act == 0 and meter.value:
                        entries.append({
                            "id": dev_id,
                            "name": name,
                            "is_default": dev_id == default_id,
                            "meter": meter,
                        })
                except Exception:
                    pass
                finally:
                    _safe_release(dev)
        finally:
            _safe_release(coll_ptr)
        entries.sort(key=lambda item: (0 if item["is_default"] else 1, item["name"].lower()))
        return entries

    def _release_entries(self, entries: list[dict]):
        for item in entries:
            _safe_release(item.get("meter"))
        entries.clear()

    def _loop(self, stop_ev: threading.Event):
        ole32 = ctypes.windll.ole32
        co_hr = ole32.CoInitializeEx(None, 0)
        co_inited = co_hr in (0, 1)
        enum_ptr = c_void_p()
        entries: list[dict] = []
        try:
            hr = ole32.CoCreateInstance(
                byref(_CLSID_MMDEVICE_ENUM), None, 23, byref(_IID_IMMDEVICE_ENUM), byref(enum_ptr)
            )
            if hr != 0 or not enum_ptr.value:
                with self._lock:
                    self._snapshot["available"] = False
                    self._snapshot["running"] = False
                self._running = False
                return

            last_refresh = -1e9
            while not stop_ev.is_set():
                try:
                    now = time.monotonic()
                    if self._refresh_ev.is_set() or (now - last_refresh) >= self.refresh_interval:
                        self._refresh_ev.clear()
                        self._release_entries(entries)
                        entries = self._enumerate_meters(ole32, enum_ptr)
                        last_refresh = now

                    devices_out: list[dict] = []
                    max_peak = 0.0
                    active_cnt = 0
                    active_dev = ""
                    needs_refresh = False

                    for item in entries:
                        peak = c_float(0.0)
                        meter = item["meter"]
                        try:
                            hr_p = _vtbl_call(meter, 3, c_long, (POINTER(c_float), byref(peak)))
                        except Exception:
                            hr_p = -1
                        if hr_p != 0:
                            needs_refresh = True
                            val = 0.0
                        else:
                            val = max(0.0, min(1.0, float(peak.value)))
                        if val >= 0.015:
                            active_cnt += 1
                        if val > max_peak:
                            max_peak = val
                            if val >= 0.015:
                                active_dev = item["name"]
                        devices_out.append({
                            "id": item["id"],
                            "name": item["name"],
                            "peak": val,
                            "is_default": item["is_default"],
                        })

                    if needs_refresh:
                        self._refresh_ev.set()

                    with self._lock:
                        self._snapshot = {
                            "available": True,
                            "running": True,
                            "devices": devices_out,
                            "max_peak": max_peak,
                            "active_count": active_cnt,
                            "active_device": active_dev,
                            "updated_at": now,
                        }
                except Exception:
                    self._refresh_ev.set()
                    stop_ev.wait(0.5)
                    continue

                stop_ev.wait(self.poll_interval)
        finally:
            self._release_entries(entries)
            _safe_release(enum_ptr)
            if co_inited:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass
            with self._lock:
                self._snapshot = {
                    "available": self._available,
                    "running": False,
                    "devices": [],
                    "max_peak": 0.0,
                    "active_count": 0,
                    "active_device": "",
                    "updated_at": time.monotonic(),
                }
            if self._stop_ev is stop_ev:
                self._running = False
