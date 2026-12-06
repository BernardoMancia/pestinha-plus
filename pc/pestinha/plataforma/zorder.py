from __future__ import annotations

import ctypes
import sys
from ctypes import c_int, wintypes

import psutil

from ..core.vision_context import is_sensitive_window
from .monitors import physical_to_logical_rect, screen_infos
from .windows import frame_rect_nativo, nome_processo_pid, sessao_bloqueada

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
GW_HWNDPREV = 3
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
_IGNORED_ZORDER_CLASSES = {
    "IME",
    "MSCTFIME UI",
    "tooltips_class32",
    "EdgeUiInputTopWndClass",
    "NativeHWNDHost",
    "Windows.UI.Core.CoreWindow",
    "Progman",
    "WorkerW",
}


def _ctypes_set_window_pos(hwnd: int, insert_after: int, flags: int) -> bool:
    user32 = ctypes.windll.user32
    fn = user32.SetWindowPos
    fn.argtypes = [wintypes.HWND, wintypes.HWND, c_int, c_int, c_int, c_int, wintypes.UINT]
    fn.restype = wintypes.BOOL
    target = wintypes.HWND(insert_after & ((1 << (ctypes.sizeof(ctypes.c_void_p) * 8)) - 1))
    return bool(fn(wintypes.HWND(int(hwnd)), target, 0, 0, 0, 0, int(flags)))


def _get_exstyle(hwnd: int) -> int:
    try:
        import win32con
        import win32gui

        return int(win32gui.GetWindowLong(int(hwnd), win32con.GWL_EXSTYLE))
    except Exception:
        try:
            user32 = ctypes.windll.user32
            if ctypes.sizeof(ctypes.c_void_p) == 8 and hasattr(user32, "GetWindowLongPtrW"):
                fn = user32.GetWindowLongPtrW
                fn.argtypes = [wintypes.HWND, c_int]
                fn.restype = ctypes.c_ssize_t
            else:
                fn = user32.GetWindowLongW
                fn.argtypes = [wintypes.HWND, c_int]
                fn.restype = ctypes.c_long
            return int(fn(wintypes.HWND(int(hwnd)), GWL_EXSTYLE))
        except Exception:
            return 0


def _is_cloaked(hwnd: int) -> bool:
    try:
        cloaked = ctypes.c_int(0)
        dwmapi = ctypes.windll.dwmapi
        if dwmapi.DwmGetWindowAttribute(wintypes.HWND(int(hwnd)), 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0:
            return cloaked.value != 0
    except Exception:
        pass
    return False


def _rects_intersect(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def get_foreground_hwnd() -> int:
    if sys.platform != "win32":
        return 0
    try:
        import win32gui

        return int(win32gui.GetForegroundWindow() or 0)
    except Exception:
        try:
            return int(ctypes.windll.user32.GetForegroundWindow() or 0)
        except Exception:
            return 0


def is_window_topmost(hwnd: int) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    return bool(_get_exstyle(int(hwnd)) & WS_EX_TOPMOST)


def has_obstructing_window_above(hwnd: int, exclude_hwnds: set[int] | None = None) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    target = int(hwnd)
    excl = {int(h) for h in (exclude_hwnds or ())}
    excl.add(target)
    try:
        import win32gui

        if not win32gui.IsWindow(target) or not win32gui.IsWindowVisible(target):
            return False
        my_rect = win32gui.GetWindowRect(target)
        fg = int(win32gui.GetForegroundWindow() or 0)
        cur = win32gui.GetWindow(target, GW_HWNDPREV)
        seen = set()
        steps = 0
        while cur and cur not in seen and steps < 256:
            seen.add(cur)
            steps += 1
            if cur not in excl and win32gui.IsWindowVisible(cur) and not win32gui.IsIconic(cur):
                try:
                    cls = win32gui.GetClassName(cur)
                except Exception:
                    cls = ""
                if cls not in _IGNORED_ZORDER_CLASSES and not _is_cloaked(cur):
                    try:
                        r = win32gui.GetWindowRect(cur)
                    except Exception:
                        r = (0, 0, 0, 0)
                    w = r[2] - r[0]
                    h = r[3] - r[1]
                    if w > 4 and h > 4:
                        ex = _get_exstyle(cur)
                        if cur == fg:
                            return True
                        if (ex & WS_EX_TRANSPARENT) and (ex & WS_EX_TOOLWINDOW):
                            cur = win32gui.GetWindow(cur, GW_HWNDPREV)
                            continue
                        if _rects_intersect(my_rect, r):
                            return True
                        if not (ex & WS_EX_TOOLWINDOW) and w >= 80 and h >= 40:
                            return True
            cur = win32gui.GetWindow(cur, GW_HWNDPREV)
        return False
    except Exception:
        return False


def _apply_topmost_pos(hwnd: int, insert_after: int) -> bool:
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
    try:
        import win32gui

        win32gui.SetWindowPos(int(hwnd), int(insert_after), 0, 0, 0, 0, flags)
        return True
    except Exception:
        try:
            return _ctypes_set_window_pos(int(hwnd), int(insert_after), flags)
        except Exception:
            return False


def set_always_on_top(
    hwnd: int,
    exclude_hwnds: set[int] | None = None,
    reassert_if_behind: bool = True,
) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    target = int(hwnd)
    _apply_topmost_pos(target, HWND_TOPMOST)
    if reassert_if_behind and (not is_window_topmost(target) or has_obstructing_window_above(target, exclude_hwnds)):
        _apply_topmost_pos(target, HWND_NOTOPMOST)
        _apply_topmost_pos(target, HWND_TOPMOST)
    return is_window_topmost(target)


def ensure_always_on_top(
    hwnd: int,
    force: bool = False,
    exclude_hwnds: set[int] | None = None,
) -> bool:
    if sys.platform != "win32" or not hwnd:
        return False
    target = int(hwnd)
    if not force and is_window_topmost(target) and not has_obstructing_window_above(target, exclude_hwnds):
        return True
    return set_always_on_top(target, exclude_hwnds=exclude_hwnds, reassert_if_behind=True)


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
        if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd) or _is_cloaked(hwnd):
            return None
        if user32.IsZoomed(hwnd):
            return None
        if win32gui.GetClassName(hwnd) in _SHELL_CLASSES:
            return None
        ex = _get_exstyle(int(hwnd))
        if ex & (WS_EX_TOPMOST | WS_EX_TOOLWINDOW):
            return None
        raw_rect = frame_rect_nativo(hwnd)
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


def is_window_still_valid(
    hwnd: int,
    infos: list[dict] | None = None,
    require_foreground: bool = True,
) -> tuple[float, float, float, float] | None:
    if sys.platform != "win32" or not hwnd:
        return None
    try:
        import win32gui

        user32 = ctypes.windll.user32
        target = int(hwnd)
        if not win32gui.IsWindow(target) or not win32gui.IsWindowVisible(target) or win32gui.IsIconic(target):
            return None
        if _is_cloaked(target) or user32.IsZoomed(target):
            return None
        if require_foreground:
            fg = int(win32gui.GetForegroundWindow() or 0)
            if fg != target:
                return None
        raw_rect = frame_rect_nativo(target)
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
