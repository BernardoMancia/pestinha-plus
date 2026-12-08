from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class BackpackShopTabMixin:
    def _build_backpack_shop_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        top = QHBoxLayout()
        self.chk_auto_backpack = QCheckBox("Mochila Autônoma (pet pega e guarda itens sozinho)")
        self.chk_auto_backpack.toggled.connect(self._on_toggle_auto_backpack)
        top.addWidget(self.chk_auto_backpack, 1)
        self.chk_lock_wardrobe = QCheckBox("Travar visual atual (não trocar acessórios sozinho)")
        self.chk_lock_wardrobe.toggled.connect(self._on_toggle_lock_wardrobe)
        top.addWidget(self.chk_lock_wardrobe)
        b_tidy = QPushButton("Recolher bilhetes soltos")
        b_tidy.clicked.connect(self._on_tidy_notes)
        top.addWidget(b_tidy)
        self.lbl_coins = QLabel("Pesticoins: 0")
        top.addWidget(self.lbl_coins)
        lay.addLayout(top)

        bp_box = QGroupBox("Mochila do Pet (Itens Físicos & Trava Individual)")
        self._bp_rows_layout = QVBoxLayout(bp_box)
        lay.addWidget(bp_box)

        shop_box = QGroupBox("Loja de Pesticoins (Brinquedos, Temas de Notebook & Clima)")
        s_outer = QVBoxLayout(shop_box)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._shop_container = QWidget()
        self._shop_rows_layout = QVBoxLayout(self._shop_container)
        scroll.setWidget(self._shop_container)
        s_outer.addWidget(scroll)
        lay.addWidget(shop_box, 1)
        return w

    def _on_toggle_auto_backpack(self, checked: bool):
        if getattr(self, "_syncing_bp", False):
            return
        self.app.apply_perms({**self.app.perms, "mochila_autonoma": bool(checked)})

    def _on_toggle_lock_wardrobe(self, checked: bool):
        if getattr(self, "_syncing_bp", False):
            return
        self.app.plus_prefs["wardrobe_locked"] = bool(checked)
        self.app.save_plus_state()

    def _on_tidy_notes(self):
        self.app.inventory_ctl.request_stow("notes", auto=False, walk_first=True, announce=True)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _on_backpack_toggle(self, item_id: str, currently_out: bool):
        if currently_out:
            ok, msg = self.app.inventory_ctl.request_stow(item_id, auto=False, walk_first=True, announce=True)
        else:
            ok, msg = self.app.inventory_ctl.request_take(item_id, auto=False, announce=True)
        if not ok:
            QMessageBox.information(self, "Mochila", msg)
        self._refresh_backpack_shop_tab()
        self.refresh_header()

    def _on_backpack_lock(self, item_id: str, locked: bool):
        self.app.inventory.set_locked(item_id, not locked)
        self.app.save_plus_state()
        self._refresh_backpack_shop_tab()

    def _on_shop_buy(self, item_id: str):
        res = self.app.buy_shop_item(item_id)
        if not res.get("ok"):
            QMessageBox.information(self, "Loja de Pesticoins", res.get("message", ""))
        self._refresh_backpack_shop_tab()
        self.refresh_header()

    def _refresh_backpack_shop_tab(self):
        self._syncing_bp = True
        try:
            self.chk_auto_backpack.setChecked(bool(self.app.perms.get("mochila_autonoma", True)))
            if hasattr(self, "chk_lock_wardrobe"):
                self.chk_lock_wardrobe.setChecked(bool(self.app.plus_prefs.get("wardrobe_locked", False)))
        finally:
            self._syncing_bp = False
        shop = self.app.shop
        self.lbl_coins.setText(f"Saldo: {shop.coins} Pesticoins  |  Petiscos: {shop.treats_stock}")

        self._clear_layout(self._bp_rows_layout)
        for row_data in self.app.inventory.catalog_status():
            r = QHBoxLayout()
            iid = row_data["id"]
            owned = row_data["owned"]
            out = row_data["out"]
            locked = row_data["locked"]
            status_txt = "Bloqueado (compre na loja)" if not owned else ("Na tela" if out else "Na mochila")
            lbl = QLabel(f"{row_data['nome']}  —  {status_txt}" + (" [Travado]" if locked else ""))
            r.addWidget(lbl, 1)
            btn_act = QPushButton("Guardar" if out else ("Jogar Petisco" if iid == "treat" else "Pegar"))
            btn_act.setEnabled(owned)
            btn_act.clicked.connect(lambda _=False, k=iid, o=out: self._on_backpack_toggle(k, o))
            r.addWidget(btn_act)
            btn_lk = QPushButton("Destravar" if locked else "Travar")
            btn_lk.setEnabled(owned)
            btn_lk.clicked.connect(lambda _=False, k=iid, lk=locked: self._on_backpack_lock(k, lk))
            r.addWidget(btn_lk)
            self._bp_rows_layout.addLayout(r)

        self._clear_layout(self._shop_rows_layout)
        for item in shop.catalog_status():
            r = QHBoxLayout()
            iid = item["id"]
            lbl = QLabel(f"{item['nome']} ({item['preco']} Pesticoins)\n{item['descricao']}")
            lbl.setWordWrap(True)
            r.addWidget(lbl, 1)
            if item.get("equipped"):
                b_txt = "Equipado ✓"
            elif item["owned"] and item.get("notebook_theme"):
                b_txt = "Aplicar Tema"
            elif item["owned"] and not item.get("repeatable"):
                b_txt = "Comprado ✓"
            else:
                b_txt = f"Comprar ({item['preco']})"
            btn = QPushButton(b_txt)
            btn.setEnabled(bool(item["can_buy"] or (item["owned"] and item.get("notebook_theme") and not item.get("equipped"))))
            btn.clicked.connect(lambda _=False, k=iid: self._on_shop_buy(k))
            r.addWidget(btn)
            self._shop_rows_layout.addLayout(r)
        self._shop_rows_layout.addStretch(1)
