from __future__ import annotations

import os
from pathlib import Path
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QMovie, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..body.pet import overlay_flags, set_no_activate
from ..core.screens import screen_for_point


class _MemeVisualCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._spec: dict = {}
        self._pixmap: QPixmap | None = None
        self._movie: QMovie | None = None
        self.setFixedSize(292, 196)

    def set_spec(self, spec: dict):
        self._spec = dict(spec or {})
        self._pixmap = None
        if self._movie is not None:
            try:
                self._movie.stop()
            except Exception:
                pass
            self._movie = None
        img_path = str(self._spec.get("image_path") or "")
        if img_path and Path(img_path).is_file():
            if img_path.lower().endswith(".gif"):
                mv = QMovie(img_path)
                if mv.isValid():
                    mv.setScaledSize(QSize(276, 150))
                    mv.frameChanged.connect(self.update)
                    mv.start()
                    self._movie = mv
            else:
                pm = QPixmap(img_path)
                if not pm.isNull():
                    self._pixmap = pm
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        spec = self._spec
        tpl = str(spec.get("template", "classic_meme"))
        accent = QColor(str(spec.get("accent", "#69f0ae")))
        top = str(spec.get("top", ""))
        bottom = str(spec.get("bottom", ""))
        title = str(spec.get("title", ""))
        emoji = str(spec.get("sticker_emoji", "✨"))

        bg = QLinearGradient(0, 0, w, h)
        if tpl == "bsod_humor":
            bg.setColorAt(0.0, QColor("#0d47a1"))
            bg.setColorAt(1.0, QColor("#1565c0"))
        elif tpl == "certificate":
            bg.setColorAt(0.0, QColor("#2c2414"))
            bg.setColorAt(1.0, QColor("#4a3818"))
        elif tpl == "rpg_card":
            bg.setColorAt(0.0, QColor("#221238"))
            bg.setColorAt(1.0, QColor("#102438"))
        elif tpl == "motivational_chaos":
            bg.setColorAt(0.0, QColor("#2a0e3a"))
            bg.setColorAt(1.0, QColor("#0c243a"))
        else:
            bg.setColorAt(0.0, QColor("#151f1b"))
            bg.setColorAt(1.0, QColor("#0d1411"))
        p.setBrush(bg)
        p.setPen(QPen(QColor("#ffd54f") if tpl == "certificate" else accent, 2.0))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 10.0, 10.0)

        if tpl == "local_image" and (self._movie is not None or self._pixmap is not None):
            pm = self._movie.currentPixmap() if self._movie is not None else self._pixmap
            if pm is not None and not pm.isNull():
                scaled = pm.scaled(int(w - 16), int(h - 52), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                ix = (w - scaled.width()) / 2.0
                iy = 24.0 + (h - 52.0 - scaled.height()) / 2.0
                p.drawPixmap(int(ix), int(iy), scaled)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            if top:
                p.drawText(QRectF(8, 3, w - 16, 20), Qt.AlignCenter, top[:60])
            if bottom:
                p.drawText(QRectF(8, h - 24, w - 16, 20), Qt.AlignCenter, bottom[:64])
            p.end()
            return

        if tpl == "breaking_news":
            p.setBrush(QColor("#d32f2f"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(6, 8, w - 12, 28), 6, 6)
            p.setPen(QColor("#ffffff"))
            p.setFont(QFont("Arial Black", 9))
            p.drawText(QRectF(10, 8, w - 20, 28), Qt.AlignCenter, f"🔴 {title or 'PLANTÃO DO PET'}")
            p.setFont(QFont("Segoe UI", 30))
            p.drawText(QRectF(0, 42, w, 46), Qt.AlignCenter, emoji)
            p.setFont(QFont("Segoe UI", 10, QFont.Bold))
            p.setPen(QColor("#ffd54f"))
            p.drawText(QRectF(12, 92, w - 24, 42), Qt.AlignCenter | Qt.TextWordWrap, top)
            p.setFont(QFont("Segoe UI", 8))
            p.setPen(QColor("#e8f5e9"))
            p.drawText(QRectF(12, 138, w - 24, 48), Qt.AlignCenter | Qt.TextWordWrap, bottom)
        elif tpl == "two_panel_comic":
            p.setPen(QPen(accent, 1.5))
            p.drawLine(QPointF(w / 2.0, 14), QPointF(w / 2.0, h - 14))
            p.setFont(QFont("Segoe UI", 24))
            p.drawText(QRectF(8, 18, w / 2.0 - 16, 36), Qt.AlignCenter, "😎")
            p.drawText(QRectF(w / 2.0 + 8, 18, w / 2.0 - 16, 36), Qt.AlignCenter, emoji)
            p.setPen(QColor("#eff8f1"))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(QRectF(10, 62, w / 2.0 - 20, h - 76), Qt.AlignCenter | Qt.TextWordWrap, top)
            p.drawText(QRectF(w / 2.0 + 10, 62, w / 2.0 - 20, h - 76), Qt.AlignCenter | Qt.TextWordWrap, bottom)
        elif tpl == "fake_chart":
            p.setPen(accent)
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(10, 8, w - 20, 22), Qt.AlignCenter, f"{emoji} {title}")
            bars = list(spec.get("bars") or [])
            if not bars:
                bars = [
                    {"label": "Foco", "value": 65, "color": "#69f0ae"},
                    {"label": "Café", "value": 85, "color": "#00e5ff"},
                    {"label": "Diversão", "value": 95, "color": "#ff80ab"},
                ]
            y = 44.0
            for b in bars[:4]:
                lbl = str(b.get("label", "Item"))[:18]
                val = max(5, min(100, int(b.get("value", 50))))
                col = QColor(str(b.get("color", "#69f0ae")))
                p.setPen(QColor("#e8f5e9"))
                p.setFont(QFont("Segoe UI", 8))
                p.drawText(QRectF(12, y, 108, 22), Qt.AlignVCenter | Qt.AlignLeft, lbl)
                bar_w = (w - 164.0) * (val / 100.0)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(124, y + 4, max(8.0, bar_w), 14), 5, 5)
                p.setPen(QColor("#ffffff"))
                p.drawText(QRectF(w - 38, y, 30, 22), Qt.AlignVCenter | Qt.AlignRight, f"{val}%")
                y += 34.0
        elif tpl == "pixel_art_canvas":
            p.setPen(accent)
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(QRectF(8, 5, w - 16, 18), Qt.AlignCenter, title)
            grid = spec.get("pixel_grid") or []
            box = QRectF(72, 26, 148, 138)
            p.setBrush(QColor("#0a100d"))
            p.setPen(QPen(QColor("#2c4a38"), 1.0))
            p.drawRoundedRect(box, 6, 6)
            if grid:
                rows = len(grid)
                cols = max((len(r) for r in grid), default=1)
                cell = min((box.width() - 8) / max(1, cols), (box.height() - 8) / max(1, rows))
                ox = box.x() + (box.width() - cell * cols) / 2.0
                oy = box.y() + (box.height() - cell * rows) / 2.0
                p.setPen(Qt.NoPen)
                for ry, row in enumerate(grid):
                    for cx, col_hex in enumerate(row):
                        if not col_hex:
                            continue
                        p.setBrush(QColor(col_hex))
                        p.drawRect(QRectF(ox + cx * cell, oy + ry * cell, cell + 0.4, cell + 0.4))
            p.setPen(QColor("#e8f5e9"))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(10, h - 26, w - 20, 22), Qt.AlignCenter, bottom)
        elif tpl == "vector_doodle":
            p.setPen(accent)
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(QRectF(8, 5, w - 16, 18), Qt.AlignCenter, title)
            box = QRectF(18, 26, w - 36, 138)
            p.setBrush(QColor("#0a100d"))
            p.setPen(QPen(QColor("#2c4a38"), 1.0))
            p.drawRoundedRect(box, 6, 6)
            for prim in (spec.get("primitives") or []):
                if not isinstance(prim, dict):
                    continue
                kind = str(prim.get("kind", ""))
                col = QColor(str(prim.get("color", "#69f0ae")))
                p.setPen(QPen(col, float(prim.get("width", 2.0))))
                p.setBrush(col if prim.get("fill", False) else Qt.NoBrush)
                if kind == "circle":
                    rx = box.x() + float(prim.get("x", 0.5)) * box.width()
                    ry = box.y() + float(prim.get("y", 0.5)) * box.height()
                    rad = float(prim.get("r", 0.14)) * min(box.width(), box.height())
                    p.drawEllipse(QPointF(rx, ry), rad, rad)
                elif kind == "rect":
                    rx = box.x() + float(prim.get("x", 0.2)) * box.width()
                    ry = box.y() + float(prim.get("y", 0.2)) * box.height()
                    rw = float(prim.get("w", 0.3)) * box.width()
                    rh = float(prim.get("h", 0.3)) * box.height()
                    p.drawRect(QRectF(rx, ry, rw, rh))
                elif kind == "line":
                    x1 = box.x() + float(prim.get("x1", 0.1)) * box.width()
                    y1 = box.y() + float(prim.get("y1", 0.1)) * box.height()
                    x2 = box.x() + float(prim.get("x2", 0.9)) * box.width()
                    y2 = box.y() + float(prim.get("y2", 0.9)) * box.height()
                    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            p.setPen(QColor("#e8f5e9"))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(10, h - 26, w - 20, 22), Qt.AlignCenter, bottom)
        else:
            p.setPen(QColor("#ffd54f") if tpl in ("certificate", "rpg_card") else QColor("#ffffff"))
            p.setFont(QFont("Arial Black", 9))
            p.drawText(QRectF(12, 10, w - 24, 48), Qt.AlignCenter | Qt.TextWordWrap, top or title)
            p.setFont(QFont("Segoe UI", 34))
            p.drawText(QRectF(0, 62, w, 58), Qt.AlignCenter, emoji)
            p.setPen(QColor("#e8f5e9"))
            p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            p.drawText(QRectF(12, 126, w - 24, 62), Qt.AlignCenter | Qt.TextWordWrap, bottom)
        p.end()


class PetMemeCard(QWidget):
    feedback_given = Signal(dict, bool)
    saved_png = Signal(str)
    closed = Signal(dict)

    def __init__(self, save_dir: Path | None = None):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.save_dir = Path(save_dir) if save_dir is not None else None
        self._spec: dict | None = None
        self._until: float = 0.0
        self._last_pos: tuple[int, int] | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)

        self._frame = QFrame(self)
        self._frame.setObjectName("memeFrame")
        fl = QVBoxLayout(self._frame)
        fl.setContentsMargins(10, 8, 10, 8)
        fl.setSpacing(6)

        hdr = QHBoxLayout()
        self._lbl_title = QLabel("Meme do Pet")
        self._lbl_title.setFont(QFont("Segoe UI", 8, QFont.Bold))
        hdr.addWidget(self._lbl_title, 1)
        b_close = QPushButton("×")
        b_close.setFixedSize(22, 22)
        b_close.clicked.connect(self._on_close)
        hdr.addWidget(b_close)
        fl.addLayout(hdr)

        self._canvas = _MemeVisualCanvas(self._frame)
        fl.addWidget(self._canvas)

        btns = QHBoxLayout()
        b_like = QPushButton("👍 Curti")
        b_like.clicked.connect(lambda: self._on_feedback(True))
        b_nope = QPushButton("👎 Meh")
        b_nope.clicked.connect(lambda: self._on_feedback(False))
        b_save = QPushButton("💾 Salvar PNG")
        b_save.clicked.connect(self._on_save_png)
        btns.addWidget(b_like)
        btns.addWidget(b_nope)
        btns.addWidget(b_save)
        fl.addLayout(btns)

        outer.addWidget(self._frame)
        self.setStyleSheet(
            "QFrame#memeFrame { background: rgba(14, 21, 17, 246); border: 2px solid #69f0ae; border-radius: 14px; }"
            "QLabel { color: #b9f6ca; background: transparent; }"
            "QPushButton { background: #1d3126; color: #effaf2; border: 1px solid #356348; border-radius: 7px; padding: 4px 8px; font-size: 11px; font-weight: 600; }"
            "QPushButton:hover { background: #69f0ae; color: #0c1710; }"
        )
        self.setFixedWidth(322)
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def present(self, spec: dict):
        if not isinstance(spec, dict):
            return
        self._spec = dict(spec)
        self._lbl_title.setText(str(spec.get("title") or "Criação do Pet"))
        self._canvas.set_spec(self._spec)
        self._until = time.monotonic() + max(6.0, float(spec.get("duration", 14.0)))
        self.adjustSize()
        self.show()
        self.update()

    def _on_feedback(self, liked: bool):
        spec = self._spec
        self._spec = None
        self._until = 0.0
        self.hide()
        if spec is not None:
            self.feedback_given.emit(spec, liked)

    def _on_save_png(self):
        if self._spec is None or self.save_dir is None:
            return
        try:
            self.save_dir.mkdir(parents=True, exist_ok=True)
            fname = f"pet_meme_{int(time.time())}.png"
            out_path = self.save_dir / fname
            pm = self._canvas.grab()
            if not pm.isNull() and pm.save(str(out_path), "PNG"):
                self.saved_png.emit(str(out_path))
        except Exception:
            pass

    def _on_close(self):
        spec = self._spec
        self._spec = None
        self._until = 0.0
        self.hide()
        if spec is not None:
            self.closed.emit(spec)

    def follow(
        self,
        pet_x: float,
        pet_y: float,
        screens: list[tuple[float, float, float, float]],
        now: float,
        pet_visible: bool = True,
        hidden_behind: bool = False,
    ):
        if not self.isVisible():
            return
        if not pet_visible or hidden_behind or (self._until > 0.0 and now >= self._until):
            self.hide()
            return
        sc = screen_for_point(pet_x, pet_y, screens) if screens else (0.0, 0.0, 1920.0, 1080.0)
        l, t, r, b = sc
        bx = int(min(r - self.width() - 10, max(l + 10, pet_x - self.width() / 2.0)))
        by = int(max(t + 10, min(b - self.height() - 12, pet_y - self.height() - 68)))
        if self._last_pos != (bx, by):
            self._last_pos = (bx, by)
            self.move(bx, by)
        if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            self.raise_()
