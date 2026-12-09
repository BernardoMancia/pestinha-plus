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

from ...core.shop import NOTEBOOK_THEMES


class BackpackShopTabMixin:
    def _build_backpack_shop_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        top = QHBoxLayout()
        self.chk_auto_backpack = QCheckBox("Mochila Autônoma (pet pega e guarda brinquedos sozinho)")
        self.chk_auto_backpack.toggled.connect(self._on_toggle_auto_backpack)
        top.addWidget(self.chk_auto_backpack, 1)
        self.chk_lock_wardrobe = QCheckBox("Travar visual atual (não trocar acessórios sozinho)")
        self.chk_lock_wardrobe.toggled.connect(self._on_toggle_lock_wardrobe)
        top.addWidget(self.chk_lock_wardrobe)
        b_tidy = QPushButton("Recolher bilhetes soltos")
        b_tidy.clicked.connect(self._on_tidy_notes)
        top.addWidget(b_tidy)
        self.lbl_coins = QLabel("Todos os 14 brinquedos & temas 100% liberados")
        top.addWidget(self.lbl_coins)
        lay.addLayout(top)

        bp_box = QGroupBox("Mochila & Brinquedos (14 Itens Físicos 100% Liberados)")
        bp_outer = QVBoxLayout(bp_box)
        bp_scroll = QScrollArea()
        bp_scroll.setWidgetResizable(True)
        self._bp_container = QWidget()
        self._bp_rows_layout = QVBoxLayout(self._bp_container)
        bp_scroll.setWidget(self._bp_container)
        bp_outer.addWidget(bp_scroll)
        lay.addWidget(bp_box, 2)

        extras_box = QGroupBox("Temas do Notebook PetOS & Extras Climáticos (Todos Livres)")
        s_outer = QVBoxLayout(extras_box)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._shop_container = QWidget()
        self._shop_rows_layout = QVBoxLayout(self._shop_container)
        scroll.setWidget(self._shop_container)
        s_outer.addWidget(scroll)
        lay.addWidget(extras_box, 1)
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
            QMessageBox.information(self, "Mochila & Brinquedos", msg)
        self._refresh_backpack_shop_tab()
        self.refresh_header()

    def _on_backpack_lock(self, item_id: str, locked: bool):
        self.app.inventory.set_locked(item_id, not locked)
        self.app.save_plus_state()
        self._refresh_backpack_shop_tab()

    def _on_apply_theme(self, theme_id: str):
        self.app.shop.equip_notebook_theme(theme_id)
        if hasattr(self.app, "apply_notebook_theme"):
            self.app.apply_notebook_theme()
        self.app.save_plus_state()
        self._refresh_backpack_shop_tab()
        self.refresh_header()

    def _on_toggle_extra(self, extra_id: str):
        cur = self.app.shop.has_item(extra_id)
        self.app.shop.set_extra_enabled(extra_id, not cur)
        if hasattr(self.app, "apply_notebook_theme"):
            self.app.apply_notebook_theme()
        self.app.save_plus_state()
        self._refresh_backpack_shop_tab()

    def _on_shop_buy(self, item_id: str):
        res = self.app.buy_shop_item(item_id)
        if not res.get("ok"):
            QMessageBox.information(self, "Mochila & Brinquedos", res.get("message", ""))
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
        catalog = self.app.inventory.catalog_status()
        out_count = sum(1 for row in catalog if row["out"])
        self.lbl_coins.setText(f"{len(catalog)} Brinquedos Livres  |  {out_count} na tela  |  Petiscos: Ilimitados")

        self._clear_layout(self._bp_rows_layout)
        for row_data in catalog:
            r = QHBoxLayout()
            iid = row_data["id"]
            out = row_data["out"]
            locked = row_data["locked"]
            status_txt = "Na tela" if out else "Na mochila"
            lbl = QLabel(f"{row_data['nome']}  —  {status_txt}" + (" [Travado]" if locked else "") + f"\n{row_data['descricao']}")
            lbl.setWordWrap(True)
            r.addWidget(lbl, 1)
            btn_act = QPushButton("Guardar" if out else ("Jogar Petisco" if iid == "treat" else "Pegar"))
            btn_act.clicked.connect(lambda _=False, k=iid, o=out: self._on_backpack_toggle(k, o))
            r.addWidget(btn_act)
            btn_lk = QPushButton("Destravar" if locked else "Travar")
            btn_lk.clicked.connect(lambda _=False, k=iid, lk=locked: self._on_backpack_lock(k, lk))
            r.addWidget(btn_lk)
            self._bp_rows_layout.addLayout(r)
        self._bp_rows_layout.addStretch(1)

        self._clear_layout(self._shop_rows_layout)
        for tid, meta in NOTEBOOK_THEMES.items():
            r = QHBoxLayout()
            eq = shop.notebook_theme == tid
            lbl = QLabel(f"Tema Notebook: {meta['nome']}" + ("  [Ativo]" if eq else ""))
            r.addWidget(lbl, 1)
            btn = QPushButton("Ativo ✓" if eq else "Aplicar Tema")
            btn.setEnabled(not eq)
            btn.clicked.connect(lambda _=False, t=tid: self._on_apply_theme(t))
            r.addWidget(btn)
            self._shop_rows_layout.addLayout(r)

        extras_meta = (
            ("guarda_chuva", "Guarda-Chuva Climático", "Abre guarda-chuva estiloso sempre que chover."),
            ("cachecol", "Cachecol de Inverno", "Mantém o pet quentinho com cachecol animado no frio."),
            ("efeito_estelar", "Efeito Partículas Estelares", "Chuva de estrelas douradas nas vitórias e brinquedos."),
        )
        for eid, title, desc in extras_meta:
            r = QHBoxLayout()
            on = shop.has_item(eid)
            lbl = QLabel(f"{title} — {'Ativo' if on else 'Desativado'}\n{desc}")
            lbl.setWordWrap(True)
            r.addWidget(lbl, 1)
            btn = QPushButton("Desativar" if on else "Ativar")
            btn.clicked.connect(lambda _=False, k=eid: self._on_toggle_extra(k))
            r.addWidget(btn)
            self._shop_rows_layout.addLayout(r)
        self._shop_rows_layout.addStretch(1)
