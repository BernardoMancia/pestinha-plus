from __future__ import annotations

import os
import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core.news_radar import PT_BR_CATEGORIES, safe_https_url


class NewsTabMixin:
    def _build_news_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        top = QGroupBox("Radar de Notícias em Português (100% PT-BR)")
        tl = QVBoxLayout(top)
        self._news_cat_boxes: dict[str, QCheckBox] = {}
        grid = QGridLayout()
        for idx, cat in enumerate(PT_BR_CATEGORIES):
            cb = QCheckBox(cat)
            cb.toggled.connect(self._on_news_cats_changed)
            self._news_cat_boxes[cat] = cb
            grid.addWidget(cb, idx // 3, idx % 3)
        tl.addLayout(grid)

        ctrl = QHBoxLayout()
        self.chk_news_auto = QCheckBox("Pet comenta manchetes automaticamente")
        self.chk_news_auto.toggled.connect(self._on_news_opts_changed)
        ctrl.addWidget(self.chk_news_auto)
        ctrl.addWidget(QLabel("Intervalo (min):"))
        self.spn_news_interval = QSpinBox()
        self.spn_news_interval.setRange(10, 120)
        self.spn_news_interval.valueChanged.connect(self._on_news_opts_changed)
        ctrl.addWidget(self.spn_news_interval)
        ctrl.addStretch(1)
        b_refresh = QPushButton("Atualizar Agora")
        b_refresh.clicked.connect(lambda: self.app.pet_computer_svc.refresh_news_async(announce=False))
        b_comment = QPushButton("Pet lê manchete")
        b_comment.clicked.connect(lambda: self.app.pet_computer_svc.announce_next_headline(force=True))
        ctrl.addWidget(b_refresh)
        ctrl.addWidget(b_comment)
        tl.addLayout(ctrl)

        crow = QHBoxLayout()
        self.ed_custom_rss = QLineEdit()
        self.ed_custom_rss.setPlaceholderText("Adicionar feed RSS HTTPS em português (ex: https://site.com.br/feed/)")
        crow.addWidget(self.ed_custom_rss, 1)
        b_add_rss = QPushButton("Adicionar RSS")
        b_add_rss.clicked.connect(self._add_custom_rss)
        crow.addWidget(b_add_rss)
        tl.addLayout(crow)
        lay.addWidget(top)

        self.lbl_news_status = QLabel("Pronto.")
        lay.addWidget(self.lbl_news_status)

        self.hub_news_list = QListWidget()
        self.hub_news_list.itemDoubleClicked.connect(lambda _it: self._open_hub_news_item())
        lay.addWidget(self.hub_news_list, 1)

        brow = QHBoxLayout()
        b_open = QPushButton("Abrir Matéria no Navegador")
        b_open.clicked.connect(self._open_hub_news_item)
        b_petos = QPushButton("Abrir no Notebook PetOS")
        b_petos.clicked.connect(lambda: self.app.open_pet_os("news"))
        brow.addWidget(b_open)
        brow.addWidget(b_petos)
        brow.addStretch(1)
        lay.addLayout(brow)
        return w

    def _on_news_cats_changed(self):
        if getattr(self, "_syncing_news", False):
            return
        chosen = [c for c, cb in self._news_cat_boxes.items() if cb.isChecked()]
        self.app.pet_computer_svc.news_radar.set_categories(chosen)
        self.app.pet_computer_svc.news_radar.save()

    def _on_news_opts_changed(self):
        if getattr(self, "_syncing_news", False):
            return
        nr = self.app.pet_computer_svc.news_radar
        nr.auto_announce = self.chk_news_auto.isChecked()
        nr.interval_min = int(self.spn_news_interval.value())
        nr.dirty = True
        nr.save()

    def _add_custom_rss(self):
        raw = self.ed_custom_rss.text().strip()
        if not raw:
            return
        try:
            self.app.pet_computer_svc.news_radar.add_custom_feed(raw)
            self.app.pet_computer_svc.news_radar.save()
            self.ed_custom_rss.clear()
            self._refresh_news_tab()
        except ValueError as err:
            QMessageBox.warning(self, "Feed RSS", str(err))

    def _open_hub_news_item(self):
        it = self.hub_news_list.currentItem()
        if it is None:
            return
        url = str(it.data(Qt.UserRole) or "")
        if not url:
            return
        try:
            clean = safe_https_url(url)
        except ValueError:
            return
        if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            webbrowser.open(clean)

    def _refresh_news_tab(self):
        nr = self.app.pet_computer_svc.news_radar
        self._syncing_news = True
        try:
            for cat, cb in self._news_cat_boxes.items():
                cb.setChecked(cat in nr.categories)
            self.chk_news_auto.setChecked(bool(nr.auto_announce))
            self.spn_news_interval.setValue(int(nr.interval_min))
        finally:
            self._syncing_news = False
        self.hub_news_list.clear()
        for art in nr.articles[:50]:
            text = f"[{art.get('category', 'PT-BR')}] {art.get('publisher', '')} — {art.get('title', '')}"
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, art.get("link", ""))
            self.hub_news_list.addItem(it)
        err = f" · Aviso: {nr.last_error}" if nr.last_error else ""
        self.lbl_news_status.setText(
            f"{len(nr.articles)} manchetes em PT-BR · {len(nr.custom_feeds)} feed(s) personalizado(s) · {nr.total_read} lida(s){err}"
        )
