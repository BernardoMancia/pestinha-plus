from __future__ import annotations

import math
import random

import numpy as np

MUSIC_STYLES: dict[str, dict] = {
    "lofi": {
        "nome": "Lo-Fi Relax",
        "bpm": 78,
        "scale": [261.63, 293.66, 311.13, 349.23, 392.00, 440.00, 466.16, 523.25],
        "wave": "sine",
        "swing": 0.08,
    },
    "chiptune": {
        "nome": "Chiptune 8-Bit",
        "bpm": 134,
        "scale": [261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33, 659.25],
        "wave": "square",
        "swing": 0.0,
    },
    "synthwave": {
        "nome": "Synthwave Neon",
        "bpm": 112,
        "scale": [220.00, 246.94, 261.63, 293.66, 329.63, 349.23, 392.00, 440.00],
        "wave": "saw",
        "swing": 0.02,
    },
    "ambiente": {
        "nome": "Ambiente Cósmico",
        "bpm": 66,
        "scale": [261.63, 293.66, 329.63, 392.00, 493.88, 523.25, 587.33, 659.25],
        "wave": "pad",
        "swing": 0.0,
    },
    "animado": {
        "nome": "Pop Animado",
        "bpm": 124,
        "scale": [293.66, 329.63, 369.99, 440.00, 493.88, 587.33, 659.25, 739.99],
        "wave": "tri",
        "swing": 0.04,
    },
    "jazz_calmo": {
        "nome": "Jazz Noturno",
        "bpm": 86,
        "scale": [261.63, 293.66, 311.13, 349.23, 392.00, 440.00, 493.88, 523.25],
        "wave": "warm",
        "swing": 0.12,
    },
}

EMOTION_TO_STYLE: dict[str, str] = {
    "observando": "lofi",
    "contente": "lofi",
    "feliz": "animado",
    "curioso": "chiptune",
    "bravo": "synthwave",
    "triste": "ambiente",
    "assustado": "synthwave",
    "dramatico": "synthwave",
    "dormindo": "ambiente",
    "apaixonado": "jazz_calmo",
    "empolgado": "animado",
    "sarcastico": "jazz_calmo",
    "entediado": "lofi",
    "orgulhoso": "animado",
    "confuso": "chiptune",
    "envergonhado": "lofi",
    "inspirado": "synthwave",
    "travesso": "chiptune",
}


def pick_style_for_mood(mood: str = "observando", preferred_style: str = "") -> str:
    pref = str(preferred_style or "").strip().lower()
    if pref in MUSIC_STYLES:
        return pref
    return EMOTION_TO_STYLE.get(str(mood or "observando").strip().lower(), "lofi")


def _osc(wave_kind: str, phase: np.ndarray) -> np.ndarray:
    if wave_kind == "square":
        return np.sign(np.sin(phase)).astype(np.float32) * 0.55
    if wave_kind == "saw":
        frac = (phase / (2.0 * math.pi)) % 1.0
        return ((2.0 * frac - 1.0) * 0.60).astype(np.float32)
    if wave_kind == "tri":
        frac = (phase / (2.0 * math.pi)) % 1.0
        return ((2.0 * np.abs(2.0 * frac - 1.0) - 1.0) * 0.72).astype(np.float32)
    if wave_kind == "pad":
        return (0.65 * np.sin(phase) + 0.25 * np.sin(phase * 2.0) + 0.10 * np.sin(phase * 0.5)).astype(np.float32)
    if wave_kind == "warm":
        return np.tanh(1.3 * np.sin(phase) + 0.35 * np.sin(phase * 2.0)).astype(np.float32) * 0.75
    return (0.80 * np.sin(phase) + 0.20 * np.sin(phase * 2.0)).astype(np.float32)


def compose_polyphonic_track(
    *,
    style: str = "",
    mood: str = "feliz",
    bars: int = 4,
    sample_rate: int = 22050,
    seed: int | None = None,
    title: str = "",
) -> dict:
    st_key = pick_style_for_mood(mood, style)
    meta = MUSIC_STYLES[st_key]
    rng = random.Random(seed if seed is not None else random.randint(1, 999999))
    sr = max(11025, int(sample_rate))
    bpm = int(meta["bpm"])
    scale = list(meta["scale"])
    wave_kind = str(meta["wave"])
    n_bars = max(2, min(8, int(bars)))
    steps_per_bar = 8
    total_steps = n_bars * steps_per_bar
    step_s = (60.0 / float(bpm)) / 2.0
    total_s = total_steps * step_s
    total_samples = max(sr, int(round(total_s * sr)))
    mix = np.zeros(total_samples, dtype=np.float32)

    chord_roots = [0, 3, 4, 2] if st_key in ("lofi", "jazz_calmo", "ambiente") else [0, 4, 5, 3]
    melody_notes: list[tuple[float, float]] = []

    for bar in range(n_bars):
        root_idx = chord_roots[bar % len(chord_roots)] % len(scale)
        bar_start = int(round(bar * steps_per_bar * step_s * sr))
        bar_len = min(total_samples - bar_start, int(round(steps_per_bar * step_s * sr)))
        if bar_len <= 0:
            continue
        t_bar = np.arange(bar_len, dtype=np.float32) / float(sr)
        atk = np.minimum(1.0, t_bar / 0.08)
        rel = np.minimum(1.0, (bar_len / float(sr) - t_bar) / 0.14)
        pad_env = np.maximum(0.0, np.minimum(atk, rel))
        chord_sig = np.zeros(bar_len, dtype=np.float32)
        for deg in (0, 2, 4):
            f_ch = scale[(root_idx + deg) % len(scale)] * 0.5
            chord_sig += _osc("pad" if st_key in ("lofi", "ambiente") else wave_kind, 2.0 * math.pi * f_ch * t_bar)
        mix[bar_start:bar_start + bar_len] += chord_sig * pad_env * 0.14

        f_bass = scale[root_idx] * 0.25
        for beat in range(4):
            b_start = bar_start + int(round(beat * 2 * step_s * sr))
            b_len = min(total_samples - b_start, int(round(step_s * 1.6 * sr)))
            if b_len <= 0:
                continue
            tb = np.arange(b_len, dtype=np.float32) / float(sr)
            b_env = np.exp(-tb * 4.5).astype(np.float32)
            mix[b_start:b_start + b_len] += np.sin(2.0 * math.pi * f_bass * tb).astype(np.float32) * b_env * 0.28

            if st_key != "ambiente":
                k_len = min(total_samples - b_start, int(sr * 0.11))
                tk = np.arange(k_len, dtype=np.float32) / float(sr)
                if beat in (0, 2):
                    f_kick = 125.0 * np.exp(-tk * 26.0) + 42.0
                    kick = np.sin(2.0 * math.pi * np.cumsum(f_kick) / float(sr)) * np.exp(-tk * 22.0)
                    mix[b_start:b_start + k_len] += kick.astype(np.float32) * 0.26
                else:
                    n_rng = np.random.default_rng(bar * 10 + beat)
                    snare = n_rng.standard_normal(k_len).astype(np.float32) * np.exp(-tk * 30.0)
                    mix[b_start:b_start + k_len] += snare * 0.14

        for st in range(steps_per_bar):
            if rng.random() < 0.22:
                continue
            idx = (root_idx + rng.choice([0, 1, 2, 3, 4, 5, 7])) % len(scale)
            f_mel = scale[idx] * (2.0 if st_key == "chiptune" and rng.random() < 0.35 else 1.0)
            s0 = bar_start + int(round(st * step_s * sr))
            dur_steps = rng.choice([1, 1, 2])
            s_len = min(total_samples - s0, int(round(step_s * dur_steps * 0.92 * sr)))
            if s_len <= 16:
                continue
            tm = np.arange(s_len, dtype=np.float32) / float(sr)
            m_env = np.minimum(1.0, tm / 0.015) * np.exp(-tm * 3.8)
            mix[s0:s0 + s_len] += _osc(wave_kind, 2.0 * math.pi * f_mel * tm) * m_env.astype(np.float32) * 0.28
            melody_notes.append((round(f_mel, 2), round(step_s * dur_steps, 3)))

    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 0.88:
        mix = mix * (0.88 / peak)
    pcm = np.clip(mix * 32767.0, -32768.0, 32767.0).astype(np.int16)
    track_title = str(title or "").strip() or f"Faixa {meta['nome']} ({mood})"
    return {
        "title": track_title,
        "style": st_key,
        "style_name": meta["nome"],
        "mood": mood,
        "bpm": bpm,
        "sample_rate": sr,
        "duration_s": round(pcm.size / float(sr), 2),
        "pcm_i16": pcm,
        "notes": melody_notes[:32],
    }
