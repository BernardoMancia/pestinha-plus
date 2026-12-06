from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPen, QPixmap
from ..core.pet_computer import PETOS_APPS
from ..core.shop import NOTEBOOK_THEMES
from .arrastavel import FloatingWidget

NOTEBOOK_W, NOTEBOOK_H = 114, 72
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
    clicked = Signal()

    def __init__(self, app):
        self.sprite = load_notebook_sprite(app.conteudo.notebook)
        size = (self.sprite.width(), self.sprite.height()) if self.sprite else (NOTEBOOK_W, NOTEBOOK_H)
        super().__init__(app, "notebook", f"Notebook do {app.nome}", size, size, _default_position(size))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.working = False
        self.active_app = ""
        self.theme_id = "classic"
        self._press_pos = None

    def set_working(self, working):
        if working != self.working:
            self.working = working
            self.update()

    def set_active_app(self, app_id: str):
        clean = str(app_id or "")
        if clean != self.active_app:
            self.active_app = clean
            self.update()

    def set_theme(self, theme_id: str):
        clean = theme_id if theme_id in NOTEBOOK_THEMES else "classic"
        if clean != self.theme_id:
            self.theme_id = clean
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        was_click = False
        if event.button() == Qt.LeftButton and self._press_pos is not None:
            moved = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()
            was_click = moved <= 6
            self._press_pos = None
        super().mouseReleaseEvent(event)
        if was_click:
            self.clicked.emit()

    def _accent_color(self) -> QColor:
        app_meta = PETOS_APPS.get(self.active_app)
        if app_meta:
            return QColor(app_meta["cor"])
        th = NOTEBOOK_THEMES.get(self.theme_id, NOTEBOOK_THEMES["classic"])
        return QColor(th["accent"])

    def paintEvent(self, _event):
        if self.sprite is not None and self.theme_id == "classic":
            self._paint_sprite()
        else:
            self._paint_desenho()

    def _paint_sprite(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, self.sprite)
        accent = self._accent_color()
        if self.working or self.active_app:
            p.setPen(QPen(accent, 2.2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
        self._draw_app_badge(p, accent)
        p.end()

    def _paint_desenho(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        th = NOTEBOOK_THEMES.get(self.theme_id, NOTEBOOK_THEMES["classic"])
        accent = self._accent_color()
        w, h = self.width(), self.height()
        tampa = QRectF(4, 3, w - 8, h - 15)
        gradiente = QLinearGradient(tampa.topLeft(), tampa.bottomLeft())
        gradiente.setColorAt(0.0, QColor(th["shell_top"]))
        gradiente.setColorAt(1.0, QColor(th["shell_bot"]))
        borda = accent if (self.working or self.active_app) else QColor("#24272a")
        p.setPen(QPen(borda, 2.4 if (self.working or self.active_app) else 1.2))
        p.setBrush(gradiente)
        p.drawRoundedRect(tampa, 6, 6)
        inner = tampa.adjusted(5, 5, -5, -5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 22, 18, 220))
        p.drawRoundedRect(inner, 3, 3)
        base = QRectF(2, h - 13, w - 4, 9)
        prata = QLinearGradient(base.topLeft(), base.bottomLeft())
        prata.setColorAt(0.0, QColor(th["base"]))
        prata.setColorAt(1.0, QColor(th["shell_bot"]))
        p.setPen(QPen(QColor("#5a5e62"), 1))
        p.setBrush(prata)
        p.drawRoundedRect(base, 3, 3)
        self._draw_app_badge(p, accent)
        p.end()

    def _draw_app_badge(self, p: QPainter, accent: QColor):
        app_meta = PETOS_APPS.get(self.active_app)
        if not app_meta:
            return
        badge = QRectF(10, 10, self.width() - 20, 18)
        p.setPen(QPen(accent, 1.0))
        p.setBrush(QColor(12, 18, 16, 215))
        p.drawRoundedRect(badge, 5, 5)
        p.setPen(accent)
        p.setFont(QFont("Consolas", 7, QFont.Bold))
        p.drawText(badge, Qt.AlignCenter, app_meta["curto"])
