from __future__ import annotations

import math
import random
from collections import deque

ScreenRect = tuple[float, float, float, float]

SEAM_GAP = 100.0
STEP_SMOOTH_MAX = 56.0
STEP_JUMP_MAX = 520.0


def normalize_screens(screens, fallback: ScreenRect | None = None) -> list[ScreenRect]:
    out: list[ScreenRect] = []
    if screens:
        for item in screens:
            if item is None or len(item) != 4:
                continue
            l, t, r, b = float(item[0]), float(item[1]), float(item[2]), float(item[3])
            if r > l and b > t:
                out.append((l, t, r, b))
    if not out and fallback is not None:
        l, t, r, b = float(fallback[0]), float(fallback[1]), float(fallback[2]), float(fallback[3])
        if r > l and b > t:
            out.append((l, t, r, b))
    return out


def union_bounds(screens: list[ScreenRect]) -> ScreenRect:
    return (
        min(s[0] for s in screens),
        min(s[1] for s in screens),
        max(s[2] for s in screens),
        max(s[3] for s in screens),
    )


def screen_contains_point(x: float, y: float, rect: ScreenRect, pad: float = 0.0) -> bool:
    return (rect[0] - pad) <= x <= (rect[2] + pad) and (rect[1] - pad) <= y <= (rect[3] + pad)


def _dist_sq_to_rect(x: float, y: float, rect: ScreenRect) -> float:
    cx = min(rect[2], max(rect[0], x))
    cy = min(rect[3], max(rect[1], y))
    dx = x - cx
    dy = y - cy
    return dx * dx + dy * dy


def screen_index_for_point(x: float, y: float, screens: list[ScreenRect]) -> int:
    for idx, rect in enumerate(screens):
        if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
            return idx
    best_idx = 0
    best_dist = float("inf")
    for idx, rect in enumerate(screens):
        d = _dist_sq_to_rect(x, y, rect)
        if d < best_dist:
            best_dist = d
            best_idx = idx
    return best_idx


def screen_for_point(x: float, y: float, screens: list[ScreenRect]) -> ScreenRect:
    return screens[screen_index_for_point(x, y, screens)]


def _vertical_overlap(a: ScreenRect, b: ScreenRect) -> float:
    return min(a[3], b[3]) - max(a[1], b[1])


def _horizontal_overlap(a: ScreenRect, b: ScreenRect) -> float:
    return min(a[2], b[2]) - max(a[0], b[0])


def find_neighbor(
    cur_idx: int,
    direction: str,
    pos_coord: float,
    screens: list[ScreenRect],
    gap: float = SEAM_GAP,
    include_step_up: bool = False,
) -> int | None:
    if len(screens) < 2 or not (0 <= cur_idx < len(screens)):
        return None
    cur = screens[cur_idx]
    candidates: list[tuple[float, float, int]] = []
    for idx, cand in enumerate(screens):
        if idx == cur_idx:
            continue
        if direction == "left":
            seam = cur[0] - cand[2]
            if not (-24.0 <= seam <= gap):
                continue
            ov = _vertical_overlap(cur, cand)
            if ov <= 0.0 and not include_step_up:
                continue
            if cand[1] - 12.0 <= pos_coord <= cand[3] + 12.0:
                dy = 0.0
            elif include_step_up and (cur[3] - cand[3]) <= STEP_JUMP_MAX and (cand[1] <= cur[3]):
                dy = abs(pos_coord - min(cand[3], max(cand[1], pos_coord)))
            else:
                continue
            candidates.append((dy, abs(seam), idx))
        elif direction == "right":
            seam = cand[0] - cur[2]
            if not (-24.0 <= seam <= gap):
                continue
            ov = _vertical_overlap(cur, cand)
            if ov <= 0.0 and not include_step_up:
                continue
            if cand[1] - 12.0 <= pos_coord <= cand[3] + 12.0:
                dy = 0.0
            elif include_step_up and (cur[3] - cand[3]) <= STEP_JUMP_MAX and (cand[1] <= cur[3]):
                dy = abs(pos_coord - min(cand[3], max(cand[1], pos_coord)))
            else:
                continue
            candidates.append((dy, abs(seam), idx))
        elif direction == "up":
            seam = cur[1] - cand[3]
            if not (-24.0 <= seam <= gap):
                continue
            if _horizontal_overlap(cur, cand) <= 0.0:
                continue
            if cand[0] - 12.0 <= pos_coord <= cand[2] + 12.0:
                candidates.append((0.0, abs(seam), idx))
        elif direction == "down":
            seam = cand[1] - cur[3]
            if not (-24.0 <= seam <= gap):
                continue
            if _horizontal_overlap(cur, cand) <= 0.0:
                continue
            if cand[0] - 12.0 <= pos_coord <= cand[2] + 12.0:
                candidates.append((0.0, abs(seam), idx))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][2]


def horizontal_neighbors(cur_idx: int, screens: list[ScreenRect], gap: float = SEAM_GAP) -> list[int]:
    if not (0 <= cur_idx < len(screens)):
        return []
    cur = screens[cur_idx]
    out: list[int] = []
    for idx, cand in enumerate(screens):
        if idx == cur_idx:
            continue
        seam_l = cur[0] - cand[2]
        seam_r = cand[0] - cur[2]
        adjacent = (-24.0 <= seam_l <= gap) or (-24.0 <= seam_r <= gap)
        if not adjacent:
            continue
        step_up = cur[3] - cand[3]
        if _vertical_overlap(cur, cand) > 20.0 and step_up <= STEP_JUMP_MAX:
            out.append(idx)
    return out


def has_horizontal_path(src_idx: int, dst_idx: int, screens: list[ScreenRect], gap: float = SEAM_GAP) -> bool:
    if src_idx == dst_idx:
        return True
    if not (0 <= src_idx < len(screens) and 0 <= dst_idx < len(screens)):
        return False
    seen = {src_idx}
    q = deque([src_idx])
    while q:
        cur = q.popleft()
        for nb in horizontal_neighbors(cur, screens, gap=gap):
            if nb == dst_idx:
                return True
            if nb not in seen:
                seen.add(nb)
                q.append(nb)
    return False


def clamp_point_to_screen(x: float, y: float, ex: float, ey: float, rect: ScreenRect) -> tuple[float, float]:
    lo_x = rect[0] + ex
    hi_x = rect[2] - ex
    lo_y = rect[1] + ey
    hi_y = rect[3] - ey
    nx = (rect[0] + rect[2]) / 2.0 if lo_x > hi_x else min(hi_x, max(lo_x, x))
    ny = (rect[1] + rect[3]) / 2.0 if lo_y > hi_y else min(hi_y, max(lo_y, y))
    return nx, ny


def pick_other_screen_target(
    cur_idx: int,
    screens: list[ScreenRect],
    margin: float = 110.0,
) -> tuple[int, float, float] | None:
    if len(screens) < 2:
        return None
    others = [i for i in range(len(screens)) if i != cur_idx]
    dst_idx = random.choice(others)
    l, t, r, b = screens[dst_idx]
    w = r - l
    edge_m = min(margin, max(20.0, w * 0.12))
    lo = l + edge_m
    hi = r - edge_m
    if 0 <= cur_idx < len(screens):
        cl, _ct, cr, _cb = screens[cur_idx]
        seam_m = min(w * 0.32, max(margin, 240.0))
        if abs(l - cr) <= SEAM_GAP + 24.0:
            lo = max(lo, l + seam_m)
        elif abs(cl - r) <= SEAM_GAP + 24.0:
            hi = min(hi, r - seam_m)
    tx = random.uniform(lo, hi) if hi > lo else (l + r) / 2.0
    ty = b - 60.0
    return dst_idx, tx, ty


def step_jump_velocity(height_diff: float, gravity: float, clearance: float = 80.0) -> float:
    rise = max(40.0, float(height_diff) + float(clearance))
    return -math.sqrt(2.0 * max(1.0, float(gravity)) * rise)
