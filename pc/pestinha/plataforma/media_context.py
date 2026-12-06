from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import uuid
from ctypes import POINTER, Structure, byref, c_float, c_long, c_uint, c_ulong, c_void_p

import psutil

from ..core.vision_context import is_sensitive_window
from .windows import nome_processo_pid


class _GUID(Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _make_guid(text: str) -> _GUID:
    g = _GUID()
    ctypes.memmove(byref(g), uuid.UUID(text).bytes_le, 16)
    return g


if sys.platform == "win32":
    _CLSID_MMDE = _make_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    _IID_MMDE = _make_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _IID_ASM2 = _make_guid("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
    _IID_ASC2 = _make_guid("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
    _IID_AMI = _make_guid("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")

_GSMTC_PS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function AwaitOp($op, $rt) {
    $asTaskGeneric.MakeGenericMethod($rt).Invoke($null, @($op)).GetAwaiter().GetResult()
}
$mgrType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType=WindowsRuntime]
$propType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType=WindowsRuntime]
$mgr = AwaitOp ($mgrType::RequestAsync()) $mgrType
while ($true) {
    $out = @{ status = 'None'; app_id = ''; title = ''; artist = ''; album = '' }
    try {
        $sessions = $mgr.GetSessions()
        $chosen = $null
        foreach ($s in $sessions) {
            if ($s.GetPlaybackInfo().PlaybackStatus.ToString() -eq 'Playing') {
                $chosen = $s
                break
            }
        }
        if (-not $chosen) { $chosen = $mgr.GetCurrentSession() }
        if ($chosen) {
            $pb = $chosen.GetPlaybackInfo().PlaybackStatus.ToString()
            $mp = AwaitOp ($chosen.TryGetMediaPropertiesAsync()) $propType
            $out = @{
                status = $pb
                app_id = [string]$chosen.SourceAppUserModelId
                title = [string]$mp.Title
                artist = [string]$mp.Artist
                album = [string]$mp.AlbumTitle
            }
        }
    } catch {}
    [Console]::Out.WriteLine(($out | ConvertTo-Json -Compress))
    [Console]::Out.Flush()
    Start-Sleep -Milliseconds 1800
}
"""


def _vtbl(ptr: c_void_p, idx: int, restype, *pairs):
    vt = ctypes.cast(ptr, POINTER(POINTER(c_void_p)))[0]
    fn = ctypes.WINFUNCTYPE(restype, c_void_p, *[a for a, _ in pairs])(vt[idx])
    return fn(ptr, *[v for _, v in pairs])


def _safe_rel(ptr: c_void_p | None):
    if ptr is not None and ptr.value:
        try:
            _vtbl(ptr, 2, c_ulong)
        except Exception:
            pass
        ptr.value = None


def _titles_by_pid() -> dict[int, list[str]]:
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
                title = win32gui.GetWindowText(hwnd).strip()
                if not title:
                    return True
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid:
                    proc = nome_processo_pid(int(pid))
                    if is_sensitive_window(proc, title):
                        return True
                    result.setdefault(int(pid), []).append(title[:160])
            except Exception:
                pass
            return True

        win32gui.EnumWindows(cb, None)
    except Exception:
        pass
    return result


def poll_active_audio_sessions() -> list[dict]:
    if sys.platform != "win32":
        return []
    ole32 = ctypes.windll.ole32
    co_hr = ole32.CoInitializeEx(None, 0)
    co_inited = co_hr in (0, 1)
    ep = c_void_p()
    coll = c_void_p()
    by_pid: dict[int, dict] = {}
    try:
        if ole32.CoCreateInstance(byref(_CLSID_MMDE), None, 23, byref(_IID_MMDE), byref(ep)) != 0 or not ep.value:
            return []
        if _vtbl(ep, 3, c_long, (c_uint, 0), (c_uint, 1), (POINTER(c_void_p), byref(coll))) != 0 or not coll.value:
            return []
        cnt = c_uint(0)
        if _vtbl(coll, 3, c_long, (POINTER(c_uint), byref(cnt))) != 0:
            return []
        for i in range(cnt.value):
            dev = c_void_p()
            asm = c_void_p()
            se = c_void_p()
            try:
                if _vtbl(coll, 4, c_long, (c_uint, i), (POINTER(c_void_p), byref(dev))) != 0 or not dev.value:
                    continue
                if _vtbl(dev, 3, c_long, (POINTER(_GUID), byref(_IID_ASM2)), (c_uint, 23), (c_void_p, None), (POINTER(c_void_p), byref(asm))) != 0 or not asm.value:
                    continue
                if _vtbl(asm, 5, c_long, (POINTER(c_void_p), byref(se))) != 0 or not se.value:
                    continue
                scnt = c_uint(0)
                if _vtbl(se, 3, c_long, (POINTER(c_uint), byref(scnt))) != 0:
                    continue
                for j in range(scnt.value):
                    sc = c_void_p()
                    sc2 = c_void_p()
                    ami = c_void_p()
                    try:
                        if _vtbl(se, 4, c_long, (c_uint, j), (POINTER(c_void_p), byref(sc))) != 0 or not sc.value:
                            continue
                        pk = c_float(0.0)
                        if _vtbl(sc, 0, c_long, (POINTER(_GUID), byref(_IID_AMI)), (POINTER(c_void_p), byref(ami))) == 0 and ami.value:
                            _vtbl(ami, 3, c_long, (POINTER(c_float), byref(pk)))
                        val = max(0.0, min(1.0, float(pk.value)))
                        if val < 0.012:
                            continue
                        pid = c_ulong(0)
                        if _vtbl(sc, 0, c_long, (POINTER(_GUID), byref(_IID_ASC2)), (POINTER(c_void_p), byref(sc2))) == 0 and sc2.value:
                            _vtbl(sc2, 14, c_long, (POINTER(c_ulong), byref(pid)))
                        p_int = int(pid.value)
                        if not p_int:
                            continue
                        prev = by_pid.get(p_int)
                        if prev is None or val > prev["peak"]:
                            try:
                                pname = psutil.Process(p_int).name().lower()
                            except Exception:
                                pname = f"pid:{p_int}"
                            by_pid[p_int] = {"pid": p_int, "process": pname, "peak": val, "titles": []}
                    except Exception:
                        pass
                    finally:
                        _safe_rel(ami)
                        _safe_rel(sc2)
                        _safe_rel(sc)
            except Exception:
                pass
            finally:
                _safe_rel(se)
                _safe_rel(asm)
                _safe_rel(dev)
    finally:
        _safe_rel(coll)
        _safe_rel(ep)
        if co_inited:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass

    if by_pid:
        titles_map = _titles_by_pid()
        for pid, item in by_pid.items():
            item["titles"] = titles_map.get(pid, [])
    out = list(by_pid.values())
    out.sort(key=lambda x: -x["peak"])
    return out


class MediaContextListener:
    def __init__(self, poll_interval: float = 0.8):
        self.poll_interval = max(0.3, float(poll_interval))
        self._lock = threading.Lock()
        self._stop_ev = threading.Event()
        self._sess_thread: threading.Thread | None = None
        self._gsmtc_thread: threading.Thread | None = None
        self._gsmtc_proc: subprocess.Popen | None = None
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
        self._stop_ev.clear()
        self._running = True
        self._sess_thread = threading.Thread(target=self._session_loop, name="PestinhaAudioSessions", daemon=True)
        self._sess_thread.start()
        self._gsmtc_thread = threading.Thread(target=self._gsmtc_loop, name="PestinhaGSMTC", daemon=True)
        self._gsmtc_thread.start()
        return True

    def stop(self):
        self._running = False
        self._stop_ev.set()
        proc = self._gsmtc_proc
        self._gsmtc_proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        for t in (self._sess_thread, self._gsmtc_thread):
            if t is not None and t.is_alive():
                t.join(timeout=0.8)
        self._sess_thread = None
        self._gsmtc_thread = None

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "running": self._running,
                "sessions": [dict(s) for s in self._sessions],
                "gsmtc": dict(self._gsmtc),
            }

    def _session_loop(self):
        while not self._stop_ev.is_set():
            try:
                found = poll_active_audio_sessions()
                with self._lock:
                    self._sessions = found
            except Exception:
                pass
            self._stop_ev.wait(self.poll_interval)

    def _gsmtc_loop(self):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", _GSMTC_PS_SCRIPT],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=flags,
            )
            self._gsmtc_proc = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                if self._stop_ev.is_set():
                    break
                raw = line.strip()
                if not raw.startswith("{"):
                    continue
                try:
                    data = json.loads(raw)
                    if isinstance(data, dict):
                        with self._lock:
                            self._gsmtc = {
                                "status": str(data.get("status", "None")),
                                "app_id": str(data.get("app_id", "")),
                                "title": str(data.get("title", "")),
                                "artist": str(data.get("artist", "")),
                                "album": str(data.get("album", "")),
                            }
                except ValueError:
                    pass
        except Exception:
            pass
