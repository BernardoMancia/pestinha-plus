import os
import re
import threading

from ._comum import rodar
from PySide6.QtWidgets import QApplication
try:
    from quickmachotkey import quickHotKey, mask
    from quickmachotkey.constants import (
        kVK_ANSI_B,
        controlKey,
        cmdKey,
        shiftKey,
    )
except ImportError:
    quickHotKey = mask = None
    kVK_ANSI_B = controlKey = cmdKey = shiftKey = 0

LARGURA_MINIMA, ALTURA_MINIMA = 120, 60
OPCOES_NA_TELA = (1 << 0) | (1 << 4)
JANELA_NULA = 0
_hotkey = None

def _quartz():
    try:
        import Quartz
        return Quartz
    except Exception:
        return None


def _programa_da_frente():
    try:
        from AppKit import NSWorkspace
        return NSWorkspace.sharedWorkspace().frontmostApplication()
    except Exception:
        return None


def ocioso_do_ioreg(texto):
    achado = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', texto)
    return int(achado.group(1)) / 1e9 if achado else 0.0


def ocioso_segundos():
    quartz = _quartz()
    if quartz is not None:
        try:
            return float(quartz.CGEventSourceSecondsSinceLastEventType(
                quartz.kCGEventSourceStateCombinedSessionState, quartz.kCGAnyInputEventType))
        except Exception:
            pass
    return ocioso_do_ioreg(rodar(["ioreg", "-c", "IOHIDSystem", "-d", "4"]) or "")


def processo_ativo():
    app = _programa_da_frente()
    nome = app.localizedName() if app is not None else None
    return str(nome).lower() if nome else "unknown"


def _rect_de(bounds):
    return (bounds["X"], bounds["Y"], bounds["X"] + bounds["Width"], bounds["Y"] + bounds["Height"])


def _grande_o_bastante(rect):
    return rect[2] - rect[0] >= LARGURA_MINIMA and rect[3] - rect[1] >= ALTURA_MINIMA


def _escalar(rect, escala):
    return tuple(valor * escala for valor in rect)


def janela_da_frente(janelas, pid):
    for janela in janelas:
        if janela.get("kCGWindowOwnerPID") != pid or janela.get("kCGWindowLayer", 1) != 0:
            continue
        rect = _rect_de(janela["kCGWindowBounds"])
        if _grande_o_bastante(rect):
            return rect
    return None


def janelas_de(janelas, meu_pid, excluir, escala):
    achadas = []
    for janela in janelas:
        if janela.get("kCGWindowLayer") != 0 or janela.get("kCGWindowOwnerPID") == meu_pid:
            continue
        rect = _rect_de(janela["kCGWindowBounds"])
        janela_id = janela.get("kCGWindowNumber")
        if not _grande_o_bastante(rect) or janela_id in excluir:
            continue
        achadas.append((janela_id, _escalar(rect, escala), False))
    return achadas


def _cobre(rect, tela):
    return rect[0] <= tela[0] and rect[1] <= tela[1] and rect[2] >= tela[2] and rect[3] >= tela[3]


def _listar(quartz):
    return list(quartz.CGWindowListCopyWindowInfo(OPCOES_NA_TELA, JANELA_NULA) or [])


def retangulo_ativo(escala=1.0):
    quartz, app = _quartz(), _programa_da_frente()
    if quartz is None or app is None:
        return None
    rect = janela_da_frente(_listar(quartz), app.processIdentifier())
    return _escalar(rect, escala) if rect else None


def tela_cheia():
    quartz = _quartz()
    rect = retangulo_ativo(1.0)
    if quartz is None or rect is None:
        return False
    tela = quartz.CGDisplayBounds(quartz.CGMainDisplayID())
    return _cobre(rect, (tela.origin.x, tela.origin.y, tela.origin.x + tela.size.width,
                         tela.origin.y + tela.size.height))


def janelas_visiveis(excluir, escala=1.0):
    quartz = _quartz()
    if quartz is None:
        return []
    return janelas_de(_listar(quartz), os.getpid(), excluir, escala)


def sem_foco_nativo(janela_id):
    pass


def iniciar_atalho(callback):
    global _hotkey

    if _hotkey is not None:
        return True

    if threading.current_thread() is not threading.main_thread() or (
        app := QApplication.instance()
    ) is None:
        return False

    try:
        _hotkey = quickHotKey(
            virtualKey=kVK_ANSI_B,
            modifierMask=mask(controlKey, cmdKey, shiftKey),
        )(lambda: callback())

        app.aboutToQuit.connect(_hotkey.unregister)
        return True

    except Exception:
        return False
