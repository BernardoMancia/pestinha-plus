import os

import psutil

from ._comum import atalho_pynput, rodar

LARGURA_MINIMA, ALTURA_MINIMA = 120, 60


def parse_geometria(texto):
    campos = {}
    for linha in (texto or "").splitlines():
        if "=" in linha:
            chave, valor = linha.split("=", 1)
            campos[chave.strip()] = valor.strip()
    try:
        x, y = int(campos["X"]), int(campos["Y"])
        return (x, y, x + int(campos["WIDTH"]), y + int(campos["HEIGHT"]))
    except (KeyError, ValueError):
        return None


def parse_wmctrl(texto, meu_pid, excluir):
    achadas = []
    for linha in (texto or "").splitlines():
        partes = linha.split(None, 8)
        if len(partes) < 8:
            continue
        try:
            janela_id, pid = int(partes[0], 16), int(partes[2])
            x, y, largura, altura = (int(v) for v in partes[3:7])
        except ValueError:
            continue
        if pid == meu_pid or janela_id in excluir or largura < LARGURA_MINIMA or altura < ALTURA_MINIMA:
            continue
        achadas.append((janela_id, (x, y, x + largura, y + altura), False))
    return achadas


def _janela_ativa():
    return (rodar(["xdotool", "getactivewindow"]) or "").strip() or None


def _tela():
    texto = (rodar(["xdotool", "getdisplaygeometry"]) or "").split()
    if len(texto) == 2 and all(v.isdigit() for v in texto):
        return (0, 0, int(texto[0]), int(texto[1]))
    return None


def ocioso_segundos():
    texto = (rodar(["xprintidle"]) or "").strip()
    return int(texto) / 1000.0 if texto.isdigit() else 0.0


def processo_ativo():
    janela = _janela_ativa()
    pid = (rodar(["xdotool", "getwindowpid", janela]) or "").strip() if janela else ""
    try:
        return psutil.Process(int(pid)).name().lower()
    except (ValueError, psutil.Error):
        return "unknown"


def retangulo_ativo(escala=1.0):
    janela = _janela_ativa()
    if janela is None:
        return None
    return parse_geometria(rodar(["xdotool", "getwindowgeometry", "--shell", janela]))


def tela_cheia():
    rect, tela = retangulo_ativo(), _tela()
    if rect is None or tela is None:
        return False
    return rect[0] <= tela[0] and rect[1] <= tela[1] and rect[2] >= tela[2] and rect[3] >= tela[3]


def janelas_visiveis(excluir, escala=1.0):
    return parse_wmctrl(rodar(["wmctrl", "-lGp"]), os.getpid(), excluir)


def sem_foco_nativo(janela_id):
    pass


def iniciar_atalho(callback):
    return atalho_pynput(callback)
