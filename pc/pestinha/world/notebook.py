from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPen, QPixmap
from .arrastavel import FloatingWidget

NOTEBOOK_W, NOTEBOOK_H = 110, 70
SPRITE_W = 150
MARGEM_TELA = 24


def _default_position(size):
    screen = QGuiApplication.primaryScreen().availableGeometry()
    return (screen.right() - size[0] - MARGEM_TELA, screen.bottom() - size[1] - MARGEM_TELA)


def load_notebook_sprite(path):
    if not path.exists():
        return None
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    return pixmap.scaledToWidth(SPRITE_W, Qt.SmoothTransformation)


class Notebook(FloatingWidget):

    def __init__(self, app):
        self.sprite = load_notebook_sprite(app.conteudo.notebook)
        size = (self.sprite.width(), self.sprite.height()) if self.sprite else (NOTEBOOK_W, NOTEBOOK_H)
        super().__init__(app, "notebook", f"Notebook do {app.nome}", size, size, _default_position(size))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.working = False

    def set_working(self, working):
        if working != self.working:
            self.working = working
            self.update()

    def paintEvent(self, _event):
        if self.sprite is not None:
            self._paint_sprite()
        else:
            self._paint_desenho()

    def _paint_sprite(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(0, 0, self.sprite)
        if self.working:
            p.setPen(QPen(QColor("#63e56f"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
        p.end()

    def _paint_desenho(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tampa = QRectF(4, 3, NOTEBOOK_W - 8, NOTEBOOK_H - 14)
        gradiente = QLinearGradient(tampa.topLeft(), tampa.bottomLeft())
        gradiente.setColorAt(0.0, QColor("#5d6165"))
        gradiente.setColorAt(1.0, QColor("#3b3e41"))
        borda = QColor("#63e56f") if self.working else QColor("#24272a")
        p.setPen(QPen(borda, 2.5 if self.working else 1.2))
        p.setBrush(gradiente)
        p.drawRoundedRect(tampa, 6, 6)
        base = QRectF(2, NOTEBOOK_H - 13, NOTEBOOK_W - 4, 9)
        prata = QLinearGradient(base.topLeft(), base.bottomLeft())
        prata.setColorAt(0.0, QColor("#d9dcdf"))
        prata.setColorAt(1.0, QColor("#959a9f"))
        p.setPen(QPen(QColor("#5a5e62"), 1))
        p.setBrush(prata)
        p.drawRoundedRect(base, 3, 3)
        p.end()
