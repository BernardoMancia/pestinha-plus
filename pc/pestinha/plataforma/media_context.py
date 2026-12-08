from __future__ import annotations

import asyncio
import ctypes
import os
import sys
import threading
from ctypes import POINTER, byref, c_float, c_long, c_uint, c_ulong, c_void_p

from ..core.vision_context import is_sensitive_window
from ._com import GUID, make_guid, safe_release, vtbl
from .windows import nome_processo_pid

if sys.platform == "win32":
    _CLSID_MMDE = make_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    _IID_MMDE = make_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _IID_ASM2 = make_guid("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
    _IID_ASC2 = make_guid("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
    _IID_AMI = make_guid("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")


def _titles_by_pid(target_pids: set[int] | None = None) -> dict[int, list[str]]:
    result: dict[int, list[str]] = {}
    if sys.platform != "win32":
        return result
    try:
        import win32gui
        import win32process

        def cb(hwnd, _):
            try:
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if not pid:
                    return True
                p_int = int(pid)
                if target_pids is not None and p_int not in target_pids:
                    return True
                title = win32gui.GetWindowText(hwnd).strip()
                if not title:
                    return True
                proc = nome_processo_pid(p_int)
                if is_sensitive_window(proc, title):
                    return True
                result.setdefault(p_int, []).append(title[:160])
            except Exception:
                pass
            return True

        win32gui.EnumWindows(cb, None)
    except Exception:
        pass
    return result


def _poll_sessions_with_enumerator(ep: c_void_p) -> list[dict]:
    coll = c_void_p()
    by_pid: dict[int, dict] = {}
    try:
        if vtbl(ep, 3, c_long, (c_uint, 0), (c_uint, 1), (POINTER(c_void_p), byref(coll))) != 0 or not coll.value:
            return []
        cnt = c_uint(0)
        if vtbl(coll, 3, c_long, (POINTER(c_uint), byref(cnt))) != 0:
            return []
        for i in range(cnt.value):
            dev = c_void_p()
            asm = c_void_p()
            se = c_void_p()
            try:
                if vtbl(coll, 4, c_long, (c_uint, i), (POINTER(c_void_p), byref(dev))) != 0 or not dev.value:
                    continue
                if vtbl(dev, 3, c_long, (POINTER(GUID), byref(_IID_ASM2)), (c_uint, 23), (c_void_p, None), (POINTER(c_void_p), byref(asm))) != 0 or not asm.value:
                    continue
                if vtbl(asm, 5, c_long, (POINTER(c_void_p), byref(se))) != 0 or not se.value:
                    continue
                scnt = c_uint(0)
                if vtbl(se, 3, c_long, (POINTER(c_uint), byref(scnt))) != 0:
                    continue
                for j in range(scnt.value):
                    sc = c_void_p()
                    sc2 = c_void_p()
                    ami = c_void_p()
                    try:
                        if vtbl(se, 4, c_long, (c_uint, j), (POINTER(c_void_p), byref(sc))) != 0 or not sc.value:
                            continue
                        pk = c_float(0.0)
                        if vtbl(sc, 0, c_long, (POINTER(GUID), byref(_IID_AMI)), (POINTER(c_void_p), byref(ami))) == 0 and ami.value:
                            vtbl(ami, 3, c_long, (POINTER(c_float), byref(pk)))
                        val = max(0.0, min(1.0, float(pk.value)))
                        if val < 0.012:
                            continue
                        pid = c_ulong(0)
                        if vtbl(sc, 0, c_long, (POINTER(GUID), byref(_IID_ASC2)), (POINTER(c_void_p), byref(sc2))) == 0 and sc2.value:
                            vtbl(sc2, 14, c_long, (POINTER(c_ulong), byref(pid)))
                        p_int = int(pid.value)
                        if not p_int:
                            continue
                        prev = by_pid.get(p_int)
                        if prev is None or val > prev["peak"]:
                            pname = nome_processo_pid(p_int)
                            by_pid[p_int] = {"pid": p_int, "process": pname, "peak": val, "titles": []}
                    except Exception:
                        pass
                    finally:
                        safe_release(ami)
                        safe_release(sc2)
                        safe_release(sc)
            except Exception:
                pass
            finally:
                safe_release(se)
                safe_release(asm)
                safe_release(dev)
    finally:
        safe_release(coll)

    if by_pid:
        titles_map = _titles_by_pid(set(by_pid.keys()))
        for pid, item in by_pid.items():
            item["titles"] = titles_map.get(pid, [])
    out = list(by_pid.values())
    out.sort(key=lambda x: -x["peak"])
    return out


def poll_active_audio_sessions() -> list[dict]:
    if sys.platform != "win32":
        return []
    ole32 = ctypes.windll.ole32
    co_hr = ole32.CoInitializeEx(None, 0)
    co_inited = co_hr in (0, 1)
    ep = c_void_p()
    try:
        if ole32.CoCreateInstance(byref(_CLSID_MMDE), None, 23, byref(_IID_MMDE), byref(ep)) != 0 or not ep.value:
            return []
        return _poll_sessions_with_enumerator(ep)
    finally:
        safe_release(ep)
        if co_inited:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


def _playback_status_name(status_val) -> str:
    try:
        name = getattr(status_val, "name", "")
        if name:
            low = str(name).lower()
            if low == "playing":
                return "Playing"
            if low == "paused":
                return "Paused"
            if low == "stopped":
                return "Stopped"
            return str(name)
        ival = int(status_val)
        return {0: "Closed", 1: "Opened", 2: "Changing", 3: "Stopped", 4: "Playing", 5: "Paused"}.get(ival, "None")
    except Exception:
        return "None"


async def _poll_gsmtc_winrt_once(mgr) -> dict:
    empty = {"status": "None", "app_id": "", "title": "", "artist": "", "album": ""}
    try:
        chosen = None
        sessions = mgr.get_sessions()
        if sessions:
            for s in sessions:
                try:
                    pb = s.get_playback_info()
                    if pb is not None and _playback_status_name(pb.playback_status) == "Playing":
                        chosen = s
                        break
                except Exception:
                    continue
        if chosen is None:
            chosen = mgr.get_current_session()
        if chosen is None:
            return empty
        pb = chosen.get_playback_info()
        status_str = _playback_status_name(pb.playback_status) if pb is not None else "None"
        app_id = str(getattr(chosen, "source_app_user_model_id", "") or "")
        mp = await chosen.try_get_media_properties_async()
        title = str(getattr(mp, "title", "") or "") if mp is not None else ""
        artist = str(getattr(mp, "artist", "") or "") if mp is not None else ""
        album = str(getattr(mp, "album_title", "") or "") if mp is not None else ""
        if is_sensitive_window(app_id, f"{title} {artist} {album}"):
            return empty
        return {
            "status": status_str,
            "app_id": app_id[:120],
            "title": title[:160],
            "artist": artist[:120],
            "album": album[:120],
        }
    except Exception:
        return empty


class MediaContextListener:
    def __init__(self, poll_interval: float = 1.0):
        self.poll_interval = max(0.4, float(poll_interval))
        self._lock = threading.Lock()
        self._stop_ev = threading.Event()
        self._sess_thread: threading.Thread | None = None
        self._gsmtc_thread: threading.Thread | None = None
        self._running = False
        self._sessions: list[dict] = []
        self._gsmtc: dict = {"status": "None", "app_id": "", "title": "", "artist": "", "album": ""}

    def start(self, force: bool = False) -> bool:
        if self._running:
            return True
        if sys.platform != "win32":
            return False
        if not force and os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            return False
        stop_ev = threading.Event()
        self._stop_ev = stop_ev
        self._running = True
        self._sess_thread = threading.Thread(target=self._session_loop, args=(stop_ev,), name="PestinhaAudioSessions", daemon=True)
        self._sess_thread.start()
        self._gsmtc_thread = threading.Thread(target=self._gsmtc_winrt_loop, args=(stop_ev,), name="PestinhaGSMTC", daemon=True)
        self._gsmtc_thread.start()
        return True

    def stop(self):
        self._running = False
        self._stop_ev.set()
        for t in (self._sess_thread, self._gsmtc_thread):
            if t is not None and t.is_alive():
                t.join(timeout=0.8)
        self._sess_thread = None
        self._gsmtc_thread = None
        with self._lock:
            self._sessions = []
            self._gsmtc = {"status": "None", "app_id": "", "title": "", "artist": "", "album": ""}

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "running": self._running,
                "sessions": [dict(s) for s in self._sessions],
                "gsmtc": dict(self._gsmtc),
            }

    def _session_loop(self, stop_ev: threading.Event):
        if sys.platform != "win32":
            return
        ole32 = ctypes.windll.ole32
        co_hr = ole32.CoInitializeEx(None, 0)
        co_inited = co_hr in (0, 1)
        ep = c_void_p()
        try:
            if ole32.CoCreateInstance(byref(_CLSID_MMDE), None, 23, byref(_IID_MMDE), byref(ep)) != 0 or not ep.value:
                return
            while not stop_ev.is_set():
                try:
                    found = _poll_sessions_with_enumerator(ep)
                    with self._lock:
                        self._sessions = found
                except Exception:
                    pass
                stop_ev.wait(self.poll_interval)
        finally:
            safe_release(ep)
            if co_inited:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass

    def _gsmtc_winrt_loop(self, stop_ev: threading.Event):
        try:
            import winrt.windows.media.control as wmc
        except Exception:
            return

        async def _runner():
            mgr = None
            while not stop_ev.is_set():
                try:
                    if mgr is None:
                        mgr = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
                    if mgr is not None:
                        snap = await _poll_gsmtc_winrt_once(mgr)
                        with self._lock:
                            self._gsmtc = snap
                except Exception:
                    mgr = None
                for _ in range(18):
                    if stop_ev.is_set():
                        return
                    await asyncio.sleep(0.1)

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_runner())
        except Exception:
            pass
        finally:
            try:
                loop.close()
            except Exception:
                pass
