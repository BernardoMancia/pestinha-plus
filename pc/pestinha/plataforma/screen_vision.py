from __future__ import annotations

import base64
import sys

import psutil
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage


def get_foreground_window_info() -> tuple[str, str]:
    if sys.platform != "win32":
        return "", ""
    try:
        import win32gui
        import win32process

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return "", ""
        title = win32gui.GetWindowText(hwnd).strip()[:160]
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        proc = psutil.Process(pid).name().lower() if pid else ""
        return proc, title
    except Exception:
        return "", ""


def _pick_qscreen(screen_rect=None):
    screens = QGuiApplication.screens()
    if not screens:
        return QGuiApplication.primaryScreen()
    if screen_rect is not None and len(screen_rect) == 4:
        cx = (screen_rect[0] + screen_rect[2]) / 2.0
        cy = (screen_rect[1] + screen_rect[3]) / 2.0
        for s in screens:
            g = s.geometry()
            if g.x() <= cx <= g.x() + g.width() and g.y() <= cy <= g.y() + g.height():
                return s
    return QGuiApplication.primaryScreen()


def capture_screen_stats(screen_rect=None, prev_sig: list[float] | None = None) -> dict:
    sc = _pick_qscreen(screen_rect)
    if sc is None:
        return {"brightness": 0.4, "saturation": 0.2, "delta": 0.0, "signature": []}
    try:
        pix = sc.grabWindow(0)
        if pix.isNull():
            return {"brightness": 0.4, "saturation": 0.2, "delta": 0.0, "signature": []}
        img = pix.toImage().scaled(32, 18, Qt.IgnoreAspectRatio, Qt.FastTransformation).convertToFormat(QImage.Format_RGB888)
        w, h = img.width(), img.height()
        bpl = img.bytesPerLine()
        raw = bytes(img.constBits())
        total_b = 0.0
        total_s = 0.0
        sig: list[float] = []
        n = max(1, w * h)
        for y in range(h):
            row = raw[y * bpl: y * bpl + w * 3]
            for x in range(w):
                r = row[x * 3] / 255.0
                g = row[x * 3 + 1] / 255.0
                b = row[x * 3 + 2] / 255.0
                mx = max(r, g, b)
                mn = min(r, g, b)
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                total_b += lum
                total_s += (mx - mn) / mx if mx > 1e-4 else 0.0
                if (x % 4 == 0) and (y % 3 == 0):
                    sig.append(lum)
        brightness = total_b / n
        saturation = total_s / n
        delta = 0.0
        if prev_sig and len(prev_sig) == len(sig):
            delta = sum(abs(a - b) for a, b in zip(prev_sig, sig)) / max(1, len(sig))
        return {
            "brightness": round(brightness, 3),
            "saturation": round(saturation, 3),
            "delta": round(delta, 3),
            "signature": sig,
        }
    except Exception:
        return {"brightness": 0.4, "saturation": 0.2, "delta": 0.0, "signature": []}


def capture_jpeg_b64(screen_rect=None, max_width: int = 960, quality: int = 65) -> str:
    sc = _pick_qscreen(screen_rect)
    if sc is None:
        return ""
    try:
        pix = sc.grabWindow(0)
        if pix.isNull():
            return ""
        img = pix.toImage()
        if img.width() > max_width:
            img = img.scaledToWidth(int(max_width), Qt.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        ok = img.save(buf, "JPG", int(max(30, min(90, quality))))
        buf.close()
        if not ok:
            return ""
        return base64.b64encode(bytes(buf.data())).decode("ascii")
    except Exception:
        return ""
