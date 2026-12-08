import ctypes
import threading
import time
from ctypes import wintypes

import psutil
import pywintypes
import win32api
import win32con
import win32gui
import win32process

from ..log import log

SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
HOTKEY_ID = 0xB0DD

_USER32 = ctypes.WinDLL("user32", use_last_error=True)
_USER32.IsZoomed.argtypes = [wintypes.HWND]
_USER32.IsZoomed.restype = wintypes.BOOL
_USER32.GetLastInputInfo.argtypes = [ctypes.c_void_p]
_USER32.GetLastInputInfo.restype = wintypes.BOOL
_USER32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_USER32.PostThreadMessageW.restype = wintypes.BOOL

_DWMAPI = ctypes.WinDLL("dwmapi", use_last_error=True)
_DWMAPI.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
_DWMAPI.DwmGetWindowAttribute.restype = ctypes.c_long

_SHELL32 = ctypes.WinDLL("shell32", use_last_error=True)
_SHELL32.SHQueryUserNotificationState.argtypes = [ctypes.POINTER(ctypes.c_int)]
_SHELL32.SHQueryUserNotificationState.restype = ctypes.c_long

_PID_CACHE: dict[int, tuple[float, str]] = {}
_PID_CACHE_LOCK = threading.Lock()
_HOTKEY_TID: int | None = None


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def ocioso_segundos():
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not _USER32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((now - info.dwTime) & 0xFFFFFFFF) / 1000.0


def nome_processo_pid(pid: int) -> str:
    now = time.monotonic()
    with _PID_CACHE_LOCK:
        cached = _PID_CACHE.get(pid)
        if cached is not None and (now - cached[0]) < 10.0:
            return cached[1]
    try:
        name = psutil.Process(pid).name().lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ValueError):
        name = "unknown.exe"
    with _PID_CACHE_LOCK:
        if len(_PID_CACHE) > 256:
            cutoff = now - 30.0
            for k in [k for k, (ts, _) in _PID_CACHE.items() if ts < cutoff]:
                _PID_CACHE.pop(k, None)
        _PID_CACHE[pid] = (now, name)
    return name


def processo_ativo():
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return "unknown.exe"
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        return nome_processo_pid(pid)
    except (ValueError, pywintypes.error):
        return "unknown.exe"


def sessao_bloqueada() -> bool:
    try:
        state = ctypes.c_int(0)
        if _SHELL32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            return state.value == 1
    except Exception:
        pass
    return False


def tela_cheia():
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return False
    try:
        state = ctypes.c_int(0)
        if _SHELL32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            if state.value in (3, 4):
                return True
    except Exception:
        pass
    try:
        if win32gui.GetClassName(hwnd) in SHELL_CLASSES:
            return False
        if bool(_USER32.IsZoomed(hwnd)):
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            if style & (win32con.WS_CAPTION | win32con.WS_THICKFRAME):
                return False
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        monitor = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        m_left, m_top, m_right, m_bottom = win32api.GetMonitorInfo(monitor)["Monitor"]
    except Exception:
        return False
    return left <= m_left and top <= m_top and right >= m_right and bottom >= m_bottom


def _is_cloaked(hwnd):
    cloaked = ctypes.c_int(0)
    try:
        _DWMAPI.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
        )
    except Exception:
        return False
    return cloaked.value != 0


def frame_rect_nativo(hwnd):
    rect = wintypes.RECT()
    try:
        if _DWMAPI.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), 9, ctypes.byref(rect), ctypes.sizeof(rect)
        ) == 0:
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return win32gui.GetWindowRect(hwnd)


def _frame_rect(hwnd):
    return frame_rect_nativo(hwnd)


def janelas_visiveis(excluir, escala=1.0):
    found = []

    def callback(hwnd, _):
        try:
            if hwnd in excluir or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
                return True
            if win32gui.GetClassName(hwnd) in SHELL_CLASSES:
                return True
            ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            if ex & (win32con.WS_EX_TOOLWINDOW | win32con.WS_EX_TRANSPARENT | win32con.WS_EX_NOACTIVATE):
                return True
            if win32gui.GetWindow(hwnd, win32con.GW_OWNER) or _is_cloaked(hwnd):
                return True
            rect = frame_rect_nativo(hwnd)
            if rect[2] - rect[0] < 120 or rect[3] - rect[1] < 60:
                return True
            found.append((hwnd, rect, bool(_USER32.IsZoomed(hwnd))))
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(callback, None)
    except Exception as error:
        log(f"[senses] não deu para listar janelas: {error}")
    return found


def janelas_com_titulo(excluir=()):
    found = []
    ex_set = set(excluir or ())

    def callback(hwnd, _):
        try:
            if hwnd in ex_set or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
                return True
            if win32gui.GetClassName(hwnd) in SHELL_CLASSES:
                return True
            if _is_cloaked(hwnd):
                return True
            rect = frame_rect_nativo(hwnd)
            if rect[2] - rect[0] < 80 or rect[3] - rect[1] < 40:
                return True
            title = (win32gui.GetWindowText(hwnd) or "").strip()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = nome_processo_pid(pid)
            found.append((hwnd, rect, proc, title))
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(callback, None)
    except Exception:
        pass
    return found


def retangulo_ativo(escala=1.0):
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None
    try:
        if win32gui.GetClassName(hwnd) in SHELL_CLASSES:
            return None
        return frame_rect_nativo(hwnd)
    except Exception:
        return None


def sem_foco_nativo(janela_id):
    try:
        hwnd = int(janela_id)
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        style |= win32con.WS_EX_NOACTIVATE | win32con.WS_EX_TOOLWINDOW
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)
        flags = (
            win32con.SWP_NOMOVE
            | win32con.SWP_NOSIZE
            | win32con.SWP_NOACTIVATE
            | win32con.SWP_NOOWNERZORDER
            | win32con.SWP_FRAMECHANGED
        )
        win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
    except Exception:
        pass


def iniciar_atalho(callback):
    pronto = threading.Event()
    resultado = {"ok": False}

    def laco():
        global _HOTKEY_TID
        user32 = ctypes.windll.user32
        _HOTKEY_TID = ctypes.windll.kernel32.GetCurrentThreadId()
        resultado["ok"] = bool(user32.RegisterHotKey(
            None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, ord("B")
        ))
        pronto.set()
        if not resultado["ok"]:
            log("[pânico] não deu para registrar o atalho (outro programa usa?)")
            return
        try:
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    callback()
        finally:
            try:
                user32.UnregisterHotKey(None, HOTKEY_ID)
            except Exception:
                pass
            _HOTKEY_TID = None

    threading.Thread(target=laco, name="PestinhaHotkey", daemon=True).start()
    pronto.wait(2.0)
    return resultado["ok"]


def parar_atalho():
    tid = _HOTKEY_TID
    if tid is not None:
        try:
            _USER32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
        except Exception:
            pass
