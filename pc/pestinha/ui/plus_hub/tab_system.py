from __future__ import annotations

import time

from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...plataforma.autostart import is_autostart_enabled


class SystemLockscreenTabMixin:
    def _build_system_lockscreen_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_v3 = QGroupBox("Consciência v3.0: Mídia, Visão da Tela, Cursor & Espiadinha")
        v3l = QVBoxLayout(g_v3)
        self.chk_identificar_midia = QCheckBox("Identificar música, YouTube, áudios de WhatsApp e Telegram")
        self.chk_identificar_midia.toggled.connect(lambda on: self._set_perm("identificar_midia", on))
        v3l.addWidget(self.chk_identificar_midia)

        self.chk_balao_fala = QCheckBox("Mostrar balão flutuante de fala acima do pet")
        self.chk_balao_fala.toggled.connect(lambda on: self._set_perm("balao_fala", on))
        v3l.addWidget(self.chk_balao_fala)

        self.chk_visao_local = QCheckBox("Observar a tela localmente (sem nuvem; bloqueia bancos/senhas/anônimo)")
        self.chk_visao_local.toggled.connect(lambda on: self._set_perm("visao_tela_local", on))
        v3l.addWidget(self.chk_visao_local)

        self.chk_visao_ia = QCheckBox("Visão Multimodal com IA (Gemini / Ollama Vision — 100% opt-in e com filtro de privacidade)")
        self.chk_visao_ia.toggled.connect(lambda on: self._set_perm("visao_ia_tela", on))
        v3l.addWidget(self.chk_visao_ia)

        self.chk_cursor_visual = QCheckBox("Interagir visualmente com o cursor do mouse (olhar, patinha, reagir a zig-zag)")
        self.chk_cursor_visual.toggled.connect(lambda on: self._set_perm("interagir_cursor", on))
        v3l.addWidget(self.chk_cursor_visual)

        self.chk_cursor_real = QCheckBox("Brincadeira suave com cursor real (somente com mouse parado >1.2s, nunca digitando/jogando)")
        self.chk_cursor_real.toggled.connect(lambda on: self._set_perm("brincar_cursor_real", on))
        v3l.addWidget(self.chk_cursor_real)

        self.chk_esconder_janelas = QCheckBox("Permitir se esconder atrás de janelas abertas conforme o humor (espiadinha)")
        self.chk_esconder_janelas.toggled.connect(lambda on: self._set_perm("esconder_janelas", on))
        v3l.addWidget(self.chk_esconder_janelas)

        row_v3 = QHBoxLayout()
        b_look = QPushButton("Olhar Tela Agora")
        b_look.setProperty("primary", True)
        b_look.clicked.connect(self._inspect_screen_now)
        b_hide = QPushButton("Alternar Espiadinha Atrás da Janela")
        b_hide.clicked.connect(self._toggle_hide_now)
        row_v3.addWidget(b_look)
        row_v3.addWidget(b_hide)
        v3l.addLayout(row_v3)

        self.lbl_vision_status = QLabel()
        self.lbl_vision_status.setWordWrap(True)
        v3l.addWidget(self.lbl_vision_status)
        lay.addWidget(g_v3)

        g_auto = QGroupBox("Iniciar com o Windows")
        al = QVBoxLayout(g_auto)
        self.chk_autostart = QCheckBox("Iniciar Pestinha+ automaticamente ao ligar o Windows (--direto, sem Admin)")
        self.chk_autostart.setChecked(bool(self.app.perms.get("iniciar_windows", False)) or is_autostart_enabled())
        self.chk_autostart.toggled.connect(self._toggle_autostart)
        al.addWidget(self.chk_autostart)
        self.lbl_autostart_status = QLabel()
        self.lbl_autostart_status.setWordWrap(True)
        al.addWidget(self.lbl_autostart_status)
        lay.addWidget(g_auto)

        g_mon = QGroupBox("Múltiplos Monitores")
        ml = QVBoxLayout(g_mon)
        self.chk_multi_monitor = QCheckBox("Atravessar automaticamente entre múltiplos monitores (andar, pular, arrastar e Modo Duo)")
        self.chk_multi_monitor.setChecked(bool(self.app.perms.get("multi_monitor", True)))
        self.chk_multi_monitor.toggled.connect(self._toggle_multi_monitor)
        ml.addWidget(self.chk_multi_monitor)
        self.lbl_monitors_status = QLabel()
        self.lbl_monitors_status.setWordWrap(True)
        ml.addWidget(self.lbl_monitors_status)
        mon_row = QHBoxLayout()
        for info in self.app.monitor_infos():
            idx = info["index"]
            b_walk = QPushButton(f"Andar → Tela {idx + 1}")
            b_walk.clicked.connect(lambda _=False, i=idx: self._send_pet_screen(i, False))
            mon_row.addWidget(b_walk)
            b_port = QPushButton(f"Portal → Tela {idx + 1}")
            b_port.clicked.connect(lambda _=False, i=idx: self._send_pet_screen(i, True))
            mon_row.addWidget(b_port)
        b_next = QPushButton("Próxima Tela")
        b_next.setProperty("primary", True)
        b_next.clicked.connect(lambda: self._send_pet_screen(-1, False))
        mon_row.addWidget(b_next)
        ml.addLayout(mon_row)
        lay.addWidget(g_mon)

        g_lock = QGroupBox("Tela Bloqueada do Windows (Combo Completo Nativo)")
        ll = QVBoxLayout(g_lock)
        self.chk_lock_auto = QCheckBox("Atualizar wallpaper da Tela de Bloqueio automaticamente (pet + QI + piada)")
        self.chk_lock_auto.setChecked(bool(self.app.perms.get("lockscreen_auto", False)))
        self.chk_lock_auto.toggled.connect(self._toggle_lock_auto)
        ll.addWidget(self.chk_lock_auto)
        row_l = QHBoxLayout()
        b_lock_now = QPushButton("Atualizar Wallpaper da Tela de Bloqueio Agora")
        b_lock_now.setProperty("primary", True)
        b_lock_now.clicked.connect(self._apply_lockscreen_now)
        b_sb_now = QPushButton("Abrir Modo Descanso / Protetor de Tela Animado")
        b_sb_now.clicked.connect(self.app.open_standby)
        row_l.addWidget(b_lock_now)
        row_l.addWidget(b_sb_now)
        ll.addLayout(row_l)

        row_idle = QHBoxLayout()
        row_idle.addWidget(QLabel("Ativar Modo Descanso automaticamente após ociosidade (0 = manual):"))
        self.spn_standby_min = QSpinBox()
        self.spn_standby_min.setRange(0, 120)
        self.spn_standby_min.setSuffix(" min")
        self.spn_standby_min.setValue(int(self.app.plus_prefs.get("standby_ocioso_min", 0) or 0))
        self.spn_standby_min.valueChanged.connect(self._set_standby_idle)
        row_idle.addWidget(self.spn_standby_min)
        ll.addLayout(row_idle)

        self.lbl_lock_status = QLabel("Dica: use Win+L após atualizar o wallpaper para ver seu pet na tela bloqueada real do Windows.")
        self.lbl_lock_status.setWordWrap(True)
        ll.addWidget(self.lbl_lock_status)
        lay.addWidget(g_lock)
        lay.addStretch(1)
        scroll.setWidget(w)
        return scroll

    def _refresh_system_tab(self):
        if hasattr(self, "chk_identificar_midia"):
            for attr, pkey, default in (
                ("chk_identificar_midia", "identificar_midia", True),
                ("chk_balao_fala", "balao_fala", True),
                ("chk_visao_local", "visao_tela_local", True),
                ("chk_visao_ia", "visao_ia_tela", False),
                ("chk_cursor_visual", "interagir_cursor", True),
                ("chk_cursor_real", "brincar_cursor_real", False),
                ("chk_esconder_janelas", "esconder_janelas", True),
            ):
                cb = getattr(self, attr)
                cb.blockSignals(True)
                cb.setChecked(bool(self.app.perms.get(pkey, default)))
                cb.blockSignals(False)
            if time.monotonic() >= getattr(self, "_vision_override_until", 0.0):
                self.lbl_vision_status.setText(
                    f"Memória persistente salva em: {self.app.paths.memory} · Estado: "
                    + ("Espiando atrás da janela" if self.app.hide_ctl.hidden else "Na frente das janelas")
                )
        if hasattr(self, "lbl_monitors_status"):
            infos = self.app.monitor_infos()
            cur = self.app.current_screen_index()
            cur_label = infos[cur]["label"] if 0 <= cur < len(infos) else "Tela 1"
            lista = "  |  ".join(
                f"{i['label']} [{int(i['avail'][2] - i['avail'][0])}×{int(i['avail'][3] - i['avail'][1])}]"
                for i in infos
            )
            self.lbl_monitors_status.setText(
                f"{len(infos)} monitor(es) detectado(s) · Pet agora em: {cur_label}\n{lista}"
            )
            self.chk_multi_monitor.blockSignals(True)
            self.chk_multi_monitor.setChecked(bool(self.app.perms.get("multi_monitor", True)))
            self.chk_multi_monitor.blockSignals(False)

    def _set_perm(self, key: str, enabled: bool):
        self.app.apply_perms({**self.app.perms, key: bool(enabled)})

    def _inspect_screen_now(self):
        self._vision_override_until = time.monotonic() + 8.0
        res = self.app.inspect_screen_now(silent_if_unchanged=False)
        if not res.get("allowed", True):
            self.lbl_vision_status.setText("Privacidade ativa: janela sensível detectada — captura bloqueada automaticamente.")
        else:
            txt = res.get("comment") or res.get("summary") or "Tela observada."
            self.lbl_vision_status.setText(f"Leitura da tela: {txt}")
        self._refresh_system_tab()

    def _toggle_hide_now(self):
        self._vision_override_until = time.monotonic() + 6.0
        hidden = self.app.toggle_hide_behind()
        self.lbl_vision_status.setText(
            "Pet espiando atrás da janela ativa!" if hidden else "Pet voltou para frente das janelas."
        )

    def _toggle_autostart(self, enabled: bool):
        self.app.apply_perms({**self.app.perms, "iniciar_windows": bool(enabled)})
        self.lbl_autostart_status.setText(
            "Inicialização automática com o Windows ativada." if enabled else "Inicialização automática desativada."
        )

    def _toggle_multi_monitor(self, enabled: bool):
        self.app.apply_perms({**self.app.perms, "multi_monitor": bool(enabled)})
        self._refresh_system_tab()

    def _send_pet_screen(self, idx: int, instant: bool):
        if idx < 0:
            self.app.cycle_screen(instant=instant)
        else:
            self.app.send_to_screen(idx, instant=instant)
        self._refresh_system_tab()

    def _toggle_lock_auto(self, enabled: bool):
        self.app.apply_perms({**self.app.perms, "lockscreen_auto": bool(enabled)})

    def _set_standby_idle(self, minutes: int):
        self.app.plus_prefs["standby_ocioso_min"] = int(minutes)
        self.app.save_plus_state()

    def _apply_lockscreen_now(self):
        ok, msg, _path = self.app.update_lockscreen_wallpaper(apply_os=True)
        self.lbl_lock_status.setText(msg)
        if ok:
            self.app.sound.play("achievement")
