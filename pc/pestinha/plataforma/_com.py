from __future__ import annotations

import ctypes
import uuid
from ctypes import POINTER, Structure, byref, c_ulong, c_void_p


class GUID(Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def make_guid(text: str) -> GUID:
    g = GUID()
    ctypes.memmove(byref(g), uuid.UUID(text).bytes_le, 16)
    return g


_PROTO_CACHE: dict[tuple, object] = {}


def vtbl(ptr: c_void_p, idx: int, restype, *pairs):
    vt = ctypes.cast(ptr, POINTER(POINTER(c_void_p)))[0]
    argtypes = tuple(a for a, _ in pairs)
    key = (restype, argtypes)
    proto = _PROTO_CACHE.get(key)
    if proto is None:
        proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
        _PROTO_CACHE[key] = proto
    fn = proto(vt[idx])
    return fn(ptr, *[v for _, v in pairs])


def safe_release(ptr: c_void_p | None):
    if ptr is not None and ptr.value:
        try:
            vtbl(ptr, 2, c_ulong)
        except Exception:
            pass
        ptr.value = None
