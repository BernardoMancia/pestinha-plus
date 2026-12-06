from __future__ import annotations

import ctypes
import sys
from ctypes import c_int, wintypes

import psutil

from ..core.vision_context import is_sensitive_window
from .monitors import physical_to_logical_rect, screen_infos
from .windows import nome_processo_pid, sessao_bloqueada

_CURSOR_NUDGE_DENYLIST = {
    "1password.exe", "bitwarden.exe", "keepass.exe", "keepassxc.exe", "lastpass.exe",
    "mstsc.exe", "anydesk.exe", "teamviewer.exe", "parsec.exe", "rustdesk.exe",
    "vmware.exe", "virtualbox.exe", "virtualboxvm.exe",
    "photoshop.exe", "illustrator.exe", "afterfx.exe", "premiere.exe", "blender.exe",
    "davinci resolve.exe", "resolve.exe", "obs64.exe", "gimp-2.10.exe", "krita.exe",
    "consent.exe", "credentialuibroker.exe", "taskmgr.exe",
}

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_NOOWNERZORDER = 0x0200
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def _ctypes_set_window_pos(hwnd: int, insert_after: int, flags: int) -> bool:
    user32 = ctypes.windll.user32
    fn = user32.SetWindowPos
    fn.argtypes = [wintypes.HWND, wintypes.HWND, c_int, c_int, c_int, c_int, wintypes.UINT]
    fn.restype = wintypes.BOOL
    target = wintypes.HWND(insert_after & ((1 << (ctypes.sizeof(ctypes.c_void_p) * 8)) - 1))
    return bool(fn(wintypes.HWND(int(hwnd)), target, 0, 0, 0, 0, int(flags)))


def is_window_topmost(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import win32con
        import win32gui

        ex = win32gui.GetWindowLong(int(hwnd), win32con.GWL_EXSTYLE)
        return bool(ex & win32con.WS_EX_TOPMOST)
    except Exception:
        return False


def set_always_on_top(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
    try:
        import win32con
        import win32gui

        win32gui.SetWindowPos(int(hwnd), win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
        return is_window_topmost(hwnd)
    except Exception:
        try:
            return _ctypes_set_window_pos(int(hwnd), HWND_TOPMOST, flags)
        except Exception:
            return False


def ensure_always_on_top(hwnd: int, force: bool = False) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    if not force and is_window_topmost(hwnd):
        return True
    return set_always_on_top(hwnd)


def place_behind_window(hwnd: int, target_hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd or not target_hwnd:
        return False
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
    try:
        import win32con
        import win32gui

        win32gui.SetWindowPos(int(hwnd), win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
        win32gui.SetWindowPos(int(hwnd), int(target_hwnd), 0, 0, 0, 0, flags)
        return True
    except Exception:
        try:
            _ctypes_set_window_pos(int(hwnd), HWND_NOTOPMOST, flags)
            return _ctypes_set_window_pos(int(hwnd), int(target_hwnd), flags)
        except Exception:
            return False


def get_active_normal_window(exclude_hwnds: set[int] | None = None, infos: list[dict] | None = None) -> dict | None:
    if sys.platform != "win32":
        return None
    excl = exclude_hwnds or set()
    try:
        import win32gui
        import win32process

        user32 = ctypes.windll.user32
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or int(hwnd) in excl:
            return None
        if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return None
        if user32.IsZoomed(hwnd):
            return None
        if win32gui.GetClassName(hwnd) in _SHELL_CLASSES:
            return None
        raw_rect = win32gui.GetWindowRect(hwnd)
        if raw_rect[2] - raw_rect[0] < 200 or raw_rect[3] - raw_rect[1] < 160:
            return None
        sc_infos = infos if infos is not None else screen_infos()
        rect = physical_to_logical_rect(raw_rect, sc_infos)
        title = win32gui.GetWindowText(hwnd).strip()[:120]
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        proc = psutil.Process(pid).name().lower() if pid else ""
        return {"hwnd": int(hwnd), "rect": rect, "process": proc, "title": title}
    except Exception:
        return None


def is_window_still_valid(hwnd: int, infos: list[dict] | None = None) -> tuple[float, float, float, float] | None:
    if sys.platform != "win32" or not hwnd:
        return None
    try:
        import win32gui

        user32 = ctypes.windll.user32
        if not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return None
        if user32.IsZoomed(hwnd):
            return None
        raw_rect = win32gui.GetWindowRect(hwnd)
        sc_infos = infos if infos is not None else screen_infos()
        return physical_to_logical_rect(raw_rect, sc_infos)
    except Exception:
        return None


def nudge_cursor_safe(dx: int, dy: int) -> bool:
    if sys.platform != "win32":
        return False
    try:
        if sessao_bloqueada():
            return False
        user32 = ctypes.windll.user32
        for vk in (0x01, 0x02, 0x04):
            if user32.GetAsyncKeyState(vk) & 0x8000:
                return False
        import win32api
        import win32gui
        import win32process

        fg = win32gui.GetForegroundWindow()
        if fg:
            title = win32gui.GetWindowText(fg).strip()[:160]
            _, pid = win32process.GetWindowThreadProcessId(fg)
            proc = nome_processo_pid(int(pid)) if pid else ""
            if proc in _CURSOR_NUDGE_DENYLIST or is_sensitive_window(proc, title):
                return False
        cx, cy = win32api.GetCursorPos()
        win32api.SetCursorPos((int(cx + dx), int(cy + dy)))
        return True
    except Exception:
        return False
