from __future__ import annotations

from contextlib import contextmanager
import threading
import time

from ..core.cuda_brain_backend import CUDABrainBackend
from ..plataforma.cuda_loader import probe_cuda_backend, query_gpu_telemetry

GAME_PROCESS_HINTS = (
    "steamwebhelper",
    "eldenring",
    "cyberpunk2077",
    "gta5",
    "valorant",
    "cs2",
    "dota2",
    "fortnite",
    "r5apex",
    "overwatch",
    "minecraft",
    "league of legends",
    "baldursgate",
    "helldivers",
    "witcher3",
    "reddead",
    "unreal",
    "unityplayer",
)


class VRAMOrchestrator:
    def __init__(
        self,
        cuda_backend: CUDABrainBackend,
        *,
        telemetry_fn=None,
        probe_fn=None,
        game_return_cooldown_s: float = 25.0,
        llm_return_cooldown_s: float = 20.0,
        min_free_vram_activate_mb: float = 6500.0,
        pressure_vram_mb: float = 2200.0,
        game_gpu_util_pct: float = 65.0,
    ):
        self.backend = cuda_backend
        self._telemetry_fn = telemetry_fn or query_gpu_telemetry
        self._probe_fn = probe_fn or probe_cuda_backend
        self.game_return_cooldown_s = max(1.0, float(game_return_cooldown_s))
        self.llm_return_cooldown_s = max(1.0, float(llm_return_cooldown_s))
        self.min_free_vram_activate_mb = float(min_free_vram_activate_mb)
        self.pressure_vram_mb = float(pressure_vram_mb)
        self.game_gpu_util_pct = float(game_gpu_util_pct)

        self._lock = threading.RLock()
        self.mode = "CPU_FALLBACK"
        self.enabled = True
        self.game_mode_guard_enabled = True
        self._last_game_at = 0.0
        self._last_llm_at = 0.0
        self._llm_active = 0
        self._last_probe: dict = {}
        self._last_telemetry: dict = {}
        self._last_reason = "Inicializando orquestrador de VRAM"
        self.transitions: list[dict] = []

    def _record_mode(self, new_mode: str, reason: str, now: float):
        if new_mode != self.mode:
            prev = self.mode
            self.mode = new_mode
            self._last_reason = reason
            self.transitions.append({
                "ts": round(time.time(), 2),
                "from": prev,
                "to": new_mode,
                "reason": reason,
            })
            if len(self.transitions) > 40:
                self.transitions = self.transitions[-40:]
        else:
            self._last_reason = reason

    def is_game_pressure(
        self,
        *,
        fullscreen: bool = False,
        activity: str = "IDLE",
        active_process: str = "",
        telemetry: dict | None = None,
    ) -> tuple[bool, str]:
        if not self.game_mode_guard_enabled:
            return False, ""
        act = str(activity or "IDLE").upper()
        proc = str(active_process or "").lower()
        if fullscreen:
            return True, "Tela cheia detectada (Game Mode Guard)"
        if act in ("GAMING", "GAME"):
            return True, "Atividade de jogo detectada (Game Mode Guard)"
        if proc and any(h in proc for h in GAME_PROCESS_HINTS):
            return True, f"Processo 3D/Jogo ativo ({proc})"
        tel = telemetry or self._last_telemetry or {}
        if tel.get("available"):
            free_mb = float(tel.get("free_mb", 0.0) or 0.0)
            gpu_pct = float(tel.get("gpu_util_pct", 0.0) or 0.0)
            if free_mb > 0.0 and free_mb < self.pressure_vram_mb:
                return True, f"VRAM livre baixa ({free_mb:.0f} MB < {self.pressure_vram_mb:.0f} MB)"
            if gpu_pct > self.game_gpu_util_pct and not self.backend.gpu_active:
                return True, f"Uso de GPU elevado ({gpu_pct:.0f}%)"
        return False, ""

    def evaluate(
        self,
        *,
        fullscreen: bool = False,
        activity: str = "IDLE",
        active_process: str = "",
        now: float | None = None,
    ) -> dict:
        now_m = time.monotonic() if now is None else float(now)
        with self._lock:
            tel = dict(self._telemetry_fn() or {})
            self._last_telemetry = tel
            if not self.enabled or not tel.get("available"):
                if self.backend.gpu_active:
                    self.backend.release_vram()
                self._record_mode("CPU_FALLBACK", "GPU CUDA desativada ou indisponível", now_m)
                return self.snapshot()

            in_game, game_reason = self.is_game_pressure(
                fullscreen=fullscreen,
                activity=activity,
                active_process=active_process,
                telemetry=tel,
            )
            if in_game:
                self._last_game_at = now_m
                if self.backend.gpu_active:
                    rel_ms = self.backend.release_vram()
                    game_reason = f"{game_reason} · VRAM liberada em {rel_ms:.1f} ms"
                self._record_mode("GAME_GUARD_CPU", game_reason, now_m)
                return self.snapshot()

            if self._llm_active > 0:
                if self.backend.gpu_active and float(tel.get("free_mb", 0.0) or 0.0) < 6200.0:
                    self.backend.release_vram()
                self._record_mode("HYBRID_LLM_GPU", "qwen3 em inferência — priorizando VRAM para LLM", now_m)
                return self.snapshot()

            if self._last_game_at > 0.0 and (now_m - self._last_game_at) < self.game_return_cooldown_s:
                rem = self.game_return_cooldown_s - (now_m - self._last_game_at)
                self._record_mode("GAME_GUARD_CPU", f"Aguardando estabilidade pós-jogo ({rem:.0f}s)", now_m)
                return self.snapshot()

            if self._last_llm_at > 0.0 and (now_m - self._last_llm_at) < self.llm_return_cooldown_s:
                rem = self.llm_return_cooldown_s - (now_m - self._last_llm_at)
                self._record_mode("HYBRID_LLM_GPU", f"Córtex LLM aquecido — retornando GPU neural em {rem:.0f}s", now_m)
                return self.snapshot()

            free_mb = float(tel.get("free_mb", 0.0) or 0.0)
            if not self.backend.gpu_active:
                if not self._last_probe:
                    self._last_probe = dict(self._probe_fn() or {})
                if not self._last_probe.get("cuda_ready"):
                    self._record_mode("CPU_FALLBACK", self._last_probe.get("detail", "Acelerador CUDA ausente"), now_m)
                    return self.snapshot()
                if free_mb >= self.min_free_vram_activate_mb:
                    self.backend.activate_gpu(free_vram_mb=free_mb)
                    if self.backend.gpu_active:
                        self._record_mode(
                            "EXTREME_GPU",
                            f"CUDA Extremo ativo: {self.backend.gpu_synapses:,} sinapses ({self.backend.gpu_vram_mb:.0f} MB VRAM)",
                            now_m,
                        )
                    else:
                        self._record_mode("CPU_FALLBACK", self.backend.last_error or "Falha ao ativar GPU", now_m)
                else:
                    self._record_mode("CPU_FALLBACK", f"Aguardando VRAM livre ({free_mb:.0f} MB)", now_m)
            else:
                self._record_mode(
                    "EXTREME_GPU",
                    f"CUDA Extremo estável ({self.backend.gpu_synapses:,} sinapses · {free_mb:.0f} MB livres)",
                    now_m,
                )
            return self.snapshot()

    def refresh_probe(self) -> dict:
        with self._lock:
            self._last_probe = dict(self._probe_fn() or {})
            return dict(self._last_probe)

    @contextmanager
    def acquire_llm_slot(self, now: float | None = None):
        now_m = time.monotonic() if now is None else float(now)
        with self._lock:
            self._llm_active += 1
            tel = dict(self._telemetry_fn() or {})
            self._last_telemetry = tel
            if self.backend.gpu_active and float(tel.get("free_mb", 0.0) or 0.0) < 6200.0:
                self.backend.release_vram()
            self._record_mode("HYBRID_LLM_GPU", "Inferência ativa no Córtex LLM (qwen3)", now_m)
        try:
            yield
        finally:
            with self._lock:
                self._llm_active = max(0, self._llm_active - 1)
                self._last_llm_at = time.monotonic() if now is None else float(now)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "mode": self.mode,
                "reason": self._last_reason,
                "enabled": self.enabled,
                "game_mode_guard": self.game_mode_guard_enabled,
                "gpu_active": bool(self.backend.gpu_active),
                "gpu_backend": self.backend.backend_name,
                "gpu_neurons": int(self.backend.gpu_neurons),
                "gpu_synapses": int(self.backend.gpu_synapses),
                "gpu_vram_mb": float(self.backend.gpu_vram_mb),
                "last_step_ms": float(self.backend.last_step_ms),
                "last_release_ms": float(self.backend.last_release_ms),
                "telemetry": dict(self._last_telemetry),
                "transitions": list(self.transitions[-10:]),
            }
