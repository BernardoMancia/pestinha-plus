def valor_real(valor, minimo=float("-inf"), maximo=float("inf")):
    x = float(valor)
    if x != x or not minimo <= x <= maximo:
        raise ValueError(f"valor fora do domínio: {valor!r}")
    return x


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x
