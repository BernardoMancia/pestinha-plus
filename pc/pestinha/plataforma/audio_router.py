from __future__ import annotations

import atexit
from contextlib import contextmanager
import ctypes
from ctypes import (
    POINTER,
    Structure,
    byref,
    c_float,
    c_int,
    c_long,
    c_size_t,
    c_uint,
    c_uint32,
    c_ushort,
    c_void_p,
    c_wchar,
    c_wchar_p,
    sizeof,
)
import sys
import threading

import numpy as np

from .audio_outputs import _GUID, _make_guid, _safe_release, _vtbl_call

_WAVE_FORMAT_PCM = 1
_WAVE_MAPPER = 0xFFFFFFFF
_CALLBACK_EVENT = 0x00050000
_WHDR_DONE = 0x00000001
_MAXPNAMELEN = 32


class _WAVEFORMATEX(Structure):
    _pack_ = 1
    _fields_ = [
        ("wFormatTag", c_ushort),
        ("nChannels", c_ushort),
        ("nSamplesPerSec", c_uint32),
        ("nAvgBytesPerSec", c_uint32),
        ("nBlockAlign", c_ushort),
        ("wBitsPerSample", c_ushort),
        ("cbSize", c_ushort),
    ]


class _WAVEHDR(Structure):
    _pack_ = 1
    _fields_ = [
        ("lpData", c_void_p),
        ("dwBufferLength", c_uint32),
        ("dwBytesRecorded", c_uint32),
        ("dwUser", c_size_t),
        ("dwFlags", c_uint32),
        ("dwLoops", c_uint32),
        ("lpNext", c_void_p),
        ("reserved", c_size_t),
    ]


class _WAVEOUTCAPSW(Structure):
    _pack_ = 1
    _fields_ = [
        ("wMid", c_ushort),
        ("wPid", c_ushort),
        ("vDriverVersion", c_uint32),
        ("szPname", c_wchar * _MAXPNAMELEN),
        ("dwFormats", c_uint32),
        ("wChannels", c_ushort),
        ("wReserved1", c_ushort),
        ("dwSupport", c_uint32),
    ]


_WINMM_LOCK = threading.Lock()
_WINMM_READY = False
_WINMM = None
_KERNEL32 = None

if sys.platform == "win32":
    _CLSID_MMDEVICE_ENUM = _make_guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    _IID_IMMDEVICE_ENUM = _make_guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _IID_IAUDIO_ENDPOINT_VOL = _make_guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")


def _get_winmm():
    global _WINMM_READY, _WINMM, _KERNEL32
    if sys.platform != "win32":
        return None, None
    if _WINMM_READY:
        return _WINMM, _KERNEL32
    with _WINMM_LOCK:
        if _WINMM_READY:
            return _WINMM, _KERNEL32
        try:
            winmm = ctypes.WinDLL("winmm")
            kernel32 = ctypes.WinDLL("kernel32")

            winmm.waveOutGetNumDevs.argtypes = []
            winmm.waveOutGetNumDevs.restype = c_uint

            winmm.waveOutGetDevCapsW.argtypes = [c_size_t, POINTER(_WAVEOUTCAPSW), c_uint]
            winmm.waveOutGetDevCapsW.restype = c_uint

            winmm.waveOutOpen.argtypes = [
                POINTER(c_void_p),
                c_uint,
                POINTER(_WAVEFORMATEX),
                c_size_t,
                c_size_t,
                c_uint,
            ]
            winmm.waveOutOpen.restype = c_uint

            winmm.waveOutPrepareHeader.argtypes = [c_void_p, POINTER(_WAVEHDR), c_uint]
            winmm.waveOutPrepareHeader.restype = c_uint

            winmm.waveOutWrite.argtypes = [c_void_p, POINTER(_WAVEHDR), c_uint]
            winmm.waveOutWrite.restype = c_uint

            winmm.waveOutUnprepareHeader.argtypes = [c_void_p, POINTER(_WAVEHDR), c_uint]
            winmm.waveOutUnprepareHeader.restype = c_uint

            winmm.waveOutReset.argtypes = [c_void_p]
            winmm.waveOutReset.restype = c_uint

            winmm.waveOutClose.argtypes = [c_void_p]
            winmm.waveOutClose.restype = c_uint

            kernel32.CreateEventW.argtypes = [c_void_p, c_int, c_int, c_wchar_p]
            kernel32.CreateEventW.restype = c_void_p

            kernel32.ResetEvent.argtypes = [c_void_p]
            kernel32.ResetEvent.restype = c_int

            kernel32.WaitForSingleObject.argtypes = [c_void_p, c_uint]
            kernel32.WaitForSingleObject.restype = c_uint

            kernel32.CloseHandle.argtypes = [c_void_p]
            kernel32.CloseHandle.restype = c_int

            _WINMM = winmm
            _KERNEL32 = kernel32
        except Exception:
            _WINMM = None
            _KERNEL32 = None
        _WINMM_READY = True
        return _WINMM, _KERNEL32


def list_winmm_audio_outputs() -> list[dict]:
    winmm, _ = _get_winmm()
    if winmm is None:
        return []
    out: list[dict] = []
    try:
        count = int(winmm.waveOutGetNumDevs())
        for idx in range(count):
            caps = _WAVEOUTCAPSW()
            if winmm.waveOutGetDevCapsW(idx, byref(caps), sizeof(caps)) == 0:
                name = str(caps.szPname or "").strip()
                if name:
                    out.append({
                        "device_id": idx,
                        "name": name,
                        "channels": int(caps.wChannels or 2),
                    })
    except Exception:
        return []
    return out


def match_winmm_device_id(device_name: str, devices: list[dict] | None = None) -> int:
    target = str(device_name or "").strip().lower()
    if not target or target in ("saída padrão", "saida padrao", "default", "padrao", "padrão"):
        return _WAVE_MAPPER
    devs = devices if devices is not None else list_winmm_audio_outputs()
    if not devs:
        return _WAVE_MAPPER
    target_prefix = target[:31]
    for d in devs:
        cand = str(d.get("name", "")).strip().lower()
        if not cand:
            continue
        if cand == target or cand == target_prefix:
            return int(d["device_id"])
    for d in devs:
        cand = str(d.get("name", "")).strip().lower()
        if not cand:
            continue
        if target.startswith(cand) or cand.startswith(target_prefix):
            return int(d["device_id"])
    for d in devs:
        cand = str(d.get("name", "")).strip().lower()
        if not cand:
            continue
        if target in cand or cand in target:
            return int(d["device_id"])
    return _WAVE_MAPPER


def prepare_pcm_for_winmm(
    pcm_i16: np.ndarray,
    sample_rate: int,
    *,
    channels: int = 2,
    fade_ms: float = 6.0,
    tail_silence_ms: float = 45.0,
) -> tuple[bytes, int, int]:
    sr = max(8000, int(sample_rate))
    ch = 2 if int(channels) >= 2 else 1
    arr = np.asarray(pcm_i16, dtype=np.int16)
    if arr.size == 0:
        return b"", sr, ch
    if arr.ndim > 1:
        mono = arr.astype(np.float32).mean(axis=1)
    else:
        mono = arr.astype(np.float32)

    fade_n = min(mono.size // 2, max(0, int(round(sr * (float(fade_ms) / 1000.0)))))
    if fade_n > 1:
        ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        mono[:fade_n] *= ramp
        mono[-fade_n:] *= ramp[::-1]

    out_mono = np.clip(mono, -32768.0, 32767.0).astype("<i2")
    tail_n = max(0, int(round(sr * (float(tail_silence_ms) / 1000.0))))
    if tail_n > 0:
        out_mono = np.concatenate([out_mono, np.zeros(tail_n, dtype="<i2")])

    if ch == 2:
        stereo = np.empty(out_mono.size * 2, dtype="<i2")
        stereo[0::2] = out_mono
        stereo[1::2] = out_mono
        return stereo.tobytes(), sr, 2
    return out_mono.tobytes(), sr, 1


def _should_abort(stop_events) -> bool:
    if stop_events is None:
        return False
    if hasattr(stop_events, "is_set"):
        return bool(stop_events.is_set())
    for ev in stop_events:
        if ev is not None and hasattr(ev, "is_set") and ev.is_set():
            return True
    return False


def play_pcm_winmm(
    pcm_i16: np.ndarray,
    sample_rate: int,
    *,
    device_name: str = "",
    use_default: bool = False,
    stop_events=None,
) -> bool:
    winmm, kernel32 = _get_winmm()
    if winmm is None or kernel32 is None:
        return False
    raw, sr, ch = prepare_pcm_for_winmm(pcm_i16, sample_rate, channels=2)
    if not raw or _should_abort(stop_events):
        return False

    dev_id = _WAVE_MAPPER if use_default else match_winmm_device_id(device_name)

    def _build_wfx(rate: int, num_ch: int) -> _WAVEFORMATEX:
        block_align = num_ch * 2
        return _WAVEFORMATEX(
            wFormatTag=_WAVE_FORMAT_PCM,
            nChannels=num_ch,
            nSamplesPerSec=rate,
            nAvgBytesPerSec=rate * block_align,
            nBlockAlign=block_align,
            wBitsPerSample=16,
            cbSize=0,
        )

    ev_handle = kernel32.CreateEventW(None, 0, 0, None)
    if not ev_handle:
        return False

    hwo = c_void_p()
    prepared = False
    c_buf = ctypes.create_string_buffer(raw, len(raw))
    hdr = _WAVEHDR()
    try:
        wfx = _build_wfx(sr, ch)
        rc = winmm.waveOutOpen(byref(hwo), dev_id, byref(wfx), int(ev_handle), 0, _CALLBACK_EVENT)
        if rc != 0 and dev_id != _WAVE_MAPPER:
            rc = winmm.waveOutOpen(byref(hwo), _WAVE_MAPPER, byref(wfx), int(ev_handle), 0, _CALLBACK_EVENT)
        if rc != 0 and sr != 44100:
            arr_f = np.asarray(pcm_i16, dtype=np.float32)
            if arr_f.ndim > 1:
                arr_f = arr_f.mean(axis=1)
            new_n = max(64, int(round(arr_f.size * 44100.0 / float(max(8000, sr)))))
            x_old = np.linspace(0.0, 1.0, arr_f.size, dtype=np.float32)
            x_new = np.linspace(0.0, 1.0, new_n, dtype=np.float32)
            resamp = np.clip(np.interp(x_new, x_old, arr_f), -32768.0, 32767.0).astype(np.int16)
            raw, sr, ch = prepare_pcm_for_winmm(resamp, 44100, channels=2)
            c_buf = ctypes.create_string_buffer(raw, len(raw))
            wfx = _build_wfx(sr, ch)
            rc = winmm.waveOutOpen(byref(hwo), _WAVE_MAPPER, byref(wfx), int(ev_handle), 0, _CALLBACK_EVENT)
        if rc != 0 or not hwo.value:
            return False

        hdr.lpData = ctypes.addressof(c_buf)
        hdr.dwBufferLength = len(raw)
        hdr.dwBytesRecorded = 0
        hdr.dwUser = 0
        hdr.dwFlags = 0
        hdr.dwLoops = 0
        hdr.lpNext = None
        hdr.reserved = 0

        if winmm.waveOutPrepareHeader(hwo, byref(hdr), sizeof(hdr)) != 0:
            return False
        prepared = True

        kernel32.ResetEvent(ev_handle)
        if winmm.waveOutWrite(hwo, byref(hdr), sizeof(hdr)) != 0:
            return False

        dur_s = len(raw) / float(max(1, sr * ch * 2))
        max_wait_steps = max(20, int((dur_s + 2.5) / 0.025))
        aborted = False
        for _ in range(max_wait_steps):
            if (hdr.dwFlags & _WHDR_DONE) != 0:
                break
            if _should_abort(stop_events):
                aborted = True
                winmm.waveOutReset(hwo)
                break
            kernel32.WaitForSingleObject(ev_handle, 25)

        if not aborted and (hdr.dwFlags & _WHDR_DONE) == 0:
            winmm.waveOutReset(hwo)
        return not aborted
    except Exception:
        return False
    finally:
        if hwo.value:
            try:
                if prepared:
                    winmm.waveOutUnprepareHeader(hwo, byref(hdr), sizeof(hdr))
            except Exception:
                pass
            try:
                winmm.waveOutClose(hwo)
            except Exception:
                pass
        try:
            kernel32.CloseHandle(ev_handle)
        except Exception:
            pass
        del c_buf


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


def resolve_active_audio_output(
    audio_snapshot: dict | None = None,
    preferred_name: str = "",
    *,
    allow_qt: bool = False,
) -> dict:
    wasapi_id = ""
    active_name = str(preferred_name or "").strip()
    is_default = not bool(active_name)
    available_names: list[str] = []

    if isinstance(audio_snapshot, dict):
        devices = list(audio_snapshot.get("devices") or [])
        for d in devices:
            nm = str(d.get("name") or "").strip()
            if nm and nm not in available_names:
                available_names.append(nm)
        if not active_name:
            snap_active = str(audio_snapshot.get("active_device") or "").strip()
            best = None
            for d in devices:
                if snap_active and str(d.get("name", "")) == snap_active:
                    best = d
                    break
            if best is None and devices:
                best = max(
                    devices,
                    key=lambda d: (
                        float(d.get("peak", d.get("level", 0.0)) or 0.0),
                        1 if d.get("is_default") else 0,
                    ),
                )
            if best is not None:
                active_name = str(best.get("name") or "")
                wasapi_id = str(best.get("id") or "")
                best_peak = float(best.get("peak", best.get("level", 0.0)) or 0.0)
                is_default = bool(best.get("is_default")) and best_peak < 0.015
        else:
            low = active_name.lower()
            for d in devices:
                dn = str(d.get("name") or "")
                if dn.lower() == low or low in dn.lower() or dn.lower() in low:
                    wasapi_id = str(d.get("id") or "")
                    active_name = dn
                    is_default = False
                    break

    if sys.platform == "win32" and not available_names:
        for d in list_winmm_audio_outputs():
            nm = str(d.get("name") or "").strip()
            if nm and nm not in available_names:
                available_names.append(nm)

    chosen_qt = None
    chosen_name = active_name
    if allow_qt or sys.platform != "win32":
        outputs = list_qt_audio_outputs()
        for o in outputs:
            nm = str(o.get("name") or "").strip()
            if nm and nm not in available_names:
                available_names.append(nm)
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
        "is_default": bool(is_default),
        "qt_device": chosen_qt,
        "available_outputs": available_names,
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

    def set_max_shout_cap(self, cap: float):
        self.max_shout_cap = max(0.30, min(1.0, float(cap)))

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
