from ..log import log
from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from ..body.pet import set_no_activate
from ..mathutil import valor_real
from ..store import read_json, write_json


def load_positions(path):
    data = read_json(path, default={})
    return data if isinstance(data, dict) else {}


def save_position(path, key, x, y):
    data = load_positions(path)
    data[key] = [x, y]
    try:
        write_json(path, data)
    except OSError as error:
        log(f"[painel] não salvou a posição: {error}")


def posicao_acessivel(salva, padrao, tamanho):
        candidatos = []
        try:
            x, y = salva
            candidatos.append((valor_real(x, -1e5, 1e5), valor_real(y, -1e5, 1e5)))
        except (TypeError, ValueError):
            pass
        candidatos.append((padrao[0], padrao[1]))
        telas = [s.availableGeometry() for s in QGuiApplication.screens()]
        for x, y in candidatos:
            retangulo = QRect(int(x), int(y), tamanho[0], tamanho[1])
            if any(t.intersects(retangulo) for t in telas):
                return int(x), int(y)
        tela = QGuiApplication.primaryScreen().availableGeometry()
        return tela.x() + 20, tela.y() + 20


class FloatingWidget(QWidget):
    def __init__(self, app, key, title, size, minimum, default_pos):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool
                         | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.app = app
        self.key = key
        self.setWindowTitle(title)
        self.resize(*size)
        self.setMinimumSize(*minimum)
        self._grab = None
        saved = load_positions(app.paths.panels).get(key)
        self.move(*posicao_acessivel(saved, default_pos, size))

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._grab = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._botao = event.button()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            self.move(event.globalPosition().toPoint() - self._grab)

    def mouseReleaseEvent(self, event):
        if self._grab is not None and event.button() == getattr(self, "_botao", Qt.LeftButton):
            self._grab = None
            save_position(self.app.paths.panels, self.key, self.x(), self.y())
