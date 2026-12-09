from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess
import sys


def default_runtime_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(local) / "PestinhaPlus" / "cuda_runtime"


def attach_runtime_paths(runtime_dir: Path | None = None) -> list[str]:
    added: list[str] = []
    candidates: list[Path] = []
    if runtime_dir is not None:
        candidates.append(Path(runtime_dir))
    candidates.append(default_runtime_dir())
    candidates.append(default_runtime_dir() / "site-packages")
    for base in candidates:
        if not base.is_dir():
            continue
        s = str(base)
        if s not in sys.path:
            sys.path.insert(0, s)
            added.append(s)
        for sub in (
            base / "nvidia",
            base / "cupy_backends",
            base / "torch" / "lib",
            base / "ctranslate2",
        ):
            if sub.is_dir() and hasattr(os, "add_dll_directory"):
                for dll_dir in [sub] + [p for p in sub.rglob("bin") if p.is_dir()] + [p for p in sub.rglob("lib") if p.is_dir()]:
                    try:
                        os.add_dll_directory(str(dll_dir))
                    except Exception:
                        pass
    return added


class _NvmlMemory(ctypes.Structure):
    _fields_ = [
        ("total", ctypes.c_ulonglong),
        ("free", ctypes.c_ulonglong),
        ("used", ctypes.c_ulonglong),
    ]


class _NvmlUtilization(ctypes.Structure):
    _fields_ = [
        ("gpu", ctypes.c_uint),
        ("memory", ctypes.c_uint),
    ]


_NVML_LIB = None
_NVML_INITED = False


def _get_nvml():
    global _NVML_LIB, _NVML_INITED
    if _NVML_LIB is not None:
        return _NVML_LIB if _NVML_INITED else None
    if os.name != "nt":
        return None
    search = [
        Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvml.dll",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "NVIDIA Corporation" / "NVSMI" / "nvml.dll",
    ]
    lib = None
    for p in search:
        if p.is_file():
            try:
                lib = ctypes.WinDLL(str(p))
                break
            except Exception:
                lib = None
    if lib is None:
        try:
            lib = ctypes.WinDLL("nvml.dll")
        except Exception:
            lib = None
    _NVML_LIB = lib
    if lib is None:
        return None
    try:
        rc = lib.nvmlInit_v2()
        _NVML_INITED = rc == 0
    except Exception:
        _NVML_INITED = False
    return lib if _NVML_INITED else None


def query_gpu_telemetry() -> dict:
    base = {
        "available": False,
        "name": "",
        "total_mb": 0.0,
        "used_mb": 0.0,
        "free_mb": 0.0,
        "gpu_util_pct": 0.0,
        "mem_util_pct": 0.0,
        "source": "none",
    }
    nvml = _get_nvml()
    if nvml is not None:
        try:
            handle = ctypes.c_void_p()
            if nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) == 0:
                name_buf = ctypes.create_string_buffer(96)
                nvml.nvmlDeviceGetName(handle, name_buf, 96)
                mem = _NvmlMemory()
                nvml.nvmlDeviceGetMemoryInfo(handle, ctypes.byref(mem))
                util = _NvmlUtilization()
                rc_u = nvml.nvmlDeviceGetUtilizationRates(handle, ctypes.byref(util))
                mb = 1024.0 * 1024.0
                return {
                    "available": True,
                    "name": name_buf.value.decode("utf-8", errors="replace").strip(),
                    "total_mb": round(mem.total / mb, 1),
                    "used_mb": round(mem.used / mb, 1),
                    "free_mb": round(mem.free / mb, 1),
                    "gpu_util_pct": float(util.gpu) if rc_u == 0 else 0.0,
                    "mem_util_pct": float(util.memory) if rc_u == 0 else 0.0,
                    "source": "nvml",
                }
        except Exception:
            pass
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2.5,
            creationflags=flags,
        )
        if res.returncode == 0 and res.stdout.strip():
            parts = [p.strip() for p in res.stdout.strip().splitlines()[0].split(",")]
            if len(parts) >= 5:
                return {
                    "available": True,
                    "name": parts[0],
                    "total_mb": float(parts[1]),
                    "used_mb": float(parts[2]),
                    "free_mb": float(parts[3]),
                    "gpu_util_pct": float(parts[4]),
                    "mem_util_pct": round(float(parts[2]) / max(1.0, float(parts[1])) * 100.0, 1),
                    "source": "nvidia-smi",
                }
    except Exception:
        pass
    return base


def probe_cuda_backend(runtime_dir: Path | None = None) -> dict:
    attach_runtime_paths(runtime_dir)
    gpu = query_gpu_telemetry()
    backend = "none"
    detail = "Pacote CUDA (NVRTC, CuPy ou PyTorch CUDA) não instalado; operando em CPU."
    try:
        from .cuda_driver import probe_native_cuda
        nat = probe_native_cuda(runtime_dir)
        if nat.get("ready"):
            backend = "nvrtc"
            detail = str(nat.get("detail") or "CUDA Nativo NVRTC pronto na GPU.")
    except Exception:
        pass
    if backend == "none":
        try:
            import cupy as cp
            if cp.cuda.runtime.getDeviceCount() > 0:
                backend = "cupy"
                detail = f"CuPy {getattr(cp, '__version__', '')} ativo na GPU."
        except Exception:
            pass
    if backend == "none":
        try:
            import torch
            if torch.cuda.is_available():
                backend = "torch"
                detail = f"PyTorch CUDA {getattr(torch, '__version__', '')} ativo na GPU."
        except Exception:
            pass
    return {
        **gpu,
        "cuda_ready": backend != "none" and bool(gpu.get("available")),
        "backend": backend,
        "detail": detail,
        "runtime_dir": str(runtime_dir or default_runtime_dir()),
    }
