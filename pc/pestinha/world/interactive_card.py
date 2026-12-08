from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..body.pet import overlay_flags, set_no_activate
from ..core.screens import screen_for_point


class PetInteractiveCard(QWidget):
    option_selected = Signal(dict, str)
    dismissed = Signal(dict)

    def __init__(self):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._card: dict | None = None
        self._started: float = 0.0
        self._until: float = 0.0
        self._duration: float = 18.0
        self._theme: str = "dark"
        self._last_pos: tuple[int, int] | None = None
        self._buttons: list[QPushButton] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)

        self._frame = QFrame(self)
        self._frame.setObjectName("cardFrame")
        fl = QVBoxLayout(self._frame)
        fl.setContentsMargins(12, 10, 12, 10)
        fl.setSpacing(7)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        self._lbl_title = QLabel("")
        self._lbl_title.setFont(QFont("Segoe UI", 8, QFont.Bold))
        hdr.addWidget(self._lbl_title, 1)
        self._btn_close = QPushButton("×")
        self._btn_close.setFixedSize(22, 22)
        self._btn_close.setCursor(Qt.PointingHandCursor)
        self._btn_close.clicked.connect(self._on_dismiss)
        hdr.addWidget(self._btn_close)
        fl.addLayout(hdr)

        self._lbl_question = QLabel("")
        self._lbl_question.setFont(QFont("Segoe UI", 9, QFont.Medium))
        self._lbl_question.setWordWrap(True)
        fl.addWidget(self._lbl_question)

        self._opts_grid = QGridLayout()
        self._opts_grid.setSpacing(6)
        fl.addLayout(self._opts_grid)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(4)
        fl.addWidget(self._bar)

        outer.addWidget(self._frame)
        self.setFixedWidth(316)
        self.set_theme("dark")
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)

    def set_theme(self, theme: str, accent: str = "#63e56f"):
        self._theme = "light" if theme == "light" else "dark"
        acc = accent if isinstance(accent, str) and accent.startswith("#") else "#63e56f"
        if self._theme == "light":
            bg, fg, sub, btn_bg, btn_bd = "rgba(246, 252, 247, 245)", "#102116", "#2c5f3a", "#e4f5e9", "#9cd3ab"
        else:
            bg, fg, sub, btn_bg, btn_bd = "rgba(15, 23, 18, 244)", "#effaf2", "#8be89a", "#1b2d22", "#315b3e"
        self.setStyleSheet(
            f"QFrame#cardFrame {{ background: {bg}; border: 2px solid {acc}; border-radius: 14px; }}"
            f"QLabel {{ color: {fg}; background: transparent; }}"
            f"QPushButton {{ background: {btn_bg}; color: {fg}; border: 1px solid {btn_bd}; "
            f"border-radius: 8px; padding: 5px 8px; font-size: 11px; font-weight: 600; }}"
            f"QPushButton:hover {{ border-color: {acc}; background: {acc}; color: #0c1710; }}"
            f"QProgressBar {{ background: rgba(120,140,125,60); border: none; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background: {acc}; border-radius: 2px; }}"
        )
        self._lbl_title.setStyleSheet(f"color: {sub}; font-weight: bold;")

    @property
    def active_card(self) -> dict | None:
        return self._card if self.isVisible() else None

    def present(self, card: dict, accent_color: QColor | None = None, theme: str = "dark"):
        if not isinstance(card, dict) or not card.get("options"):
            return
        self._card = dict(card)
        acc = accent_color.name() if isinstance(accent_color, QColor) else "#63e56f"
        self.set_theme(theme, acc)
        self._lbl_title.setText(str(card.get("title") or "Interação do Pet"))
        self._lbl_question.setText(str(card.get("question") or ""))

        while self._opts_grid.count():
            item = self._opts_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._buttons = []

        opts = list(card.get("options") or [])[:4]
        cols = 2 if len(opts) >= 3 else max(1, len(opts))
        for idx, opt in enumerate(opts):
            oid = str(opt.get("id", f"opt_{idx}"))
            btn = QPushButton(str(opt.get("label", oid)))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, chosen=oid: self._on_pick(chosen))
            self._opts_grid.addWidget(btn, idx // cols, idx % cols)
            self._buttons.append(btn)

        now = time.monotonic()
        self._started = now
        self._duration = max(6.0, float(card.get("duration", 18.0)))
        self._until = now + self._duration
        self._bar.setValue(100)
        self.adjustSize()
        self.show()
        self.update()

    def _on_pick(self, option_id: str):
        card = self._card
        self._card = None
        self._until = 0.0
        self.hide()
        if card is not None:
            self.option_selected.emit(card, option_id)

    def _on_dismiss(self):
        card = self._card
        self._card = None
        self._until = 0.0
        self.hide()
        if card is not None:
            self.dismissed.emit(card)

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
        if not pet_visible or hidden_behind or now >= self._until:
            card = self._card
            self._card = None
            self.hide()
            if card is not None and now >= self._until:
                self.dismissed.emit(card)
            return
        frac = max(0.0, min(1.0, (self._until - now) / max(0.1, self._duration)))
        pct = int(round(frac * 100.0))
        if self._bar.value() != pct:
            self._bar.setValue(pct)
        sc = screen_for_point(pet_x, pet_y, screens) if screens else (0.0, 0.0, 1920.0, 1080.0)
        l, t, r, b = sc
        bx = int(min(r - self.width() - 10, max(l + 10, pet_x - self.width() / 2.0)))
        by = int(max(t + 10, min(b - self.height() - 10, pet_y - self.height() - 68)))
        if self._last_pos != (bx, by):
            self._last_pos = (bx, by)
            self.move(bx, by)
