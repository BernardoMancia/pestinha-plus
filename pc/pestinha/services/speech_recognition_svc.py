from __future__ import annotations

import threading
import unicodedata

import numpy as np

from ..plataforma.cuda_loader import attach_runtime_paths


def _norm_txt(text: str) -> str:
    raw = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(raw.lower().split())


def matches_wake_word(transcript: str, pet_name: str = "Pestinha") -> bool:
    clean = _norm_txt(transcript)
    if not clean:
        return False
    pet_norm = _norm_txt(pet_name)
    triggers = [t for t in (pet_norm, "pestinha", "ei pet", "oi pet", "fala pet") if t]
    return any(tok in clean for tok in triggers)


class LocalSpeechRecognitionService:
    def __init__(self, *, model_size: str = "tiny", language: str = "pt", vram_orchestrator=None):
        self.model_size = str(model_size or "tiny")
        self.language = str(language or "pt")
        self._vram_orchestrator = vram_orchestrator
        self._lock = threading.Lock()
        self._model = None
        self.backend_ready = False
        self.last_error = ""
        self.last_transcript = ""

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        attach_runtime_paths()
        try:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            self.backend_ready = True
            self.last_error = ""
            return self._model
        except Exception as err:
            self.backend_ready = False
            self.last_error = f"faster-whisper indisponível: {err}"
            return None

    def is_available(self) -> bool:
        attach_runtime_paths()
        try:
            import faster_whisper
            return faster_whisper is not None
        except Exception:
            return False

    def transcribe_pcm(self, pcm_i16: np.ndarray, sample_rate: int = 16000) -> dict:
        arr = np.asarray(pcm_i16, dtype=np.float32)
        if arr.size < 800:
            return {"ok": False, "text": "", "error": "Áudio muito curto"}
        if float(np.max(np.abs(arr))) > 1.0:
            arr = arr / 32768.0
        if int(sample_rate) != 16000 and arr.size > 16:
            new_len = max(16, int(round(arr.size * 16000.0 / float(sample_rate))))
            x_old = np.linspace(0.0, 1.0, arr.size, dtype=np.float32)
            x_new = np.linspace(0.0, 1.0, new_len, dtype=np.float32)
            arr = np.interp(x_new, x_old, arr).astype(np.float32)

        with self._lock:
            model = self._ensure_model()
            if model is None:
                return {"ok": False, "text": "", "error": self.last_error or "STT local não instalado"}
            try:
                segments, _info = model.transcribe(arr, language=self.language, beam_size=1, vad_filter=True)
                text = " ".join(str(seg.text or "").strip() for seg in segments).strip()
                self.last_transcript = text
                return {"ok": bool(text), "text": text, "error": ""}
            except Exception as err:
                self.last_error = str(err)
                return {"ok": False, "text": "", "error": str(err)}
