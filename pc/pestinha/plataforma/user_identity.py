from __future__ import annotations

import ctypes
import getpass
import os
import re
import socket
import sys

_GENERIC_NAMES = {
    "admin",
    "administrator",
    "administrador",
    "user",
    "usuario",
    "usuário",
    "default",
    "defaultuser0",
    "guest",
    "convidado",
    "servico",
    "serviço",
    "service",
    "system",
    "sistema",
    "root",
    "pc",
    "desktop",
    "laptop",
    "notebook",
    "workstation",
    "windows",
    "win10",
    "win11",
    "home",
    "owner",
    "dono",
    "cliente",
    "public",
    "local",
    "temp",
    "test",
    "teste",
}

_HOST_PREFIX_RE = re.compile(r"^(?:pc|desktop|laptop|notebook|note|mac|macbook|work|home)[-_ ]+", re.I)
_HOST_SUFFIX_RE = re.compile(r"[-_ ]+(?:pc|desktop|laptop|notebook|note|win|win10|win11|home|pro)$", re.I)
_RANDOM_HOST_RE = re.compile(r"^(?:desktop|laptop|win)-[a-z0-9]{5,}$", re.I)
_CLEAN_TOKEN_RE = re.compile(r"^[A-Za-zÀ-ÿ]{2,22}$")


def sanitize_human_name(raw: str) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return ""
    if _RANDOM_HOST_RE.match(txt):
        return ""
    if "\\" in txt:
        txt = txt.rsplit("\\", 1)[-1]
    if "@" in txt:
        txt = txt.split("@", 1)[0]
    txt = _HOST_PREFIX_RE.sub("", txt)
    txt = _HOST_SUFFIX_RE.sub("", txt)
    txt = re.sub(r"[._-]+", " ", txt).strip()
    parts = [p for p in txt.split() if p]
    if not parts:
        return ""
    for part in parts:
        cand = re.sub(r"\d+$", "", part).strip()
        low = cand.lower()
        if low in _GENERIC_NAMES:
            continue
        if _CLEAN_TOKEN_RE.match(cand):
            return cand[0].upper() + cand[1:].lower()
    return ""


def _win32_display_name() -> str:
    if sys.platform != "win32":
        return ""
    try:
        secur32 = ctypes.WinDLL("secur32", use_last_error=True)
        size = ctypes.c_ulong(256)
        buf = ctypes.create_unicode_buffer(size.value)
        if secur32.GetUserNameExW(3, buf, ctypes.byref(size)) and buf.value.strip():
            return buf.value.strip()
    except Exception:
        pass
    try:
        user = os.environ.get("USERNAME", "").strip()
        if user:
            netapi32 = ctypes.WinDLL("netapi32", use_last_error=True)
            ptr = ctypes.c_void_p()
            status = netapi32.NetUserGetInfo(None, ctypes.c_wchar_p(user), 2, ctypes.byref(ptr))
            if status == 0 and ptr.value:
                try:
                    class _USER_INFO_2(ctypes.Structure):
                        _fields_ = [
                            ("usri2_name", ctypes.c_wchar_p),
                            ("usri2_password", ctypes.c_wchar_p),
                            ("usri2_password_age", ctypes.c_ulong),
                            ("usri2_priv", ctypes.c_ulong),
                            ("usri2_home_dir", ctypes.c_wchar_p),
                            ("usri2_comment", ctypes.c_wchar_p),
                            ("usri2_flags", ctypes.c_ulong),
                            ("usri2_script_path", ctypes.c_wchar_p),
                            ("usri2_auth_flags", ctypes.c_ulong),
                            ("usri2_full_name", ctypes.c_wchar_p),
                        ]
                    info = ctypes.cast(ptr, ctypes.POINTER(_USER_INFO_2)).contents
                    full = (info.usri2_full_name or "").strip()
                    if full:
                        return full
                finally:
                    netapi32.NetApiBufferFree(ptr)
    except Exception:
        pass
    return ""


def detect_pc_user_name() -> str:
    candidates: list[str] = []
    disp = _win32_display_name()
    if disp:
        candidates.append(disp)
    for fn in (os.getlogin, getpass.getuser):
        try:
            v = fn()
            if v:
                candidates.append(str(v))
        except Exception:
            pass
    for env_key in ("USERNAME", "USER", "COMPUTERNAME"):
        val = os.environ.get(env_key, "").strip()
        if val:
            candidates.append(val)
    try:
        host = socket.gethostname()
        if host:
            candidates.append(host)
    except Exception:
        pass
    for raw in candidates:
        clean = sanitize_human_name(raw)
        if clean:
            return clean
    return ""
