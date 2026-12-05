from __future__ import annotations

import ctypes
import sys

import psutil

from .monitors import physical_to_logical_rect, screen_infos

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def set_always_on_top(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        return bool(
            ctypes.windll.user32.SetWindowPos(
                int(hwnd),
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
            )
        )
    except Exception:
        return False


def place_behind_window(hwnd: int, target_hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd or not target_hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
        user32.SetWindowPos(int(hwnd), HWND_NOTOPMOST, 0, 0, 0, 0, flags)
        return bool(user32.SetWindowPos(int(hwnd), int(target_hwnd), 0, 0, 0, 0, flags))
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
        user32 = ctypes.windll.user32
        for vk in (0x01, 0x02, 0x04):
            if user32.GetAsyncKeyState(vk) & 0x8000:
                return False
        import win32api

        cx, cy = win32api.GetCursorPos()
        win32api.SetCursorPos((int(cx + dx), int(cy + dy)))
        return True
    except Exception:
        return False
