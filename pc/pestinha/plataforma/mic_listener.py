from __future__ import annotations

import os
import threading
import time

import numpy as np


def list_qt_audio_inputs() -> list[dict]:
    try:
        from PySide6.QtMultimedia import QMediaDevices
        default_dev = QMediaDevices.defaultAudioInput()
        def_id = bytes(default_dev.id()).decode("utf-8", errors="ignore") if default_dev and not default_dev.isNull() else ""
        out = []
        for dev in QMediaDevices.audioInputs():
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


def analyze_pcm_frame(pcm_i16: np.ndarray, vad_threshold: float = 0.028) -> dict:
    arr = np.asarray(pcm_i16, dtype=np.float32)
    if arr.size == 0:
        return {"rms": 0.0, "peak": 0.0, "zcr": 0.0, "voice_active": False, "energy": 0.0, "tone": "calmo"}
    if float(np.max(np.abs(arr))) > 1.0:
        arr = arr / 32768.0
    rms = float(np.sqrt(np.mean(arr * arr)))
    peak = float(np.max(np.abs(arr)))
    signs = np.signbit(arr)
    zcr = float(np.mean(signs[1:] != signs[:-1])) if arr.size > 1 else 0.0
    energy = max(0.0, min(1.0, rms * 6.5))
    voice_active = rms >= float(vad_threshold) and 0.015 <= zcr <= 0.45
    tone = "empolgado" if peak > 0.55 else ("firme" if rms > 0.14 else "calmo")
    return {
        "rms": round(rms, 5),
        "peak": round(peak, 4),
        "zcr": round(zcr, 4),
        "voice_active": bool(voice_active),
        "energy": round(energy, 4),
        "tone": tone,
    }


class PetMicListener:
    def __init__(
        self,
        *,
        sample_rate: int = 16000,
        vad_threshold: float = 0.028,
        mode: str = "wake_word",
        on_utterance=None,
    ):
        self.sample_rate = int(sample_rate)
        self.vad_threshold = float(vad_threshold)
        self.mode = str(mode or "wake_word")
        self._on_utterance = on_utterance
        self.enabled = False
        self.suppressed = False
        self.preferred_input = ""
        self.active_input_name = ""
        self._source = None
        self._io = None
        self._timer = None
        self._capture_channels = 1
        self._capture_format = "int16"
        self._lock = threading.Lock()
        self._speech_chunks: list[np.ndarray] = []
        self._in_speech = False
        self._last_voice_at = 0.0
        self._speech_started_at = 0.0
        self._ptt_active = False
        self._snapshot = {
            "enabled": False,
            "suppressed": False,
            "mode": self.mode,
            "device": "",
            "rms": 0.0,
            "energy": 0.0,
            "voice_active": False,
            "tone": "calmo",
            "updated_at": 0.0,
        }

    def set_suppressed(self, suppressed: bool):
        with self._lock:
            self.suppressed = bool(suppressed)
            if self.suppressed:
                self._speech_chunks.clear()
                self._in_speech = False
            self._snapshot["suppressed"] = self.suppressed

    def set_mode(self, mode: str):
        m = str(mode or "wake_word").strip().lower()
        if m not in ("wake_word", "continuous", "push_to_talk"):
            m = "wake_word"
        with self._lock:
            self.mode = m
            self._snapshot["mode"] = m

    def set_push_to_talk(self, pressed: bool):
        with self._lock:
            was = self._ptt_active
            self._ptt_active = bool(pressed)
            if was and not self._ptt_active and self._speech_chunks:
                pcm = np.concatenate(self._speech_chunks)
                self._speech_chunks.clear()
                self._in_speech = False
                self._dispatch_utterance(pcm)

    def start(self, preferred_name: str = "") -> bool:
        if preferred_name:
            self.preferred_input = str(preferred_name)
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            self.enabled = True
            self.active_input_name = self.preferred_input or "Microfone Virtual (Offscreen)"
            with self._lock:
                self._snapshot["enabled"] = True
                self._snapshot["device"] = self.active_input_name
            return True
        self.stop()
        try:
            from PySide6.QtCore import QTimer
            from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices

            inputs = list_qt_audio_inputs()
            chosen = None
            if self.preferred_input:
                low = self.preferred_input.lower()
                for item in inputs:
                    if low in item["name"].lower():
                        chosen = item["qt_device"]
                        self.active_input_name = item["name"]
                        break
            if chosen is None:
                chosen = QMediaDevices.defaultAudioInput()
                self.active_input_name = str(chosen.description()) if chosen and not chosen.isNull() else ""
            if chosen is None or chosen.isNull():
                return False

            fmt = QAudioFormat()
            fmt.setSampleRate(self.sample_rate)
            fmt.setChannelCount(1)
            fmt.setSampleFormat(QAudioFormat.Int16)
            if not chosen.isFormatSupported(fmt):
                fmt = chosen.preferredFormat()
                self.sample_rate = int(fmt.sampleRate()) if fmt.sampleRate() > 0 else 16000
            self._capture_channels = max(1, int(fmt.channelCount()))
            sfmt = fmt.sampleFormat()
            if sfmt == QAudioFormat.Float:
                self._capture_format = "float32"
            elif sfmt == QAudioFormat.Int32:
                self._capture_format = "int32"
            elif sfmt == QAudioFormat.UInt8:
                self._capture_format = "uint8"
            else:
                self._capture_format = "int16"

            self._source = QAudioSource(chosen, fmt)
            self._io = self._source.start()
            self._timer = QTimer()
            self._timer.timeout.connect(self._poll_qt_io)
            self._timer.start(60)
            self.enabled = True
            with self._lock:
                self._snapshot["enabled"] = True
                self._snapshot["device"] = self.active_input_name
            return True
        except Exception:
            self.stop()
            return False

    def stop(self):
        self.enabled = False
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
            self._timer = None
        if self._source is not None:
            try:
                self._source.stop()
            except Exception:
                pass
            self._source = None
        self._io = None
        with self._lock:
            self._speech_chunks.clear()
            self._in_speech = False
            self._snapshot["enabled"] = False
            self._snapshot["voice_active"] = False
            self._snapshot["rms"] = 0.0
            self._snapshot["energy"] = 0.0

    def _poll_qt_io(self):
        if self._io is None or not self.enabled:
            return
        try:
            raw = bytes(self._io.readAll())
        except Exception:
            return
        if not raw or len(raw) < 4:
            return
        if self._capture_format == "float32":
            usable = len(raw) - (len(raw) % 4)
            if usable < 4:
                return
            arr = np.frombuffer(raw[:usable], dtype=np.float32)
            if self._capture_channels > 1 and arr.size >= self._capture_channels:
                n_frames = arr.size // self._capture_channels
                arr = arr[: n_frames * self._capture_channels].reshape(n_frames, self._capture_channels).mean(axis=1)
            pcm = np.clip(arr * 32767.0, -32768.0, 32767.0).astype(np.int16)
        elif self._capture_format == "int32":
            usable = len(raw) - (len(raw) % 4)
            if usable < 4:
                return
            arr = np.frombuffer(raw[:usable], dtype=np.int32).astype(np.float32) / 65536.0
            if self._capture_channels > 1 and arr.size >= self._capture_channels:
                n_frames = arr.size // self._capture_channels
                arr = arr[: n_frames * self._capture_channels].reshape(n_frames, self._capture_channels).mean(axis=1)
            pcm = np.clip(arr, -32768.0, 32767.0).astype(np.int16)
        elif self._capture_format == "uint8":
            arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) * 256.0
            if self._capture_channels > 1 and arr.size >= self._capture_channels:
                n_frames = arr.size // self._capture_channels
                arr = arr[: n_frames * self._capture_channels].reshape(n_frames, self._capture_channels).mean(axis=1)
            pcm = np.clip(arr, -32768.0, 32767.0).astype(np.int16)
        else:
            usable = len(raw) - (len(raw) % 2)
            if usable < 2:
                return
            arr = np.frombuffer(raw[:usable], dtype=np.int16)
            if self._capture_channels > 1 and arr.size >= self._capture_channels:
                n_frames = arr.size // self._capture_channels
                arr = arr[: n_frames * self._capture_channels].reshape(n_frames, self._capture_channels).mean(axis=1).astype(np.int16)
            pcm = arr.copy()
        if pcm.size > 0:
            self.feed_pcm(pcm)

    def feed_pcm(self, pcm_i16: np.ndarray, now: float | None = None) -> dict:
        now_m = time.monotonic() if now is None else float(now)
        with self._lock:
            if self.suppressed:
                self._snapshot.update({"rms": 0.0, "energy": 0.0, "voice_active": False, "updated_at": now_m})
                return dict(self._snapshot)
            info = analyze_pcm_frame(pcm_i16, vad_threshold=self.vad_threshold)
            self._snapshot.update({
                "rms": info["rms"],
                "energy": info["energy"],
                "voice_active": info["voice_active"],
                "tone": info["tone"],
                "updated_at": now_m,
            })
            if self.mode == "push_to_talk":
                if self._ptt_active:
                    self._speech_chunks.append(np.asarray(pcm_i16, dtype=np.int16))
                return dict(self._snapshot)

            if info["voice_active"]:
                if not self._in_speech:
                    self._in_speech = True
                    self._speech_started_at = now_m
                    self._speech_chunks = []
                self._last_voice_at = now_m
                self._speech_chunks.append(np.asarray(pcm_i16, dtype=np.int16))
                if (now_m - self._speech_started_at) >= 7.5:
                    pcm = np.concatenate(self._speech_chunks)
                    self._speech_chunks.clear()
                    self._in_speech = False
                    self._dispatch_utterance(pcm)
            elif self._in_speech:
                self._speech_chunks.append(np.asarray(pcm_i16, dtype=np.int16))
                if (now_m - self._last_voice_at) >= 0.85:
                    dur = now_m - self._speech_started_at
                    pcm = np.concatenate(self._speech_chunks) if self._speech_chunks else np.zeros(0, dtype=np.int16)
                    self._speech_chunks.clear()
                    self._in_speech = False
                    if dur >= 0.35 and pcm.size >= int(self.sample_rate * 0.25):
                        self._dispatch_utterance(pcm)
            return dict(self._snapshot)

    def _dispatch_utterance(self, pcm_i16: np.ndarray):
        cb = self._on_utterance
        if callable(cb):
            sr = self.sample_rate
            threading.Thread(target=cb, args=(pcm_i16, sr), daemon=True).start()

    def snapshot(self) -> dict:
        with self._lock:
            snap = dict(self._snapshot)
            snap["available_inputs"] = [d["name"] for d in list_qt_audio_inputs()]
            return snap
