from __future__ import annotations

import io
import math
import os
import struct
import sys
import time
import wave

SAMPLE_RATE = 22050


def synthesize_notes(notes: list[tuple[float, float, str]], volume: float = 0.35) -> bytes:
    vol = max(0.0, min(1.0, float(volume)))
    frames = bytearray()
    for freq, dur, wave_kind in notes:
        n_samples = max(1, int(SAMPLE_RATE * max(0.005, dur)))
        for i in range(n_samples):
            t = i / SAMPLE_RATE
            env = min(1.0, i / max(1, int(SAMPLE_RATE * 0.008))) * min(
                1.0, (n_samples - i) / max(1, int(SAMPLE_RATE * 0.02))
            )
            if freq <= 0:
                val = 0.0
            else:
                phase = (freq * t) % 1.0
                if wave_kind == "square":
                    val = 1.0 if phase < 0.5 else -1.0
                elif wave_kind == "triangle":
                    val = 4.0 * abs(phase - 0.5) - 1.0
                else:
                    val = math.sin(math.tau * freq * t)
            sample = int(max(-1.0, min(1.0, val * env * vol)) * 32767)
            frames.extend(struct.pack("<h", sample))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


RECIPES: dict[str, list[tuple[float, float, str]]] = {
    "caress": [(523.25, 0.06, "sine"), (659.25, 0.06, "sine"), (783.99, 0.10, "sine")],
    "poke": [(392.0, 0.05, "square"), (523.25, 0.06, "square")],
    "bounce": [(220.0, 0.04, "triangle"), (330.0, 0.05, "triangle")],
    "care": [(440.0, 0.07, "sine"), (554.37, 0.07, "sine"), (659.25, 0.12, "sine")],
    "brick": [(660.0, 0.045, "square"), (880.0, 0.055, "square")],
    "launch": [(240.0, 0.04, "triangle"), (360.0, 0.05, "triangle"), (520.0, 0.07, "triangle")],
    "protest": [(196.0, 0.09, "square"), (164.81, 0.12, "square")],
    "win": [(523.25, 0.08, "square"), (659.25, 0.08, "square"), (783.99, 0.08, "square"), (1046.5, 0.18, "square")],
    "achievement": [(587.33, 0.07, "sine"), (739.99, 0.07, "sine"), (880.0, 0.08, "sine"), (1174.66, 0.18, "sine")],
    "portal": [(300.0, 0.05, "sine"), (450.0, 0.05, "sine"), (675.0, 0.06, "sine"), (980.0, 0.10, "sine")],
    "alert": [(880.0, 0.08, "sine"), (0.0, 0.04, "sine"), (880.0, 0.10, "sine")],
    "dance": [
        (523.25, 0.07, "square"), (659.25, 0.07, "square"), (783.99, 0.07, "square"),
        (659.25, 0.07, "square"), (880.0, 0.09, "square"), (783.99, 0.09, "square"),
        (1046.5, 0.14, "square"),
    ],
    "ninja": [(720.0, 0.04, "triangle"), (420.0, 0.05, "triangle"), (240.0, 0.07, "sine")],
    "drama": [(392.0, 0.10, "sine"), (369.99, 0.10, "sine"), (349.23, 0.12, "sine"), (329.63, 0.18, "sine")],
    "bug_hit": [(587.33, 0.035, "square"), (987.77, 0.055, "square")],
    "cheat": [(311.13, 0.07, "square"), (466.16, 0.07, "square"), (311.13, 0.09, "square")],
    "roulette": [(392.0, 0.04, "triangle"), (440.0, 0.04, "triangle"), (523.25, 0.04, "triangle"), (659.25, 0.05, "triangle"), (783.99, 0.09, "square")],
    "quiz_ok": [(523.25, 0.06, "sine"), (659.25, 0.06, "sine"), (1046.5, 0.12, "sine")],
    "jetpack": [(165.0, 0.05, "triangle"), (240.0, 0.055, "square"), (350.0, 0.065, "triangle"), (490.0, 0.09, "sine")],
}


class SoundEngine:

    def __init__(self, enabled: bool = True, volume: float = 0.35):
        self.enabled = bool(enabled)
        self.volume = max(0.0, min(1.0, float(volume)))
        self._cache: dict[tuple[str, int], bytes] = {}
        self._offscreen = os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen"
        self._playing_until = 0.0

    def is_playing(self, now: float | None = None) -> bool:
        t = time.monotonic() if now is None else now
        return t < self._playing_until

    def set_volume(self, volume: float):
        self.volume = max(0.0, min(1.0, float(volume)))

    def get_wav(self, sound_name: str) -> bytes:
        recipe = RECIPES.get(sound_name)
        if not recipe:
            return b""
        vol_bucket = int(round(self.volume * 20))
        key = (sound_name, vol_bucket)
        if key not in self._cache:
            self._cache[key] = synthesize_notes(recipe, self.volume)
        return self._cache[key]

    def play(self, sound_name: str) -> bool:
        if not self.enabled or self.volume <= 0.01 or self._offscreen:
            return False
        wav_bytes = self.get_wav(sound_name)
        if not wav_bytes:
            return False
        if sys.platform == "win32":
            try:
                import winsound
                recipe = RECIPES.get(sound_name) or []
                total_dur = sum(float(d) for _, d, _ in recipe)
                self._playing_until = time.monotonic() + total_dur + 0.18
                winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                return True
            except Exception:
                return False
        return False
