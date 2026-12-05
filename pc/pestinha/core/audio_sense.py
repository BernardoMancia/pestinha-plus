from __future__ import annotations

import math
from collections import deque


NOISE_FLOOR = 0.008
ACTIVE_THRESHOLD = 0.015
BEAT_MIN_LEVEL = 0.20
BEAT_DELTA = 0.11
BEAT_COOLDOWN_S = 0.22
SPIKE_PEAK = 0.78
SPIKE_QUIET_BASE = 0.08
SPIKE_COOLDOWN_S = 4.5


def perceptual_level(peak: float, sensitivity: float = 1.0) -> float:
    p = max(0.0, float(peak))
    if p < NOISE_FLOOR:
        return 0.0
    sens = max(0.25, min(3.0, float(sensitivity)))
    scaled = min(1.5, p * sens)
    val = (scaled ** 0.65) * 1.12
    return max(0.0, min(1.0, val))


class AudioAnalyzer:
    def __init__(self, sensitivity: float = 1.0, enabled_ids: list[str] | set[str] | None = None):
        self.sensitivity = max(0.25, min(3.0, float(sensitivity)))
        self.enabled_ids: set[str] | None = set(enabled_ids) if enabled_ids else None
        self.level = 0.0
        self.raw_peak = 0.0
        self.beat = 0.0
        self.groove = 0.0
        self.bpm = 0.0
        self.active_device = ""
        self.active_count = 0
        self.total_devices = 0
        self.devices: list[dict] = []
        self._ema_fast = 0.0
        self._ema_slow = 0.0
        self._beat_times: deque[float] = deque(maxlen=12)
        self._last_beat_t = -10.0
        self._last_spike_t = -10.0
        self._sound_streak = 0.0

    def set_sensitivity(self, sensitivity: float):
        self.sensitivity = max(0.25, min(3.0, float(sensitivity)))

    def set_enabled_ids(self, ids: list[str] | set[str] | None):
        self.enabled_ids = set(ids) if ids else None

    def reset(self):
        self.level = 0.0
        self.raw_peak = 0.0
        self.beat = 0.0
        self.groove = 0.0
        self.bpm = 0.0
        self.active_device = ""
        self.active_count = 0
        self._ema_fast = 0.0
        self._ema_slow = 0.0
        self._beat_times.clear()
        self._sound_streak = 0.0

    def update(
        self,
        devices: list[dict],
        dt: float,
        now: float,
        suppress_self: bool = False,
    ) -> dict:
        dt = max(0.001, min(0.5, float(dt)))
        filtered: list[dict] = []
        best_peak = 0.0
        best_name = ""
        active_cnt = 0

        for d in devices or ():
            dev_id = str(d.get("id", ""))
            name = str(d.get("name", "Saída"))
            peak = max(0.0, min(1.0, float(d.get("peak", 0.0) or 0.0)))
            selected = self.enabled_ids is None or dev_id in self.enabled_ids
            is_active = selected and peak >= ACTIVE_THRESHOLD
            if selected:
                if is_active:
                    active_cnt += 1
                if peak > best_peak:
                    best_peak = peak
                    best_name = name
            filtered.append({
                "id": dev_id,
                "name": name,
                "peak": peak,
                "level": perceptual_level(peak, self.sensitivity),
                "is_default": bool(d.get("is_default", False)),
                "selected": selected,
                "active": is_active,
            })

        self.devices = filtered
        self.total_devices = len(filtered)
        self.active_count = active_cnt
        self.active_device = best_name if best_peak >= ACTIVE_THRESHOLD else ""
        self.raw_peak = best_peak

        if suppress_self:
            self.beat = max(0.0, self.beat * math.exp(-dt / 0.18))
            return self.state(beat_hit=False, loud_spike=False)

        inst_level = perceptual_level(best_peak, self.sensitivity)
        alpha_up = 1.0 - math.exp(-dt / 0.06)
        alpha_dn = 1.0 - math.exp(-dt / 0.25)
        alpha = alpha_up if inst_level >= self.level else alpha_dn
        self.level += (inst_level - self.level) * alpha

        self._ema_fast += (inst_level - self._ema_fast) * (1.0 - math.exp(-dt / 0.12))
        prev_slow = self._ema_slow
        self._ema_slow += (inst_level - self._ema_slow) * (1.0 - math.exp(-dt / 1.4))

        beat_hit = False
        if (
            inst_level >= BEAT_MIN_LEVEL
            and (inst_level - prev_slow) >= BEAT_DELTA
            and (now - self._last_beat_t) >= BEAT_COOLDOWN_S
        ):
            beat_hit = True
            self._last_beat_t = now
            self._beat_times.append(now)
            self.beat = min(1.0, max(self.beat, 0.55 + 0.45 * inst_level))
        else:
            self.beat = max(0.0, self.beat * math.exp(-dt / 0.16))

        loud_spike = False
        if (
            best_peak >= SPIKE_PEAK
            and prev_slow <= SPIKE_QUIET_BASE
            and (now - self._last_spike_t) >= SPIKE_COOLDOWN_S
        ):
            loud_spike = True
            self._last_spike_t = now

        if self.level >= 0.14:
            self._sound_streak = min(30.0, self._sound_streak + dt)
            target_groove = min(1.0, self.level * 0.85 + min(0.35, self._sound_streak / 12.0))
            self.groove += (target_groove - self.groove) * (1.0 - math.exp(-dt / 1.5))
        else:
            self._sound_streak = max(0.0, self._sound_streak - dt * 2.0)
            self.groove = max(0.0, self.groove * math.exp(-dt / 2.2))

        while self._beat_times and (now - self._beat_times[0]) > 8.0:
            self._beat_times.popleft()
        if len(self._beat_times) >= 3:
            intervals = [
                b - a for a, b in zip(self._beat_times, list(self._beat_times)[1:])
                if 0.24 <= (b - a) <= 1.6
            ]
            if intervals:
                avg_iv = sum(intervals) / len(intervals)
                self.bpm = round(max(45.0, min(200.0, 60.0 / avg_iv)), 1)
            else:
                self.bpm = 0.0
        elif self.groove < 0.15:
            self.bpm = 0.0

        return self.state(beat_hit=beat_hit, loud_spike=loud_spike)

    def state(self, beat_hit: bool = False, loud_spike: bool = False) -> dict:
        return {
            "level": self.level,
            "raw_peak": self.raw_peak,
            "beat": self.beat,
            "beat_hit": beat_hit,
            "groove": self.groove,
            "bpm": self.bpm,
            "loud_spike": loud_spike,
            "active_device": self.active_device,
            "active_count": self.active_count,
            "total_devices": self.total_devices,
            "devices": list(self.devices),
        }
