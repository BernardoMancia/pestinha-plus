from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from ...body.desenho_rosto import PADRAO, draw_face
from ...core.emotion import EYE_SHAPES
from ...core.lan_sync import encode_qr_matrix


class PetPreviewWidget(QWidget):
    def __init__(self, aparencia=PADRAO, pet_id=None, hd_art=True, art_dir=None):
        super().__init__()
        self.setFixedSize(170, 140)
        self.aparencia = aparencia
        self.pet_id = pet_id
        self.hd_art = bool(hd_art)
        self.art_dir = art_dir

    def set_aparencia(self, aparencia, pet_id=None, hd_art=None):
        self.aparencia = aparencia
        if pet_id is not None:
            self.pet_id = pet_id
        if hd_art is not None:
            self.hd_art = bool(hd_art)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2 + 6)
        p.scale(0.80, 0.80)
        has_jp = "jetpack" in dict(self.aparencia.acessorios)
        draw_face(
            p,
            dict(EYE_SHAPES["feliz"]),
            (0.0, 0.0),
            1.0,
            "feliz",
            aparencia=self.aparencia,
            pet_id=self.pet_id,
            hd_art=self.hd_art,
            art_dir=self.art_dir,
            jetpack_thrust=(0.35 if has_jp else 0.0),
            jetpack_phase=0.4,
        )
        p.end()


class QrCodeWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(268, 268)
        self._matrix: list[list[bool]] = []

    def set_text(self, text: str):
        try:
            self._matrix = encode_qr_matrix(text) if text else []
        except Exception:
            self._matrix = []
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff"))
        if not self._matrix:
            p.setPen(QColor("#555555"))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(self.rect(), Qt.AlignCenter, "Clique em Gerar QR Code\npara escanear no Android")
            p.end()
            return
        n = len(self._matrix)
        quiet = 4
        total_mods = n + quiet * 2
        cell = max(2, int(min(self.width(), self.height()) // total_mods))
        board_px = cell * total_mods
        ox = (self.width() - board_px) // 2 + quiet * cell
        oy = (self.height() - board_px) // 2 + quiet * cell
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#000000"))
        for r, row in enumerate(self._matrix):
            for c, val in enumerate(row):
                if val:
                    p.drawRect(ox + c * cell, oy + r * cell, cell, cell)
        p.end()
