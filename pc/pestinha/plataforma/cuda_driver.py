from __future__ import annotations

import ctypes
from ctypes import POINTER, byref, c_char_p, c_float, c_int, c_size_t, c_uint, c_uint64, c_void_p
import math
import os
from pathlib import Path
import time

from .cuda_loader import attach_runtime_paths, default_runtime_dir

_CUDA_KERNEL_SRC = r"""
extern "C" __global__
void init_synapses_u16_i8(
    unsigned short* __restrict__ indices,
    signed char* __restrict__ weights,
    unsigned long long n_syn,
    unsigned int seed
) {
    unsigned long long idx = ((unsigned long long)blockIdx.x) * blockDim.x + threadIdx.x;
    unsigned long long stride = ((unsigned long long)gridDim.x) * blockDim.x;
    for (unsigned long long i = idx; i < n_syn; i += stride) {
        unsigned int x = (unsigned int)(i ^ ((unsigned long long)seed * 2654435761ULL));
        x ^= x >> 16;
        x *= 0x7feb352dU;
        x ^= x >> 15;
        x *= 0x846ca68bU;
        x ^= x >> 16;
        indices[i] = (unsigned short)(x & 0xFFFFU);
        signed char w = (signed char)(((int)((x >> 16) % 208U)) - 96);
        weights[i] = w;
    }
}

extern "C" __global__
void lif_csr_prop_u16_i8(
    const int* __restrict__ active_idx,
    const int n_active,
    const int deg,
    const unsigned short* __restrict__ indices,
    const signed char* __restrict__ weights,
    const float scale,
    float* __restrict__ v,
    const int n_lif
) {
    int a = blockIdx.x;
    if (a >= n_active) return;
    int pre = active_idx[a];
    unsigned long long start = ((unsigned long long)pre) * ((unsigned long long)deg);
    unsigned long long end = start + (unsigned long long)deg;
    for (unsigned long long e = start + threadIdx.x; e < end; e += blockDim.x) {
        int col = (int)indices[e];
        if (col < n_lif) {
            float dw = ((float)weights[e]) * scale;
            atomicAdd(&v[col], dw);
        }
    }
}

extern "C" __global__
void lif_update_and_collect(
    float* __restrict__ v,
    float* __restrict__ a,
    short* __restrict__ ref,
    const float decay,
    const float adapt_b,
    const float adapt_decay,
    const float drive_mean,
    const unsigned int step_seed,
    int* __restrict__ next_active,
    int* __restrict__ next_count,
    const int max_active,
    const int n_lif
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n_lif) return;

    unsigned int x = (unsigned int)i ^ (step_seed * 1664525U + 1013904223U);
    x ^= x >> 16;
    x *= 0x85ebca6bU;
    x ^= x >> 13;
    float u = ((float)(x & 0xFFFFU)) / 65535.0f;
    float noise = (u - 0.5f) * 0.085f + drive_mean;

    float vi = v[i] * decay + noise;
    short ri = ref[i];
    if (ri > 0) {
        vi = 0.0f;
        ref[i] = ri - 1;
    }
    if (vi < -0.5f) vi = -0.5f;
    float ai = a[i];
    float thr = 1.0f + ai;
    ai *= adapt_decay;
    if (vi >= thr) {
        vi = 0.0f;
        ref[i] = 3;
        ai += adapt_b;
        int slot = atomicAdd(next_count, 1);
        if (slot < max_active) {
            next_active[slot] = i;
        }
    }
    v[i] = vi;
    a[i] = ai;
}
"""


def _find_nvrtc_dll(runtime_dir: Path | None = None) -> Path | None:
    bases = []
    if runtime_dir is not None:
        bases.append(Path(runtime_dir))
    bases.append(default_runtime_dir())
    cuda_path = os.environ.get("CUDA_PATH", "")
    if cuda_path:
        bases.append(Path(cuda_path))
    for base in bases:
        if not base.is_dir():
            continue
        for pat in ("nvidia/cuda_nvrtc/bin/nvrtc64_*.dll", "bin/nvrtc64_*.dll"):
            hits = sorted(base.glob(pat), reverse=True)
            if hits:
                return hits[0]
    return None


def probe_native_cuda(runtime_dir: Path | None = None) -> dict:
    if os.name != "nt":
        return {"ready": False, "detail": "Driver nativo suportado em Windows."}
    attach_runtime_paths(runtime_dir)
    try:
        nvcuda = ctypes.WinDLL("nvcuda.dll")
        if nvcuda.cuInit(0) != 0:
            return {"ready": False, "detail": "cuInit falhou."}
        cnt = c_int(0)
        if nvcuda.cuDeviceGetCount(byref(cnt)) != 0 or cnt.value <= 0:
            return {"ready": False, "detail": "Nenhuma GPU CUDA encontrada."}
        dev = c_int(0)
        nvcuda.cuDeviceGet(byref(dev), 0)
        maj = c_int(0)
        mn = c_int(0)
        nvcuda.cuDeviceGetAttribute(byref(maj), 75, dev)
        nvcuda.cuDeviceGetAttribute(byref(mn), 76, dev)
    except Exception as exc:
        return {"ready": False, "detail": f"nvcuda.dll indisponível: {exc}"}

    nvrtc_path = _find_nvrtc_dll(runtime_dir)
    if nvrtc_path is None:
        return {"ready": False, "detail": "nvrtc64_120_0.dll não encontrado (instale o Acelerador CUDA)."}
    try:
        nvrtc = ctypes.WinDLL(str(nvrtc_path))
        nmaj = c_int(0)
        nmn = c_int(0)
        if nvrtc.nvrtcVersion(byref(nmaj), byref(nmn)) != 0:
            return {"ready": False, "detail": "nvrtcVersion falhou."}
    except Exception as exc:
        return {"ready": False, "detail": f"NVRTC indisponível: {exc}"}

    return {
        "ready": True,
        "cc": f"{maj.value}.{mn.value}",
        "nvrtc": f"{nmaj.value}.{nmn.value}",
        "nvrtc_path": str(nvrtc_path),
        "detail": f"CUDA Nativo NVRTC {nmaj.value}.{nmn.value} (SM {maj.value}.{mn.value}) pronto na GPU.",
    }


class NativeCUDACortex:
    def __init__(self, *, seed: int = 7, runtime_dir: Path | None = None):
        self.seed = int(seed or 7)
        self.runtime_dir = runtime_dir
        self._cu = None
        self._ctx = c_void_p(0)
        self._mod = c_void_p(0)
        self._f_init = c_void_p(0)
        self._f_prop = c_void_p(0)
        self._f_upd = c_void_p(0)
        self._ptrs: dict[str, c_uint64] = {}
        self.active = False
        self.neurons = 0
        self.synapses = 0
        self.deg = 0
        self.vram_mb = 0.0
        self.last_spikes = 0
        self.step_counter = 0
        self.cc_str = ""
        self.last_error = ""

    def _check(self, rc: int, op: str):
        if rc != 0:
            raise RuntimeError(f"CUDA {op} falhou (code={rc})")

    def _compile_ptx(self, nvrtc_path: Path, cc_major: int, cc_minor: int) -> bytes:
        bin_dir = str(nvrtc_path.parent)
        if bin_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(bin_dir)
            except Exception:
                pass
        nvrtc = ctypes.WinDLL(str(nvrtc_path))
        nvrtc.nvrtcCreateProgram.argtypes = [POINTER(c_void_p), c_char_p, c_char_p, c_int, c_void_p, c_void_p]
        nvrtc.nvrtcCreateProgram.restype = c_int
        nvrtc.nvrtcCompileProgram.argtypes = [c_void_p, c_int, POINTER(c_char_p)]
        nvrtc.nvrtcCompileProgram.restype = c_int
        nvrtc.nvrtcGetPTXSize.argtypes = [c_void_p, POINTER(c_size_t)]
        nvrtc.nvrtcGetPTXSize.restype = c_int
        nvrtc.nvrtcGetPTX.argtypes = [c_void_p, c_char_p]
        nvrtc.nvrtcGetPTX.restype = c_int
        nvrtc.nvrtcGetProgramLogSize.argtypes = [c_void_p, POINTER(c_size_t)]
        nvrtc.nvrtcGetProgramLogSize.restype = c_int
        nvrtc.nvrtcGetProgramLog.argtypes = [c_void_p, c_char_p]
        nvrtc.nvrtcGetProgramLog.restype = c_int
        nvrtc.nvrtcDestroyProgram.argtypes = [POINTER(c_void_p)]
        nvrtc.nvrtcDestroyProgram.restype = c_int

        prog = c_void_p(0)
        src_b = _CUDA_KERNEL_SRC.encode("utf-8")
        if nvrtc.nvrtcCreateProgram(byref(prog), src_b, b"pestinha_lif.cu", 0, None, None) != 0:
            raise RuntimeError("nvrtcCreateProgram falhou")
        try:
            arch = f"--gpu-architecture=compute_{cc_major}{cc_minor}".encode("ascii")
            opts = (c_char_p * 2)(arch, b"--use_fast_math")
            rc = nvrtc.nvrtcCompileProgram(prog, 2, opts)
            if rc != 0:
                opts_fb = (c_char_p * 1)(b"--gpu-architecture=compute_89")
                rc = nvrtc.nvrtcCompileProgram(prog, 1, opts_fb)
            if rc != 0:
                log_sz = c_size_t(0)
                nvrtc.nvrtcGetProgramLogSize(prog, byref(log_sz))
                buf = ctypes.create_string_buffer(max(1, log_sz.value))
                nvrtc.nvrtcGetProgramLog(prog, buf)
                raise RuntimeError(f"NVRTC compile erro ({rc}): {buf.value.decode('utf-8', errors='replace')[:240]}")
            ptx_sz = c_size_t(0)
            if nvrtc.nvrtcGetPTXSize(prog, byref(ptx_sz)) != 0 or ptx_sz.value <= 0:
                raise RuntimeError("nvrtcGetPTXSize falhou")
            ptx_buf = ctypes.create_string_buffer(ptx_sz.value)
            if nvrtc.nvrtcGetPTX(prog, ptx_buf) != 0:
                raise RuntimeError("nvrtcGetPTX falhou")
            return ptx_buf.raw
        finally:
            nvrtc.nvrtcDestroyProgram(byref(prog))

    def activate(self, neurons: int = 65536, synapses: int = 280_000_000) -> bool:
        if self.active:
            return True
        info = probe_native_cuda(self.runtime_dir)
        if not info.get("ready"):
            self.last_error = str(info.get("detail", "CUDA nativo indisponível"))
            return False
        n = min(65536, max(4096, int(neurons)))
        deg = max(256, int(synapses) // n)
        syn = n * deg
        try:
            cu = ctypes.WinDLL("nvcuda.dll")
            self._cu = cu
            cu.cuCtxCreate_v2.argtypes = [POINTER(c_void_p), c_uint, c_int]
            cu.cuCtxCreate_v2.restype = c_int
            cu.cuCtxSetCurrent.argtypes = [c_void_p]
            cu.cuCtxSetCurrent.restype = c_int
            cu.cuCtxDestroy_v2.argtypes = [c_void_p]
            cu.cuCtxDestroy_v2.restype = c_int
            cu.cuCtxSynchronize.argtypes = []
            cu.cuCtxSynchronize.restype = c_int
            cu.cuModuleLoadData.argtypes = [POINTER(c_void_p), c_void_p]
            cu.cuModuleLoadData.restype = c_int
            cu.cuModuleUnload.argtypes = [c_void_p]
            cu.cuModuleUnload.restype = c_int
            cu.cuModuleGetFunction.argtypes = [POINTER(c_void_p), c_void_p, c_char_p]
            cu.cuModuleGetFunction.restype = c_int
            cu.cuMemAlloc_v2.argtypes = [POINTER(c_uint64), c_size_t]
            cu.cuMemAlloc_v2.restype = c_int
            cu.cuMemFree_v2.argtypes = [c_uint64]
            cu.cuMemFree_v2.restype = c_int
            cu.cuMemsetD8_v2.argtypes = [c_uint64, ctypes.c_ubyte, c_size_t]
            cu.cuMemsetD8_v2.restype = c_int
            cu.cuMemcpyDtoH_v2.argtypes = [c_void_p, c_uint64, c_size_t]
            cu.cuMemcpyDtoH_v2.restype = c_int
            cu.cuLaunchKernel.argtypes = [
                c_void_p,
                c_uint, c_uint, c_uint,
                c_uint, c_uint, c_uint,
                c_uint, c_void_p,
                POINTER(c_void_p), c_void_p,
            ]
            cu.cuLaunchKernel.restype = c_int

            self._check(cu.cuInit(0), "cuInit")
            dev = c_int(0)
            self._check(cu.cuDeviceGet(byref(dev), 0), "cuDeviceGet")
            maj, mn = c_int(0), c_int(0)
            cu.cuDeviceGetAttribute(byref(maj), 75, dev)
            cu.cuDeviceGetAttribute(byref(mn), 76, dev)
            self.cc_str = f"{maj.value}.{mn.value}"

            ptx = self._compile_ptx(Path(info["nvrtc_path"]), maj.value, mn.value)

            self._check(cu.cuCtxCreate_v2(byref(self._ctx), 0, dev.value), "cuCtxCreate_v2")
            ptx_buf = ctypes.create_string_buffer(ptx)
            self._check(cu.cuModuleLoadData(byref(self._mod), ptx_buf), "cuModuleLoadData")
            self._check(cu.cuModuleGetFunction(byref(self._f_init), self._mod, b"init_synapses_u16_i8"), "GetFunc(init)")
            self._check(cu.cuModuleGetFunction(byref(self._f_prop), self._mod, b"lif_csr_prop_u16_i8"), "GetFunc(prop)")
            self._check(cu.cuModuleGetFunction(byref(self._f_upd), self._mod, b"lif_update_and_collect"), "GetFunc(upd)")

            allocs = {
                "indices": syn * 2,
                "weights": syn * 1,
                "v": n * 4,
                "a": n * 4,
                "ref": n * 2,
                "active_a": 4096 * 4,
                "active_b": 4096 * 4,
                "count": 4,
            }
            total_bytes = 0
            for k, nbytes in allocs.items():
                ptr = c_uint64(0)
                self._check(cu.cuMemAlloc_v2(byref(ptr), nbytes), f"cuMemAlloc({k})")
                self._ptrs[k] = ptr
                total_bytes += nbytes
                if k in ("v", "a", "ref", "active_a", "active_b", "count"):
                    self._check(cu.cuMemsetD8_v2(ptr, 0, nbytes), f"cuMemset({k})")

            a_idx = self._ptrs["indices"]
            a_w = self._ptrs["weights"]
            a_nsyn = c_uint64(syn)
            a_seed = c_uint(self.seed & 0xFFFFFFFF)
            params = (c_void_p * 4)(
                ctypes.cast(byref(a_idx), c_void_p),
                ctypes.cast(byref(a_w), c_void_p),
                ctypes.cast(byref(a_nsyn), c_void_p),
                ctypes.cast(byref(a_seed), c_void_p),
            )
            self._check(
                cu.cuLaunchKernel(self._f_init, 4096, 1, 1, 256, 1, 1, 0, None, params, None),
                "Launch(init)",
            )
            self._check(cu.cuCtxSynchronize(), "Sync(init)")

            self.neurons = n
            self.deg = deg
            self.synapses = syn
            self.vram_mb = round(total_bytes / (1024.0 * 1024.0), 1)
            self.active = True
            self.last_spikes = 0
            self.step_counter = 0
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self.release()
            return False

    def step(self, dt_ms: float, sensory_drive: float = 0.25) -> float:
        if not self.active or self._cu is None:
            return 0.0
        t0 = time.perf_counter()
        cu = self._cu
        self._check(cu.cuCtxSetCurrent(self._ctx), "SetCurrent")
        steps = max(1, min(100, int(round(float(dt_ms) / 5.0))))
        drive = max(0.02, min(0.95, float(sensory_drive)))
        decay = c_float(math.exp(-1.0 / 35.0))
        adapt_b = c_float(0.018)
        adapt_decay = c_float(math.exp(-1.0 / 2400.0))
        drive_mean = c_float(drive * 0.045)
        scale = c_float(0.00028)
        c_deg = c_int(self.deg)
        c_nlif = c_int(self.neurons)
        c_max_act = c_int(4096)

        cur_key = "active_a"
        nxt_key = "active_b"
        n_act = self.last_spikes
        blocks_upd = (self.neurons + 255) // 256

        for _ in range(steps):
            self.step_counter += 1
            if n_act > 0:
                capped = min(n_act, 2048)
                a_act = self._ptrs[cur_key]
                a_nact = c_int(capped)
                a_idx = self._ptrs["indices"]
                a_w = self._ptrs["weights"]
                a_v = self._ptrs["v"]
                p_prop = (c_void_p * 8)(
                    ctypes.cast(byref(a_act), c_void_p),
                    ctypes.cast(byref(a_nact), c_void_p),
                    ctypes.cast(byref(c_deg), c_void_p),
                    ctypes.cast(byref(a_idx), c_void_p),
                    ctypes.cast(byref(a_w), c_void_p),
                    ctypes.cast(byref(scale), c_void_p),
                    ctypes.cast(byref(a_v), c_void_p),
                    ctypes.cast(byref(c_nlif), c_void_p),
                )
                self._check(
                    cu.cuLaunchKernel(self._f_prop, capped, 1, 1, 256, 1, 1, 0, None, p_prop, None),
                    "Launch(prop)",
                )

            self._check(cu.cuMemsetD8_v2(self._ptrs["count"], 0, 4), "Memset(count)")
            a_v = self._ptrs["v"]
            a_a = self._ptrs["a"]
            a_ref = self._ptrs["ref"]
            a_seed = c_uint((self.seed + self.step_counter * 7919) & 0xFFFFFFFF)
            a_nxt = self._ptrs[nxt_key]
            a_cnt = self._ptrs["count"]
            p_upd = (c_void_p * 12)(
                ctypes.cast(byref(a_v), c_void_p),
                ctypes.cast(byref(a_a), c_void_p),
                ctypes.cast(byref(a_ref), c_void_p),
                ctypes.cast(byref(decay), c_void_p),
                ctypes.cast(byref(adapt_b), c_void_p),
                ctypes.cast(byref(adapt_decay), c_void_p),
                ctypes.cast(byref(drive_mean), c_void_p),
                ctypes.cast(byref(a_seed), c_void_p),
                ctypes.cast(byref(a_nxt), c_void_p),
                ctypes.cast(byref(a_cnt), c_void_p),
                ctypes.cast(byref(c_max_act), c_void_p),
                ctypes.cast(byref(c_nlif), c_void_p),
            )
            self._check(
                cu.cuLaunchKernel(self._f_upd, blocks_upd, 1, 1, 256, 1, 1, 0, None, p_upd, None),
                "Launch(upd)",
            )
            host_cnt = c_int(0)
            self._check(cu.cuMemcpyDtoH_v2(byref(host_cnt), self._ptrs["count"], 4), "DtoH(count)")
            n_act = max(0, min(4096, int(host_cnt.value)))
            cur_key, nxt_key = nxt_key, cur_key

        self._check(cu.cuCtxSynchronize(), "Sync(step)")
        self.last_spikes = n_act
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def release(self) -> float:
        t0 = time.perf_counter()
        cu = self._cu
        if cu is not None and self._ctx.value:
            try:
                cu.cuCtxSetCurrent(self._ctx)
            except Exception:
                pass
            for ptr in list(self._ptrs.values()):
                if ptr.value:
                    try:
                        cu.cuMemFree_v2(ptr)
                    except Exception:
                        pass
            self._ptrs.clear()
            if self._mod.value:
                try:
                    cu.cuModuleUnload(self._mod)
                except Exception:
                    pass
                self._mod = c_void_p(0)
            try:
                cu.cuCtxDestroy_v2(self._ctx)
            except Exception:
                pass
            self._ctx = c_void_p(0)
        self._f_init = c_void_p(0)
        self._f_prop = c_void_p(0)
        self._f_upd = c_void_p(0)
        self.active = False
        self.neurons = 0
        self.synapses = 0
        self.vram_mb = 0.0
        self.last_spikes = 0
        return round((time.perf_counter() - t0) * 1000.0, 2)
