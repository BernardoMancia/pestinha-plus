from __future__ import annotations

import gc
import math
import threading
import time

import numpy as np

from .nervous_system import LIFBrain, NEUROMODULATORS

_CUPY_SPIKE_PROP_SRC = r"""
extern "C" __global__
void lif_csr_prop_i8(
    const int* __restrict__ active_idx,
    const int n_active,
    const int* __restrict__ indptr,
    const int* __restrict__ indices,
    const signed char* __restrict__ weights_i8,
    const float* __restrict__ row_scale,
    float* __restrict__ v,
    const int n_lif
) {
    int a = blockIdx.x;
    if (a >= n_active) return;
    int pre = active_idx[a];
    int start = indptr[pre];
    int end = indptr[pre + 1];
    float sc = row_scale[pre];
    for (int e = start + threadIdx.x; e < end; e += blockDim.x) {
        int col = indices[e];
        if (col >= 0 && col < n_lif) {
            float dw = ((float)weights_i8[e]) * sc;
            atomicAdd(&v[col], dw);
        }
    }
}
"""

_CUPY_LIF_UPDATE_SRC = r"""
extern "C" __global__
void lif_update_kernel(
    float* __restrict__ v,
    float* __restrict__ a,
    short* __restrict__ ref,
    const float* __restrict__ decay,
    const float* __restrict__ adapt_b,
    const float* __restrict__ adapt_decay,
    const float* __restrict__ noise,
    unsigned char* __restrict__ fired,
    const int n_lif
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n_lif) return;
    float vi = v[i] * decay[i] + noise[i];
    short ri = ref[i];
    if (ri > 0) {
        vi = 0.0f;
        ref[i] = ri - 1;
    }
    if (vi < -0.5f) vi = -0.5f;
    float ai = a[i];
    float thr = 1.0f + ai;
    ai *= adapt_decay[i];
    if (vi >= thr) {
        vi = 0.0f;
        ref[i] = 3;
        ai += adapt_b[i];
        fired[i] = 1;
    } else {
        fired[i] = 0;
    }
    v[i] = vi;
    a[i] = ai;
}
"""


class CUDABrainBackend:
    def __init__(
        self,
        cpu_brain: LIFBrain | None = None,
        *,
        seed: int = 7,
        target_neurons: int = 65536,
        target_synapses: int = 280_000_000,
        native_driver_factory=None,
    ):
        self.cpu_brain = cpu_brain if cpu_brain is not None else LIFBrain(seed=seed, scale_profile="pc")
        self.seed = int(self.cpu_brain.seed)
        self.target_neurons = max(8192, int(target_neurons))
        self.target_synapses = max(10_000_000, int(target_synapses))
        self._native_driver_factory = native_driver_factory
        self._native_drv = None
        self._lock = threading.RLock()
        self.backend_name = "cpu"
        self.gpu_active = False
        self.gpu_neurons = 0
        self.gpu_synapses = 0
        self.gpu_vram_mb = 0.0
        self.last_step_ms = 0.0
        self.last_release_ms = 0.0
        self.last_error = ""
        self._cp = None
        self._torch = None
        self._gpu_state: dict = {}
        self._k_prop = None
        self._k_upd = None

    def calibrate_synapse_budget(self, free_vram_mb: float) -> tuple[int, int]:
        avail = max(0.0, float(free_vram_mb))
        if avail < 2600.0:
            return 0, 0
        usable_mb = min(5200.0, max(1200.0, (avail - 2000.0) * 0.65))
        bytes_per_syn = 5.2
        max_syn = int((usable_mb * 1024.0 * 1024.0) / bytes_per_syn)
        syn = max(80_000_000, min(320_000_000, min(self.target_synapses, max_syn)))
        neurons = self.target_neurons
        deg = max(512, syn // neurons)
        syn = neurons * deg
        return neurons, syn

    def activate_gpu(self, free_vram_mb: float = 8500.0) -> dict:
        with self._lock:
            if self.gpu_active:
                return self.status()
            neurons, syn = self.calibrate_synapse_budget(free_vram_mb)
            if neurons <= 0 or syn <= 0:
                self.last_error = "VRAM livre insuficiente para modo CUDA Extremo."
                return self.status()
            t0 = time.perf_counter()
            if self._try_init_native(neurons, syn):
                self.gpu_active = True
                self.backend_name = "nvrtc"
                self.gpu_neurons = int(self._native_drv.neurons)
                self.gpu_synapses = int(self._native_drv.synapses)
                self.gpu_vram_mb = float(self._native_drv.vram_mb)
                self.last_error = ""
                return {**self.status(), "init_ms": round((time.perf_counter() - t0) * 1000.0, 1)}
            if self._try_init_cupy(neurons, syn):
                self.gpu_active = True
                self.backend_name = "cupy"
                self.gpu_neurons = neurons
                self.gpu_synapses = syn
                self.gpu_vram_mb = round((syn * 5 + neurons * 48) / (1024.0 * 1024.0), 1)
                self.last_error = ""
                return {**self.status(), "init_ms": round((time.perf_counter() - t0) * 1000.0, 1)}
            if self._try_init_torch(neurons, syn):
                self.gpu_active = True
                self.backend_name = "torch"
                self.gpu_neurons = neurons
                self.gpu_synapses = syn
                self.gpu_vram_mb = round((syn * 5 + neurons * 48) / (1024.0 * 1024.0), 1)
                self.last_error = ""
                return {**self.status(), "init_ms": round((time.perf_counter() - t0) * 1000.0, 1)}
            self.gpu_active = False
            self.backend_name = "cpu"
            return self.status()

    def _try_init_native(self, neurons: int, syn: int) -> bool:
        if not callable(self._native_driver_factory):
            return False
        try:
            drv = self._native_driver_factory(self.seed)
            if drv is not None and drv.activate(neurons=neurons, synapses=syn):
                self._native_drv = drv
                return True
            if drv is not None and getattr(drv, "last_error", ""):
                self.last_error = str(drv.last_error)
            return False
        except Exception as err:
            self.last_error = f"CUDA Nativo indisponível: {err}"
            self._native_drv = None
            return False

    def _try_init_cupy(self, neurons: int, syn: int) -> bool:
        try:
            import cupy as cp
            if cp.cuda.runtime.getDeviceCount() <= 0:
                return False
            self._cp = cp
            deg = syn // neurons
            rs = cp.random.RandomState(self.seed)
            indptr = cp.arange(0, (neurons + 1) * deg, deg, dtype=cp.int32)
            indices = cp.empty(syn, dtype=cp.int32)
            weights_i8 = cp.empty(syn, dtype=cp.int8)
            chunk = 32_000_000
            for start in range(0, syn, chunk):
                end = min(syn, start + chunk)
                sz = end - start
                indices[start:end] = rs.randint(0, neurons, size=sz, dtype=cp.int32)
                weights_i8[start:end] = rs.randint(-96, 112, size=sz, dtype=cp.int8)
            row_scale = cp.full(neurons, 0.00028, dtype=cp.float32)
            v = cp.zeros(neurons, dtype=cp.float32)
            a = cp.zeros(neurons, dtype=cp.float32)
            ref = cp.zeros(neurons, dtype=cp.int16)
            decay = cp.full(neurons, math.exp(-1.0 / 35.0), dtype=cp.float32)
            adapt_b = cp.full(neurons, 0.018, dtype=cp.float32)
            adapt_decay = cp.full(neurons, math.exp(-1.0 / 2400.0), dtype=cp.float32)
            fired = cp.zeros(neurons, dtype=cp.uint8)
            self._k_prop = cp.RawKernel(_CUPY_SPIKE_PROP_SRC, "lif_csr_prop_i8")
            self._k_upd = cp.RawKernel(_CUPY_LIF_UPDATE_SRC, "lif_update_kernel")
            self._gpu_state = {
                "rs": rs,
                "indptr": indptr,
                "indices": indices,
                "weights_i8": weights_i8,
                "row_scale": row_scale,
                "v": v,
                "a": a,
                "ref": ref,
                "decay": decay,
                "adapt_b": adapt_b,
                "adapt_decay": adapt_decay,
                "fired": fired,
                "active_idx": cp.empty(0, dtype=cp.int32),
            }
            cp.cuda.Stream.null.synchronize()
            return True
        except Exception as err:
            self.last_error = f"CuPy indisponível: {err}"
            self._gpu_state.clear()
            return False

    def _try_init_torch(self, neurons: int, syn: int) -> bool:
        try:
            import torch
            if not torch.cuda.is_available():
                return False
            self._torch = torch
            dev = torch.device("cuda:0")
            gen = torch.Generator(device=dev)
            gen.manual_seed(self.seed)
            deg = syn // neurons
            indices = torch.randint(0, neurons, (syn,), dtype=torch.int32, device=dev, generator=gen)
            weights_i8 = torch.randint(-96, 112, (syn,), dtype=torch.int8, device=dev, generator=gen)
            v = torch.zeros(neurons, dtype=torch.float32, device=dev)
            a = torch.zeros(neurons, dtype=torch.float32, device=dev)
            ref = torch.zeros(neurons, dtype=torch.int16, device=dev)
            self._gpu_state = {
                "dev": dev,
                "deg": deg,
                "indices": indices,
                "weights_i8": weights_i8,
                "v": v,
                "a": a,
                "ref": ref,
                "decay": float(math.exp(-1.0 / 35.0)),
                "adapt_decay": float(math.exp(-1.0 / 2400.0)),
                "active_idx": torch.empty(0, dtype=torch.int64, device=dev),
            }
            torch.cuda.synchronize()
            return True
        except Exception as err:
            self.last_error = f"PyTorch CUDA indisponível: {err}"
            self._gpu_state.clear()
            return False

    def release_vram(self) -> float:
        with self._lock:
            t0 = time.perf_counter()
            if self._native_drv is not None:
                try:
                    self._native_drv.release()
                except Exception:
                    pass
                self._native_drv = None
            self._gpu_state.clear()
            self._k_prop = None
            self._k_upd = None
            self.gpu_active = False
            self.gpu_neurons = 0
            self.gpu_synapses = 0
            self.gpu_vram_mb = 0.0
            self.backend_name = "cpu"
            gc.collect()
            if self._cp is not None:
                try:
                    self._cp.cuda.Stream.null.synchronize()
                    self._cp.get_default_memory_pool().free_all_blocks()
                    self._cp.get_default_pinned_memory_pool().free_all_blocks()
                except Exception:
                    pass
            if self._torch is not None:
                try:
                    self._torch.cuda.synchronize()
                    self._torch.cuda.empty_cache()
                except Exception:
                    pass
            self.last_release_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return self.last_release_ms

    def step_gpu_cortex(self, dt_ms: int, sensory_drive: float = 0.25) -> float:
        with self._lock:
            if not self.gpu_active:
                return 0.0
            t0 = time.perf_counter()
            steps = max(1, min(100, int(round(dt_ms / 5.0))))
            drive = max(0.02, min(0.95, float(sensory_drive)))
            if self.backend_name == "nvrtc" and self._native_drv is not None:
                self.last_step_ms = float(self._native_drv.step(dt_ms, sensory_drive=drive))
                return self.last_step_ms
            if self.backend_name == "cupy" and self._cp is not None:
                cp = self._cp
                st = self._gpu_state
                n = self.gpu_neurons
                threads = 256
                blocks_upd = (n + threads - 1) // threads
                for _ in range(steps):
                    act = st["active_idx"]
                    n_act = int(act.size)
                    if n_act > 0:
                        self._k_prop(
                            (min(n_act, 2048),),
                            (256,),
                            (act, min(n_act, 2048), st["indptr"], st["indices"], st["weights_i8"], st["row_scale"], st["v"], n),
                        )
                    noise = st["rs"].normal(drive * 0.045, 0.032, size=n, dtype=cp.float32)
                    self._k_upd(
                        (blocks_upd,),
                        (threads,),
                        (st["v"], st["a"], st["ref"], st["decay"], st["adapt_b"], st["adapt_decay"], noise, st["fired"], n),
                    )
                    st["active_idx"] = cp.nonzero(st["fired"])[0].astype(cp.int32)
                cp.cuda.Stream.null.synchronize()
            elif self.backend_name == "torch" and self._torch is not None:
                torch = self._torch
                st = self._gpu_state
                n = self.gpu_neurons
                deg = st["deg"]
                v = st["v"]
                a = st["a"]
                ref = st["ref"]
                for _ in range(steps):
                    act = st["active_idx"]
                    if act.numel() > 0:
                        sel = act[:512]
                        offsets = torch.arange(deg, device=st["dev"], dtype=torch.int64)
                        flat_edges = (sel.unsqueeze(1) * deg + offsets.unsqueeze(0)).reshape(-1)
                        cols = st["indices"][flat_edges].to(torch.int64)
                        vals = st["weights_i8"][flat_edges].to(torch.float32) * 0.00028
                        v.index_add_(0, cols, vals)
                    v.mul_(st["decay"]).add_(torch.randn(n, device=st["dev"]) * 0.032 + drive * 0.045)
                    in_ref = ref > 0
                    v[in_ref] = 0.0
                    ref[in_ref] -= 1
                    v.clamp_(min=-0.5)
                    fired = v >= (1.0 + a)
                    a.mul_(st["adapt_decay"])
                    v[fired] = 0.0
                    ref[fired] = 3
                    a[fired] += 0.018
                    st["active_idx"] = torch.nonzero(fired, as_tuple=False).reshape(-1)
                torch.cuda.synchronize()
            self.last_step_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return self.last_step_ms

    def stimulate(self, intensities):
        self.cpu_brain.stimulate(intensities)

    def step(self, dt_ms):
        self.cpu_brain.step(dt_ms)
        if self.gpu_active:
            drive = float(np.mean(self.cpu_brain._levels)) if hasattr(self.cpu_brain, "_levels") else 0.25
            self.step_gpu_cortex(dt_ms, sensory_drive=drive)

    def learn(self, reward, dt_s, rate):
        self.cpu_brain.learn(reward, dt_s, rate)

    def motor_activity(self):
        return self.cpu_brain.motor_activity()

    def pool_rates(self):
        return self.cpu_brain.pool_rates()

    def neuromodulator_rates(self):
        return self.cpu_brain.neuromodulator_rates()

    def efficacy(self):
        return self.cpu_brain.efficacy()

    def consolidate_synapses(self, boost=1.12, prune_thresh=0.002):
        return self.cpu_brain.consolidate_synapses(boost=boost, prune_thresh=prune_thresh)

    def brain_stats(self):
        st = dict(self.cpu_brain.brain_stats())
        if self.gpu_active:
            st["cuda_active"] = True
            st["cuda_backend"] = self.backend_name
            st["cuda_neurons"] = int(self.gpu_neurons)
            st["cuda_synapses"] = int(self.gpu_synapses)
            st["cuda_vram_mb"] = float(self.gpu_vram_mb)
            st["cuda_step_ms"] = float(self.last_step_ms)
            st["effective_neurons"] = int(self.gpu_neurons)
            st["effective_synapses"] = int(self.gpu_synapses)
            st["scale_profile"] = "pc_cuda_extreme"
        else:
            st["cuda_active"] = False
            st["cuda_backend"] = "cpu"
            st["cuda_neurons"] = 0
            st["cuda_synapses"] = 0
            st["cuda_vram_mb"] = 0.0
            st["cuda_step_ms"] = 0.0
            st["effective_neurons"] = int(st.get("neurons", 0))
            st["effective_synapses"] = int(st.get("synapses", 0))
        return st

    def status(self) -> dict:
        return {
            "gpu_active": bool(self.gpu_active),
            "backend": self.backend_name,
            "gpu_neurons": int(self.gpu_neurons),
            "gpu_synapses": int(self.gpu_synapses),
            "gpu_vram_mb": float(self.gpu_vram_mb),
            "last_step_ms": float(self.last_step_ms),
            "last_release_ms": float(self.last_release_ms),
            "neuromodulators": len(NEUROMODULATORS),
            "last_error": self.last_error,
        }

    def snapshot(self):
        snap = self.cpu_brain.snapshot()
        snap["stats"] = self.brain_stats()
        return snap

    def describe(self):
        if self.gpu_active:
            n_fmt = f"{self.gpu_neurons:,}".replace(",", ".")
            s_fmt = f"{self.gpu_synapses:,}".replace(",", ".")
            return (
                f"Super Cérebro LIF v7 CUDA EXTREMO ({self.backend_name.upper()}) · "
                f"{n_fmt} neurônios, {s_fmt} sinapses em VRAM ({self.gpu_vram_mb:.0f} MB)"
            )
        return self.cpu_brain.describe()

    def save(self, path):
        self.cpu_brain.save(path)

    def load(self, path):
        return self.cpu_brain.load(path)
