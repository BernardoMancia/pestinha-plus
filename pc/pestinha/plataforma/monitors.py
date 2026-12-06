from __future__ import annotations

import sys
import time

from PySide6.QtGui import QGuiApplication

_MON_CACHE_TS = 0.0
_MON_CACHE_VAL: list[tuple[tuple[float, float, float, float], bool]] = []


def invalidate_monitor_cache():
    global _MON_CACHE_TS
    _MON_CACHE_TS = 0.0


def _rect_tuple(qrect) -> tuple[float, float, float, float]:
    return (
        float(qrect.x()),
        float(qrect.y()),
        float(qrect.x() + qrect.width()),
        float(qrect.y() + qrect.height()),
    )


def _clean_name(name: str, index: int) -> str:
    raw = str(name or "").replace("|", "").strip()
    return raw if raw else f"Monitor {index + 1}"


def screen_infos() -> list[dict]:
    primary = QGuiApplication.primaryScreen()
    all_screens = list(QGuiApplication.screens())
    if not all_screens:
        if primary is not None:
            all_screens = [primary]
        else:
            return [{
                "index": 0,
                "name": "Principal",
                "label": "Tela 1 · Principal (Principal)",
                "primary": True,
                "avail": (0.0, 0.0, 1280.0, 720.0),
                "geom": (0.0, 0.0, 1280.0, 720.0),
                "dpr": 1.0,
            }]
    ordered = []
    if primary in all_screens:
        ordered.append(primary)
    for sc in all_screens:
        if sc not in ordered:
            ordered.append(sc)
    infos: list[dict] = []
    for idx, sc in enumerate(ordered):
        is_primary = sc == primary
        name = _clean_name(sc.name(), idx)
        avail = _rect_tuple(sc.availableGeometry())
        geom = _rect_tuple(sc.geometry())
        dpr = float(sc.devicePixelRatio() or 1.0)
        suffix = " (Principal)" if is_primary else ""
        infos.append({
            "index": idx,
            "name": name,
            "label": f"Tela {idx + 1} · {name}{suffix}",
            "primary": is_primary,
            "avail": avail,
            "geom": geom,
            "dpr": dpr,
            "screen": sc,
        })
    return infos


def active_screen_rects(multi_monitor: bool = True) -> list[tuple[float, float, float, float]]:
    infos = screen_infos()
    if not multi_monitor:
        return [infos[0]["avail"]]
    return [info["avail"] for info in infos]


def _win32_physical_monitors() -> list[tuple[tuple[float, float, float, float], bool]]:
    global _MON_CACHE_TS, _MON_CACHE_VAL
    if sys.platform != "win32":
        return []
    now = time.monotonic()
    if _MON_CACHE_TS and (now - _MON_CACHE_TS) < 2.0:
        return _MON_CACHE_VAL
    try:
        import win32api
        out = []
        for hmon, _hdc, _rect in win32api.EnumDisplayMonitors():
            info = win32api.GetMonitorInfo(hmon)
            m = info["Monitor"]
            is_primary = bool(info.get("Flags", 0) & 1)
            out.append(((float(m[0]), float(m[1]), float(m[2]), float(m[3])), is_primary))
        out.sort(key=lambda item: (0 if item[1] else 1, item[0][0], item[0][1]))
        _MON_CACHE_VAL = out
        _MON_CACHE_TS = now
        return out
    except Exception:
        return []


def physical_to_logical_rect(
    rect: tuple[float, float, float, float],
    infos: list[dict] | None = None,
) -> tuple[float, float, float, float]:
    l, t, r, b = float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])
    sc_infos = infos if infos is not None else screen_infos()
    if not sc_infos:
        return (l, t, r, b)
    dprs = {round(float(i["dpr"]), 3) for i in sc_infos}
    if len(dprs) == 1:
        dpr = next(iter(dprs)) or 1.0
        return (l / dpr, t / dpr, r / dpr, b / dpr)
    phys_list = _win32_physical_monitors()
    if len(phys_list) == len(sc_infos):
        mid_x, mid_y = (l + r) / 2.0, (t + b) / 2.0
        matched_idx = None
        for idx, (pm, _is_p) in enumerate(phys_list):
            if pm[0] <= mid_x <= pm[2] and pm[1] <= mid_y <= pm[3]:
                matched_idx = idx
                break
        if matched_idx is not None:
            pm = phys_list[matched_idx][0]
            lg = sc_infos[matched_idx]["geom"]
            pw = max(1.0, pm[2] - pm[0])
            ph = max(1.0, pm[3] - pm[1])
            lw = lg[2] - lg[0]
            lh = lg[3] - lg[1]
            sx = lw / pw
            sy = lh / ph
            return (
                lg[0] + (l - pm[0]) * sx,
                lg[1] + (t - pm[1]) * sy,
                lg[0] + (r - pm[0]) * sx,
                lg[1] + (b - pm[1]) * sy,
            )
    dpr = float(sc_infos[0]["dpr"] or 1.0)
    return (l / dpr, t / dpr, r / dpr, b / dpr)
