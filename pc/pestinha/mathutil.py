import math


def valor_real(valor, minimo=float("-inf"), maximo=float("inf")):
    x = float(valor)
    if not math.isfinite(x) or not minimo <= x <= maximo:
        raise ValueError(f"valor fora do domínio: {valor!r}")
    return x


def clamp(x, lo=0.0, hi=1.0):
    if not isinstance(x, (int, float)) or math.isnan(x):
        return lo
    if x == float("inf"):
        return hi
    if x == float("-inf"):
        return lo
    return lo if x < lo else hi if x > hi else x


def safe_float(value, default=0.0, lo=None, hi=None):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(x):
        return float(default)
    if lo is not None and x < lo:
        x = float(lo)
    if hi is not None and x > hi:
        x = float(hi)
    return x


def safe_int(value, default=0, lo=None, hi=None):
    try:
        if isinstance(value, bool):
            x = int(value)
        else:
            f = float(value)
            if not math.isfinite(f):
                return int(default)
            x = int(f)
    except (TypeError, ValueError):
        return int(default)
    if lo is not None and x < lo:
        x = int(lo)
    if hi is not None and x > hi:
        x = int(hi)
    return x
