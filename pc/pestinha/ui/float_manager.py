from PySide6.QtGui import QGuiApplication

from .monitor import NeuralMonitor
from .panel import StrikePanel

KEYS = ("neural", "greve")


class FloatManager:
    def __init__(self, app):
        self.app = app
        self.windows = {}
        self.opened = set()
        self.hidden_by_tray = False

    def window(self, key):
        if key not in self.windows:
            screen = QGuiApplication.primaryScreen().availableGeometry()
            if key == "neural":
                self.windows[key] = NeuralMonitor(self.app, (screen.x() + 20, screen.y() + 20))
            else:
                self.windows[key] = StrikePanel(self.app, (screen.right() - 600, screen.y() + 40))
        return self.windows[key]

    def sync(self, automatic, base):
        for key in KEYS:
            shown = base and (key in self.opened or (automatic and not self.hidden_by_tray))
            if shown:
                self.window(key).show()
            elif key in self.windows:
                self.windows[key].hide()

    def open(self, key):
        if not self.app.floats_base():
            return
        self.opened.add(key)
        w = self.window(key)
        w.show()
        w.raise_()

    def close(self, key):
        self.opened.discard(key)
        if key in self.windows:
            self.windows[key].hide()

    def toggle(self, key):
        if key in self.opened:
            self.close(key)
        else:
            self.open(key)

    def toggle_tray(self, automatic, base):
        self.hidden_by_tray = not self.hidden_by_tray
        if self.hidden_by_tray:
            self.opened.clear()
        self.sync(automatic, base)

    def visible_handles(self):
        return {int(w.winId()) for w in self.windows.values() if w.isVisible()}
