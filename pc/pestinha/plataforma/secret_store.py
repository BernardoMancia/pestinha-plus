from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import POINTER, Structure, byref, c_char, c_void_p, wintypes

DPAPI_PREFIX = "dpapi:"
_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DATA_BLOB(Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", POINTER(c_char))]


def protect_secret(plaintext: str) -> str:
    raw = str(plaintext or "")
    if not raw:
        return ""
    if raw.startswith(DPAPI_PREFIX):
        return raw
    if sys.platform != "win32":
        return raw
    try:
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptProtectData.argtypes = [
            POINTER(_DATA_BLOB),
            wintypes.LPCWSTR,
            POINTER(_DATA_BLOB),
            c_void_p,
            c_void_p,
            wintypes.DWORD,
            POINTER(_DATA_BLOB),
        ]
        crypt32.CryptProtectData.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes = [c_void_p]
        kernel32.LocalFree.restype = c_void_p

        data = raw.encode("utf-8")
        buf = ctypes.create_string_buffer(data, len(data))
        blob_in = _DATA_BLOB(len(data), buf)
        blob_out = _DATA_BLOB()
        if not crypt32.CryptProtectData(byref(blob_in), "PestinhaPlus", None, None, None, _CRYPTPROTECT_UI_FORBIDDEN, byref(blob_out)):
            return raw
        try:
            enc = ctypes.string_at(blob_out.pbData, blob_out.cbData)
            return DPAPI_PREFIX + base64.b64encode(enc).decode("ascii")
        finally:
            if blob_out.pbData:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return raw


def unprotect_secret(stored: str) -> str:
    raw = str(stored or "")
    if not raw:
        return ""
    if not raw.startswith(DPAPI_PREFIX):
        return raw
    if sys.platform != "win32":
        return ""
    try:
        enc = base64.b64decode(raw[len(DPAPI_PREFIX) :].encode("ascii"))
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        crypt32.CryptUnprotectData.argtypes = [
            POINTER(_DATA_BLOB),
            POINTER(wintypes.LPWSTR),
            POINTER(_DATA_BLOB),
            c_void_p,
            c_void_p,
            wintypes.DWORD,
            POINTER(_DATA_BLOB),
        ]
        crypt32.CryptUnprotectData.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes = [c_void_p]
        kernel32.LocalFree.restype = c_void_p

        buf = ctypes.create_string_buffer(enc, len(enc))
        blob_in = _DATA_BLOB(len(enc), buf)
        blob_out = _DATA_BLOB()
        if not crypt32.CryptUnprotectData(byref(blob_in), None, None, None, None, _CRYPTPROTECT_UI_FORBIDDEN, byref(blob_out)):
            return ""
        try:
            plain = ctypes.string_at(blob_out.pbData, blob_out.cbData)
            return plain.decode("utf-8")
        finally:
            if blob_out.pbData:
                kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return ""


def protect_ai_config(cfg: dict | None) -> dict:
    out = dict(cfg) if isinstance(cfg, dict) else {}
    key = str(out.get("gemini_api_key", "") or "").strip()
    if key:
        out["gemini_api_key"] = protect_secret(key)
    return out


def unprotect_ai_config(cfg: dict | None) -> dict:
    out = dict(cfg) if isinstance(cfg, dict) else {}
    key = str(out.get("gemini_api_key", "") or "").strip()
    if key:
        out["gemini_api_key"] = unprotect_secret(key)
    return out
