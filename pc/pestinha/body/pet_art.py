from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPixmap

from ..paths import Paths

BUILTIN_ART_IDS = ("bryan", "jorge", "mimir", "luna", "lula", "palacio", "lupy", "dokkie", "delphy", "luke")
ATLAS_INDEX = {"bryan": 0, "jorge": 1, "mimir": 2, "luna": 3}
STANDALONE_ART_FILES = {
    "lula": "presidente-hd.png",
    "palacio": "palacio-hd.png",
    "lupy": "lupy-hd.png",
    "dokkie": "dokkie-hd.png",
    "delphy": "delphy-hd.png",
    "luke": "luke-hd.png",
}
PRESERVE_ART_PALETTE = frozenset({"palacio", "lupy", "dokkie", "delphy", "luke"})
SIGNATURE_ACCESSORIES = {
    "bryan": set(),
    "jorge": {"gravata"},
    "mimir": {"elmo_viking"},
    "luna": {"laco"},
    "lula": {"barba", "faixa"},
    "palacio": {"colar_pizza"},
    "lupy": {"juba_neon"},
    "dokkie": {"coleira_goodboy"},
    "delphy": {"chapeu_chef"},
    "luke": {"chifres_dragao"},
}
BAKED_ACCESSORIES = {
    "luke": {"chifres_dragao", "coleira_goodboy"},
}
EYE_OFFSETS = {
    "bryan": (0.78, 0.80, 0.0),
    "jorge": (0.78, 0.80, -8.0),
    "mimir": (0.78, 0.80, 9.0),
    "luna": (0.78, 0.80, 7.0),
    "lula": (0.78, 0.65, -5.0),
    "palacio": (0.72, 0.69, -0.5),
    "lupy": (0.62, 0.58, -0.5),
    "dokkie": (0.74, 0.69, 1.5),
    "delphy": (0.72, 0.62, 6.5),
    "luke": (0.69, 0.63, -3.5),
}

_ATLAS_CACHE: dict[str, QImage] = {}
_MISSING_PATHS: set[str] = set()
_MASK_CACHE: dict[tuple[str, str, int], np.ndarray] = {}
_PIXMAP_CACHE: OrderedDict[tuple[str, str, str, int], QPixmap] = OrderedDict()
_MAX_CACHE = 16


def clear_cache():
    _PIXMAP_CACHE.clear()
    _ATLAS_CACHE.clear()
    _MASK_CACHE.clear()
    _MISSING_PATHS.clear()


def cache_memory_bytes() -> int:
    total = 0
    for pm in _PIXMAP_CACHE.values():
        total += pm.width() * pm.height() * 4
    return total


def resolve_art_id(pet_id: str | None, acessorios: tuple | dict | None) -> tuple[str, set[str]]:
    pid = str(pet_id or "").lower()
    ac_keys = set(dict(acessorios).keys()) if acessorios else set()
    if pid in PRESERVE_ART_PALETTE:
        sig = SIGNATURE_ACCESSORIES.get(pid, set())
        return pid, set(BAKED_ACCESSORIES.get(pid, sig))
    if pid in SIGNATURE_ACCESSORIES:
        sig = SIGNATURE_ACCESSORIES[pid]
        if sig.issubset(ac_keys):
            return pid, set(BAKED_ACCESSORIES.get(pid, sig))
        return "bryan", set()
    return "bryan", set()


def eye_params_for_art(art_id: str) -> tuple[float, float, float]:
    return EYE_OFFSETS.get(art_id, (0.78, 0.80, 0.0))


def _load_source_image(path: Path) -> QImage | None:
    key = str(path)
    if key in _MISSING_PATHS:
        return None
    if not path.is_file():
        _MISSING_PATHS.add(key)
        return None
    img = QImage(key)
    if img.isNull():
        _MISSING_PATHS.add(key)
        return None
    return img.convertToFormat(QImage.Format_RGBA8888)


def _clean_isolated_alpha(rgba: np.ndarray):
    h, w, _ = rgba.shape
    mask = rgba[:, :, 3] >= 64
    if not mask.any():
        return
    ys_all, xs_all = np.nonzero(mask)
    y0, y1 = int(ys_all.min()), int(ys_all.max()) + 1
    x0, x1 = int(xs_all.min()), int(xs_all.max()) + 1
    sub = mask[y0:y1, x0:x1]
    sh, sw = sub.shape
    labels = np.zeros((sh, sw), dtype=np.int32)
    cur_label = 0
    best_label = 0
    best_count = 0
    parent: list[int] = [0]

    def _find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for r in range(sh):
        row = sub[r]
        if not row.any():
            continue
        prev_row = labels[r - 1] if r > 0 else None
        cur_row = labels[r]
        c = 0
        while c < sw:
            if not row[c]:
                c += 1
                continue
            start = c
            while c < sw and row[c]:
                c += 1
            above = prev_row[start:c] if prev_row is not None else None
            if above is not None:
                nz = above[above > 0]
                if nz.size > 0:
                    root = _find(int(nz[0]))
                    for val in np.unique(nz):
                        rv = _find(int(val))
                        if rv != root:
                            parent[rv] = root
                    cur_row[start:c] = root
                    continue
            cur_label += 1
            parent.append(cur_label)
            cur_row[start:c] = cur_label

    if cur_label == 0:
        return
    lut = np.zeros(cur_label + 1, dtype=np.int32)
    for i in range(1, cur_label + 1):
        lut[i] = _find(i)
    resolved = lut[labels]
    counts = np.bincount(resolved.ravel())
    if counts.size <= 1:
        return
    counts[0] = 0
    best_label = int(np.argmax(counts))
    best_count = int(counts[best_label])
    if best_count <= 0:
        return
    keep = np.zeros((h, w), dtype=np.bool_)
    keep[y0:y1, x0:x1] = resolved == best_label
    rgba[~keep, 3] = 0


def _recolor_frame_hsv(rgba: np.ndarray, art_id: str, frame_color: QColor):
    if art_id in PRESERVE_ART_PALETTE:
        return
    rgb = rgba[:, :, :3].astype(np.float32) / 255.0
    alpha = rgba[:, :, 3]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    hue = np.zeros_like(cmax)
    nz = delta > 1e-5
    rm = nz & (cmax == r)
    gm = nz & (cmax == g)
    bm = nz & (cmax == b)
    hue[rm] = (60.0 * (((g[rm] - b[rm]) / delta[rm]) % 6.0))
    hue[gm] = (60.0 * (((b[gm] - r[gm]) / delta[gm]) + 2.0))
    hue[bm] = (60.0 * (((r[bm] - g[bm]) / delta[bm]) + 4.0))
    sat = np.where(cmax > 1e-5, delta / np.maximum(cmax, 1e-5), 0.0)
    val = cmax

    if art_id == "lula":
        border = (alpha >= 8) & (sat > 0.55) & ((hue < 12.0) | (hue > 345.0))
    else:
        border = (alpha >= 8) & (sat > 0.55) & (hue > 75.0) & (hue < 150.0)
    if not border.any():
        return

    th, ts, tv, _ = frame_color.getHsvF()
    th_deg = (max(0.0, th) * 360.0) % 360.0
    ns = np.clip(sat[border] * ts, 0.0, 1.0)
    nv = np.clip(val[border] * (0.45 + 0.55 * tv), 0.0, 1.0)
    nh = np.full_like(ns, th_deg)

    c = nv * ns
    x = c * (1.0 - np.abs(((nh / 60.0) % 2.0) - 1.0))
    m = nv - c
    sector = int(th_deg // 60.0) % 6
    if sector == 0:
        rr, gg, bb = c, x, np.zeros_like(c)
    elif sector == 1:
        rr, gg, bb = x, c, np.zeros_like(c)
    elif sector == 2:
        rr, gg, bb = np.zeros_like(c), c, x
    elif sector == 3:
        rr, gg, bb = np.zeros_like(c), x, c
    elif sector == 4:
        rr, gg, bb = x, np.zeros_like(c), c
    else:
        rr, gg, bb = c, np.zeros_like(c), x

    rgba[border, 0] = np.clip((rr + m) * 255.0, 0.0, 255.0).astype(np.uint8)
    rgba[border, 1] = np.clip((gg + m) * 255.0, 0.0, 255.0).astype(np.uint8)
    rgba[border, 2] = np.clip((bb + m) * 255.0, 0.0, 255.0).astype(np.uint8)


def load_pet_art(
    art_id: str,
    frame_color: QColor,
    art_dir: Path | None = None,
    size: int = 220,
) -> QPixmap | None:
    aid = art_id if art_id in BUILTIN_ART_IDS else "bryan"
    folder = Path(art_dir) if art_dir is not None else Paths().art
    col_hex = frame_color.name().lower()
    cache_key = (str(folder), aid, col_hex, int(size))
    if cache_key in _PIXMAP_CACHE:
        _PIXMAP_CACHE.move_to_end(cache_key)
        return _PIXMAP_CACHE[cache_key]

    standalone = STANDALONE_ART_FILES.get(aid)
    if standalone:
        src = _load_source_image(folder / standalone)
        if src is None:
            return None
        crop = src
    else:
        atlas = _load_source_image(folder / "pets-hd.png")
        if atlas is None:
            return None
        idx = ATLAS_INDEX.get(aid, 0)
        cw = atlas.width() // 3
        ch = atlas.height() // 2
        crop = atlas.copy((idx % 3) * cw, (idx // 3) * ch, cw, ch)

    scaled = crop.scaled(int(size), int(size), Qt.KeepAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
    w, h = scaled.width(), scaled.height()
    bpl = scaled.bytesPerLine()
    buf = np.frombuffer(scaled.constBits(), dtype=np.uint8).reshape((h, bpl))
    rgba = buf[:, : w * 4].reshape((h, w, 4)).copy()

    mask_key = (str(folder), aid, int(size))
    cached_mask = _MASK_CACHE.get(mask_key)
    if cached_mask is not None and cached_mask.shape == (h, w):
        rgba[~cached_mask, 3] = 0
    else:
        _clean_isolated_alpha(rgba)
        _MASK_CACHE[mask_key] = (rgba[:, :, 3] > 0).copy()
    _recolor_frame_hsv(rgba, aid, frame_color)

    out_img = QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888).copy()
    pm = QPixmap.fromImage(out_img)
    _PIXMAP_CACHE[cache_key] = pm
    while len(_PIXMAP_CACHE) > _MAX_CACHE:
        _PIXMAP_CACHE.popitem(last=False)
    return pm
