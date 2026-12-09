from __future__ import annotations

import asyncio
from collections import deque
import io
import math
import os
from pathlib import Path
import queue
import sys
import threading
import time
import wave

import numpy as np

from ..plataforma.audio_router import VolumeGuard, resolve_active_audio_output
from ..plataforma.cuda_loader import attach_runtime_paths

EMOTION_VOICE_PROFILES: dict[str, dict] = {
    "observando":   {"rate": 1.00, "pitch": 1.00, "gain": 0.86, "dsp": "clean",   "sapi_rate": 0},
    "contente":     {"rate": 1.03, "pitch": 1.04, "gain": 0.88, "dsp": "warm",    "sapi_rate": 1},
    "feliz":        {"rate": 1.10, "pitch": 1.09, "gain": 0.92, "dsp": "bright",  "sapi_rate": 2},
    "curioso":      {"rate": 1.06, "pitch": 1.07, "gain": 0.88, "dsp": "upward",  "sapi_rate": 1},
    "bravo":        {"rate": 1.14, "pitch": 1.04, "gain": 0.98, "dsp": "grit",    "sapi_rate": 2},
    "triste":       {"rate": 0.86, "pitch": 0.91, "gain": 0.78, "dsp": "soft",    "sapi_rate": -2},
    "assustado":    {"rate": 1.18, "pitch": 1.14, "gain": 0.90, "dsp": "tremolo", "sapi_rate": 3},
    "dramatico":    {"rate": 0.94, "pitch": 1.05, "gain": 0.94, "dsp": "bright",  "sapi_rate": 0},
    "dormindo":     {"rate": 0.78, "pitch": 0.88, "gain": 0.62, "dsp": "whisper", "sapi_rate": -3},
    "apaixonado":   {"rate": 0.92, "pitch": 1.04, "gain": 0.82, "dsp": "warm",    "sapi_rate": -1},
    "empolgado":    {"rate": 1.18, "pitch": 1.13, "gain": 0.96, "dsp": "bright",  "sapi_rate": 3},
    "sarcastico":   {"rate": 0.93, "pitch": 0.95, "gain": 0.85, "dsp": "dry",     "sapi_rate": -1},
    "entediado":    {"rate": 0.82, "pitch": 0.90, "gain": 0.72, "dsp": "soft",    "sapi_rate": -3},
    "orgulhoso":    {"rate": 1.02, "pitch": 1.03, "gain": 0.93, "dsp": "warm",    "sapi_rate": 0},
    "confuso":      {"rate": 0.96, "pitch": 1.06, "gain": 0.85, "dsp": "upward",  "sapi_rate": 0},
    "envergonhado": {"rate": 0.94, "pitch": 1.05, "gain": 0.74, "dsp": "whisper", "sapi_rate": -1},
    "inspirado":    {"rate": 1.09, "pitch": 1.09, "gain": 0.92, "dsp": "bright",  "sapi_rate": 2},
    "travesso":     {"rate": 1.11, "pitch": 1.08, "gain": 0.90, "dsp": "bright",  "sapi_rate": 2},
}


def default_voices_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(local) / "PestinhaPlus" / "voices"


def apply_emotion_dsp(
    pcm_i16: np.ndarray,
    sample_rate: int,
    *,
    emotion: str = "observando",
    delivery: str = "normal",
) -> tuple[np.ndarray, int]:
    arr = np.asarray(pcm_i16, dtype=np.float32)
    if arr.size == 0:
        return np.zeros(0, dtype=np.int16), int(sample_rate)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    peak = float(np.max(np.abs(arr)))
    if peak > 1.0:
        arr = arr / 32768.0
    sr = max(8000, int(sample_rate))
    prof = EMOTION_VOICE_PROFILES.get(str(emotion or "observando").lower(), EMOTION_VOICE_PROFILES["observando"])
    mode = str(delivery or "normal").strip().lower()

    pitch = float(prof["pitch"])
    rate = float(prof["rate"])
    gain = float(prof["gain"])
    dsp = str(prof["dsp"])

    if mode == "whisper":
        rate *= 0.88
        pitch *= 0.98
        gain *= 0.68
        dsp = "whisper"
    elif mode == "shout":
        rate *= 1.08
        pitch *= 1.07
        gain = min(1.0, gain * 1.12)
        if dsp not in ("tremolo", "grit"):
            dsp = "grit"

    speed_factor = max(0.68, min(1.42, (pitch * 0.65 + rate * 0.35)))
    if abs(speed_factor - 1.0) > 0.015 and arr.size > 64:
        new_len = max(32, int(round(arr.size / speed_factor)))
        x_old = np.linspace(0.0, 1.0, arr.size, dtype=np.float32)
        x_new = np.linspace(0.0, 1.0, new_len, dtype=np.float32)
        arr = np.interp(x_new, x_old, arr).astype(np.float32)

    if dsp == "whisper":
        hp = np.empty_like(arr)
        hp[0] = arr[0]
        hp[1:] = arr[1:] - 0.92 * arr[:-1]
        env = np.abs(arr)
        rng = np.random.default_rng(1337)
        breath = rng.standard_normal(arr.size).astype(np.float32) * (0.14 * env + 0.002)
        arr = hp * 0.72 + breath
    elif dsp == "soft":
        kernel = np.array([0.2, 0.3, 0.3, 0.2], dtype=np.float32)
        arr = np.convolve(arr, kernel, mode="same")
    elif dsp == "bright":
        diff = np.empty_like(arr)
        diff[0] = 0.0
        diff[1:] = arr[1:] - arr[:-1]
        arr = arr + 0.16 * diff
    elif dsp == "grit":
        arr = np.tanh(arr * 1.65) * 0.92
    elif dsp == "tremolo":
        t = np.arange(arr.size, dtype=np.float32) / float(sr)
        mod = 1.0 + 0.22 * np.sin(2.0 * math.pi * 7.2 * t)
        arr = arr * mod
    elif dsp == "upward":
        tail = min(arr.size, int(sr * 0.28))
        if tail > 64:
            ramp = np.linspace(1.0, 1.08, tail, dtype=np.float32)
            arr[-tail:] *= ramp
    elif dsp == "warm":
        arr = np.tanh(arr * 1.15) * 0.95

    arr = arr * gain
    m = float(np.max(np.abs(arr))) if arr.size else 0.0
    if m > 0.95:
        arr = arr * (0.95 / m)
    out = np.clip(arr * 32767.0, -32768.0, 32767.0).astype(np.int16)
    return out, sr


def _parse_wav_bytes(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        pcm = np.frombuffer(raw, dtype=np.int16)
    elif sw == 1:
        pcm = ((np.frombuffer(raw, dtype=np.uint8).astype(np.int16) - 128) * 256).astype(np.int16)
    else:
        pcm = np.zeros(0, dtype=np.int16)
    if ch > 1 and pcm.size >= ch:
        pcm = pcm.reshape(-1, ch).mean(axis=1).astype(np.int16)
    return pcm, sr


def _synthesize_fallback_chirp(text: str, emotion: str = "observando", sample_rate: int = 22050) -> tuple[np.ndarray, int]:
    words = max(2, min(14, len(str(text or "").split())))
    prof = EMOTION_VOICE_PROFILES.get(emotion, EMOTION_VOICE_PROFILES["observando"])
    base_f = 340.0 * float(prof["pitch"])
    chunks = []
    for i in range(words):
        dur = 0.075
        n = int(sample_rate * dur)
        t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
        f = base_f * (1.0 + 0.14 * math.sin(i * 1.3))
        sig = 0.35 * np.sin(2.0 * math.pi * f * t) + 0.12 * np.sin(2.0 * math.pi * f * 2.0 * t)
        env = np.sin(math.pi * t / dur)
        chunks.append((sig * env * 22000.0).astype(np.int16))
        chunks.append(np.zeros(int(sample_rate * 0.025), dtype=np.int16))
    return np.concatenate(chunks) if chunks else np.zeros(256, dtype=np.int16), sample_rate


def synthesize_sapi5_pcm(text: str, *, emotion: str = "observando") -> tuple[np.ndarray, int] | None:
    if sys.platform != "win32":
        return None
    try:
        import pythoncom
        import win32com.client
    except Exception:
        return None
    pythoncom.CoInitialize()
    try:
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        voices = voice.GetVoices()
        for i in range(voices.Count):
            desc = str(voices.Item(i).GetDescription() or "").lower()
            if "portuguese" in desc or "maria" in desc or "brazil" in desc or "pt-br" in desc:
                voice.Voice = voices.Item(i)
                break
        prof = EMOTION_VOICE_PROFILES.get(str(emotion or "observando").lower(), EMOTION_VOICE_PROFILES["observando"])
        voice.Rate = max(-8, min(8, int(prof.get("sapi_rate", 0))))
        voice.Volume = 100

        stream = win32com.client.Dispatch("SAPI.SpMemoryStream")
        fmt = win32com.client.Dispatch("SAPI.SpAudioFormat")
        fmt.Type = 22
        stream.Format = fmt
        voice.AudioOutputStream = stream
        voice.Speak(str(text), 0)
        raw_bytes = bytes(stream.GetData())
        if not raw_bytes:
            return None
        pcm = np.frombuffer(raw_bytes, dtype=np.int16).copy()
        return pcm, 22050
    except Exception:
        return None
    finally:
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


_PIPER_VOICE_CACHE: dict[str, object] = {}


def synthesize_piper_pcm(text: str, voice_model: Path | None = None) -> tuple[np.ndarray, int] | None:
    attach_runtime_paths()
    try:
        from piper_tts.voice import PiperVoice
    except Exception:
        try:
            from piper.voice import PiperVoice
        except Exception:
            return None
    model_path = voice_model
    if model_path is None:
        vdir = default_voices_dir()
        if vdir.is_dir():
            cand = sorted(vdir.glob("*.onnx"))
            if cand:
                model_path = cand[0]
    if model_path is None or not Path(model_path).is_file():
        return None
    try:
        key = str(Path(model_path).resolve())
        voice = _PIPER_VOICE_CACHE.get(key)
        if voice is None:
            voice = PiperVoice.load(key)
            _PIPER_VOICE_CACHE[key] = voice
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            if hasattr(voice, "synthesize_wav"):
                voice.synthesize_wav(str(text), wf)
            else:
                voice.synthesize(str(text), wf)
        return _parse_wav_bytes(buf.getvalue())
    except Exception:
        return None


def synthesize_edge_tts_pcm(text: str, *, emotion: str = "observando", voice_name: str = "pt-BR-FranciscaNeural") -> tuple[np.ndarray, int] | None:
    attach_runtime_paths()
    try:
        import edge_tts
    except Exception:
        return None

    async def _fetch() -> bytes:
        prof = EMOTION_VOICE_PROFILES.get(emotion, EMOTION_VOICE_PROFILES["observando"])
        r_pct = int(round((float(prof["rate"]) - 1.0) * 100.0))
        p_hz = int(round((float(prof["pitch"]) - 1.0) * 40.0))
        comm = edge_tts.Communicate(
            str(text),
            voice=voice_name,
            rate=f"{r_pct:+d}%",
            pitch=f"{p_hz:+d}Hz",
        )
        chunks = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                chunks.extend(chunk["data"])
        return bytes(chunks)

    try:
        mp3_bytes = asyncio.run(_fetch())
        if not mp3_bytes:
            return None
        return None
    except Exception:
        return None


class PetVoiceEngine:
    def __init__(
        self,
        *,
        audio_snapshot_fn=None,
        on_speaking_changed=None,
        volume_guard: VolumeGuard | None = None,
        enabled: bool = True,
        engine_preference: str = "auto",
        allow_dynamic_volume: bool = True,
        max_shout_cap: float = 0.85,
        preferred_output: str = "",
    ):
        self._audio_snapshot_fn = audio_snapshot_fn
        self._on_speaking_changed = on_speaking_changed
        self.volume_guard = volume_guard or VolumeGuard(max_shout_cap=max_shout_cap)
        self.enabled = bool(enabled)
        self.engine_preference = str(engine_preference or "auto").strip().lower()
        self.allow_dynamic_volume = bool(allow_dynamic_volume)
        self.preferred_output = str(preferred_output or "")
        self.speaking = False
        self.last_output_name = ""
        self.last_engine_used = "none"
        self.last_emotion = "observando"
        self.last_delivery = "normal"
        self.last_text = ""
        self.history: deque[dict] = deque(maxlen=30)
        self._queue: queue.Queue = queue.Queue(maxsize=8)
        self._stop_ev = threading.Event()
        self._thread: threading.Thread | None = None
        self._offscreen = os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen"

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_ev.clear()
        self._thread = threading.Thread(target=self._worker, name="PestinhaVoiceEngine", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_ev.set()
        self.volume_guard.emergency_restore()
        try:
            self._queue.put_nowait(None)
        except Exception:
            pass
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=1.5)
        self._thread = None

    def configure(
        self,
        *,
        enabled: bool | None = None,
        engine_preference: str | None = None,
        allow_dynamic_volume: bool | None = None,
        max_shout_cap: float | None = None,
        preferred_output: str | None = None,
    ):
        if enabled is not None:
            self.enabled = bool(enabled)
        if engine_preference is not None:
            self.engine_preference = str(engine_preference).strip().lower()
        if allow_dynamic_volume is not None:
            self.allow_dynamic_volume = bool(allow_dynamic_volume)
        if max_shout_cap is not None:
            self.volume_guard.max_shout_cap = max(0.30, min(1.0, float(max_shout_cap)))
        if preferred_output is not None:
            self.preferred_output = str(preferred_output)

    def synthesize(self, text: str, *, emotion: str = "observando", delivery: str = "normal") -> tuple[np.ndarray, int, str]:
        clean = str(text or "").strip()[:360]
        if not clean:
            return np.zeros(0, dtype=np.int16), 22050, "empty"
        pref = self.engine_preference
        res = None
        used = "fallback"
        if pref in ("auto", "piper"):
            res = synthesize_piper_pcm(clean)
            if res is not None:
                used = "piper"
        if res is None and pref == "edge":
            res = synthesize_edge_tts_pcm(clean, emotion=emotion)
            if res is not None:
                used = "edge-tts"
        if res is None and pref in ("auto", "sapi5", "piper", "edge"):
            res = synthesize_sapi5_pcm(clean, emotion=emotion)
            if res is not None:
                used = "sapi5"
        if res is None:
            res = _synthesize_fallback_chirp(clean, emotion=emotion)
            used = "synth"
        pcm, sr = res
        pcm_fx, sr_fx = apply_emotion_dsp(pcm, sr, emotion=emotion, delivery=delivery)
        return pcm_fx, sr_fx, used

    def speak(
        self,
        text: str,
        *,
        emotion: str = "observando",
        delivery: str = "normal",
        priority: bool = False,
    ) -> bool:
        if not self.enabled:
            return False
        clean = str(text or "").strip()[:360]
        if not clean:
            return False
        if self._offscreen:
            pcm, sr, used = self.synthesize(clean, emotion=emotion, delivery=delivery)
            self.last_engine_used = used
            self.last_emotion = emotion
            self.last_delivery = delivery
            self.last_text = clean
            self.history.append({
                "ts": round(time.time(), 2),
                "text": clean,
                "emotion": emotion,
                "delivery": delivery,
                "engine": used,
                "samples": int(pcm.size),
                "sr": int(sr),
            })
            return pcm.size > 0
        self.start()
        if priority:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
        try:
            self._queue.put_nowait((clean, str(emotion or "observando"), str(delivery or "normal")))
            return True
        except queue.Full:
            return False

    def speak_blocking(self, text: str, *, emotion: str = "observando", delivery: str = "normal") -> dict:
        clean = str(text or "").strip()[:360]
        snap = self._audio_snapshot_fn() if callable(self._audio_snapshot_fn) else None
        route = resolve_active_audio_output(snap, preferred_name=self.preferred_output)
        pcm, sr, used = self.synthesize(clean, emotion=emotion, delivery=delivery)
        self.last_output_name = route["name"]
        self.last_engine_used = used
        self.last_emotion = emotion
        self.last_delivery = delivery
        self.last_text = clean
        played = False
        vol_rec = {}
        if pcm.size > 0 and not self._offscreen:
            self._set_speaking(True)
            try:
                with self.volume_guard.guarded(
                    delivery,
                    wasapi_device_id=route.get("wasapi_id", ""),
                    allow_volume_shift=self.allow_dynamic_volume,
                ) as rec:
                    vol_rec = rec
                    played = self._play_pcm_on_device(pcm, sr, route.get("qt_device"))
            finally:
                self._set_speaking(False)
        entry = {
            "ts": round(time.time(), 2),
            "text": clean,
            "emotion": emotion,
            "delivery": delivery,
            "engine": used,
            "output": route["name"],
            "played": played,
            "volume": dict(self.volume_guard.last_record or vol_rec),
        }
        self.history.append(entry)
        return entry

    def _set_speaking(self, active: bool):
        self.speaking = bool(active)
        if callable(self._on_speaking_changed):
            try:
                self._on_speaking_changed(self.speaking)
            except Exception:
                pass

    def _play_pcm_on_device(self, pcm_i16: np.ndarray, sample_rate: int, qt_device) -> bool:
        try:
            from PySide6.QtCore import QByteArray, QBuffer, QIODevice
            from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices

            dev = qt_device if (qt_device is not None and not qt_device.isNull()) else QMediaDevices.defaultAudioOutput()
            if dev is None or dev.isNull():
                return False
            fmt = QAudioFormat()
            fmt.setSampleRate(int(sample_rate))
            fmt.setChannelCount(1)
            fmt.setSampleFormat(QAudioFormat.Int16)
            if not dev.isFormatSupported(fmt):
                pref = dev.preferredFormat()
                target_sr = int(pref.sampleRate()) if pref.sampleRate() > 0 else int(sample_rate)
                target_ch = max(1, min(2, int(pref.channelCount())))
                if target_sr != int(sample_rate) and pcm_i16.size > 16:
                    x_old = np.linspace(0.0, 1.0, pcm_i16.size, dtype=np.float32)
                    x_new = np.linspace(0.0, 1.0, int(round(pcm_i16.size * target_sr / float(sample_rate))), dtype=np.float32)
                    pcm_i16 = np.interp(x_new, x_old, pcm_i16.astype(np.float32)).astype(np.int16)
                    sample_rate = target_sr
                if target_ch == 2:
                    pcm_i16 = np.repeat(pcm_i16[:, None], 2, axis=1).reshape(-1)
                fmt.setSampleRate(int(sample_rate))
                fmt.setChannelCount(target_ch)
                fmt.setSampleFormat(QAudioFormat.Int16)

            raw = pcm_i16.tobytes()
            buf = QBuffer()
            buf.setData(QByteArray(raw))
            buf.open(QIODevice.ReadOnly)
            sink = QAudioSink(dev, fmt)
            sink.start(buf)
            dur_s = max(0.15, pcm_i16.size / float(max(1, sample_rate * fmt.channelCount())))
            deadline = time.monotonic() + dur_s + 0.35
            while time.monotonic() < deadline and not self._stop_ev.is_set():
                if buf.atEnd():
                    time.sleep(0.08)
                    break
                time.sleep(0.03)
            sink.stop()
            buf.close()
            return True
        except Exception:
            return False

    def _worker(self):
        while not self._stop_ev.is_set():
            try:
                item = self._queue.get(timeout=0.4)
            except queue.Empty:
                continue
            if item is None:
                break
            text, emotion, delivery = item
            try:
                self.speak_blocking(text, emotion=emotion, delivery=delivery)
            except Exception:
                pass

    def status(self) -> dict:
        snap = self._audio_snapshot_fn() if callable(self._audio_snapshot_fn) else None
        route = resolve_active_audio_output(snap, preferred_name=self.preferred_output)
        piper_avail = bool(default_voices_dir().is_dir() and list(default_voices_dir().glob("*.onnx")))
        return {
            "enabled": self.enabled,
            "speaking": self.speaking,
            "engine_preference": self.engine_preference,
            "last_engine_used": self.last_engine_used,
            "piper_voice_ready": piper_avail,
            "active_output": route["name"],
            "available_outputs": route["available_outputs"],
            "allow_dynamic_volume": self.allow_dynamic_volume,
            "max_shout_cap": self.volume_guard.max_shout_cap,
            "last_volume_record": dict(self.volume_guard.last_record),
        }
