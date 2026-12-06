from __future__ import annotations

import json
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core.lan_sync import (
    LanSyncServer,
    parse_pairing_input,
    pull_bundle_from_peer,
    send_bundle_to_peer,
    sync_bundle_with_peer,
)
from ...core.unified_backup import validate_bundle
from .widgets import QrCodeWidget


class TeleportBackupTabMixin:
    def _build_teleport_backup_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        g_lan = QGroupBox("Teletransporte & Sync PC ↔ Android (Wi-Fi Local sem nuvem)")
        ll = QHBoxLayout(g_lan)

        self.qr_widget = QrCodeWidget()
        ll.addWidget(self.qr_widget)

        ctrl = QVBoxLayout()
        self.cmb_lan_mode = QComboBox()
        self.cmb_lan_mode.addItem("Teletransportar (portal + recolhe na origem)", "teleport")
        self.cmb_lan_mode.addItem("Sincronizar (mantém ativo nos dois)", "sync")
        ctrl.addWidget(self.cmb_lan_mode)

        row_srv = QHBoxLayout()
        self.btn_srv_send = QPushButton("QR p/ Celular Puxar (Enviar)")
        self.btn_srv_send.setProperty("primary", True)
        self.btn_srv_send.clicked.connect(lambda: self._start_lan_server("send"))
        self.btn_srv_sync = QPushButton("QR p/ Sincronizar (2 Vias)")
        self.btn_srv_sync.clicked.connect(lambda: self._start_lan_server("sync", force_mode="sync"))
        self.btn_srv_recv = QPushButton("Aguardar Envio do Celular")
        self.btn_srv_recv.clicked.connect(lambda: self._start_lan_server("receive"))
        row_srv.addWidget(self.btn_srv_send)
        row_srv.addWidget(self.btn_srv_sync)
        row_srv.addWidget(self.btn_srv_recv)
        ctrl.addLayout(row_srv)

        self.lbl_lan_info = QLabel("Servidor parado. Escaneie o QR no app Android na mesma rede Wi-Fi (tráfego cifrado).")
        self.lbl_lan_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_lan_info.setWordWrap(True)
        ctrl.addWidget(self.lbl_lan_info)

        row_cli = QHBoxLayout()
        self.txt_peer = QLineEdit()
        self.txt_peer.setPlaceholderText("Conectar ao Android: IP:PORTA PIN ou pestinha://sync?...")
        row_cli.addWidget(self.txt_peer, 1)
        self.btn_lan_push = QPushButton("Enviar p/ Android")
        self.btn_lan_push.clicked.connect(self._lan_push_to_peer)
        self.btn_lan_pull = QPushButton("Puxar do Android")
        self.btn_lan_pull.clicked.connect(self._lan_pull_from_peer)
        self.btn_lan_sync = QPushButton("Sincronizar")
        self.btn_lan_sync.clicked.connect(self._lan_sync_with_peer)
        row_cli.addWidget(self.btn_lan_push)
        row_cli.addWidget(self.btn_lan_pull)
        row_cli.addWidget(self.btn_lan_sync)
        ctrl.addLayout(row_cli)
        ll.addLayout(ctrl, 1)
        lay.addWidget(g_lan)

        g_bk = QGroupBox("Backup Unificado Completo v2 (.json)")
        bl = QHBoxLayout(g_bk)
        self.btn_bk_exp = QPushButton("Exportar Backup Completo v2...")
        self.btn_bk_exp.setProperty("primary", True)
        self.btn_bk_exp.clicked.connect(self._export_unified)
        self.btn_bk_imp = QPushButton("Restaurar Backup (v2 ou v1 legado)...")
        self.btn_bk_imp.clicked.connect(self._import_unified)
        bl.addWidget(self.btn_bk_exp)
        bl.addWidget(self.btn_bk_imp)
        lay.addWidget(g_bk)
        self._icon_buttons = getattr(self, "_icon_buttons", []) + [
            ("btn_srv_send", "qr"),
            ("btn_srv_sync", "sync"),
            ("btn_srv_recv", "pull"),
            ("btn_lan_push", "push"),
            ("btn_lan_pull", "pull"),
            ("btn_lan_sync", "sync"),
            ("btn_bk_exp", "backup"),
            ("btn_bk_imp", "restore"),
            ("btn_chat_send", "chat"),
        ]
        return w

    def _stop_lan_server(self):
        if self._lan_server is not None:
            self._lan_server.stop()
            self._lan_server = None

    def _set_lan_status(self, msg: str):
        self.lbl_lan_info.setText(msg)

    def _start_lan_server(self, role: str, force_mode: str | None = None):
        self._stop_lan_server()
        mode = force_mode if force_mode else self.cmb_lan_mode.currentData()
        if role == "sync":
            mode = "sync"
        bundle_snap = self.app.build_unified_bundle(scope="full") if role in ("send", "sync") or mode == "sync" else None
        self._lan_server = LanSyncServer(
            device_name="Pestinha+ PC",
            mode=mode,
            role=role,
            on_receive=lambda bundle, m: self.lan_received.emit(bundle, m),
            on_pulled=lambda m: self.lan_pulled.emit(m),
            on_synced=lambda bundle: self.lan_received.emit(bundle, "sync"),
            bundle_provider=(lambda snap=bundle_snap: snap) if bundle_snap is not None else None,
            timeout_seconds=300,
        )
        info = self._lan_server.start()
        self.qr_widget.set_text(info["uri"])
        if role == "sync":
            acao = "Escaneie o QR no Android para sincronizar nos dois lados (mesclagem sem perdas)"
        elif role == "send":
            acao = "Escaneie o QR no Android para puxar este pet"
        else:
            acao = "Aguardando Android enviar o pet"
        self.lbl_lan_info.setText(
            f"{acao} ({mode})\nEndereço: {info['host']}:{info['port']}   |   PIN: {info['pin']}"
        )

    def _on_lan_bundle_pulled(self, mode: str):
        self.app.sound.play("portal")
        self.app.record_plus_event("teleport", detail=f"Celular puxou o pet ({mode})")
        if mode == "teleport":
            self.app.pet.start_portal("out", 1.1)
            self.lbl_lan_info.setText("Pet teletransportado para o Android! Recolhendo no PC...")
            QTimer.singleShot(950, lambda: self.app.apply_perms(dict(self.app.perms, ativo=False)))
        else:
            self.lbl_lan_info.setText("Pet copiado para o Android com sucesso (mantido ativo no PC)!")
        self.qr_widget.set_text("")
        self.refresh_all()

    def _lan_sync_with_peer(self):
        try:
            parsed = parse_pairing_input(self.txt_peer.text())
        except Exception as exc:
            QMessageBox.warning(self, "Sincronização", str(exc))
            return
        local_bundle = self.app.build_unified_bundle(scope="full")
        self.lbl_lan_info.setText("Sincronizando cérebro e progresso (2 vias)...")

        def worker():
            try:
                data = sync_bundle_with_peer(parsed["host"], parsed["port"], parsed["pin"], local_bundle)
                self.lan_received.emit(data["bundle"], "sync")
            except Exception as exc:
                self.lan_status.emit(f"Erro ao sincronizar: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    def _lan_push_to_peer(self):
        try:
            parsed = parse_pairing_input(self.txt_peer.text())
        except Exception as exc:
            QMessageBox.warning(self, "Teletransporte", str(exc))
            return
        mode = self.cmb_lan_mode.currentData()
        bundle = self.app.build_unified_bundle(scope="full")

        def worker():
            try:
                resp = send_bundle_to_peer(parsed["host"], parsed["port"], parsed["pin"], bundle, mode=mode)
                self.lan_status.emit(f"Enviado com sucesso ({resp.get('mode')}) para {parsed['host']}!")
            except Exception as exc:
                self.lan_status.emit(f"Erro ao enviar: {exc}")

        if mode == "teleport":
            self.app.pet.start_portal("out", 1.2)
            self.app.sound.play("portal")
            self.app.record_plus_event("teleport", detail="Teletransportou pet para Android")
        threading.Thread(target=worker, daemon=True).start()

    def _lan_pull_from_peer(self):
        try:
            parsed = parse_pairing_input(self.txt_peer.text())
        except Exception as exc:
            QMessageBox.warning(self, "Teletransporte", str(exc))
            return

        def worker():
            try:
                data = pull_bundle_from_peer(parsed["host"], parsed["port"], parsed["pin"])
                self.lan_received.emit(data["bundle"], data.get("mode", "teleport"))
            except Exception as exc:
                self.lan_status.emit(f"Erro ao receber: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    def _on_lan_bundle_received(self, bundle: dict, mode: str):
        try:
            self.app.restore_unified_bundle(bundle)
            self.app.pet.start_portal("in", 1.2)
            self.app.sound.play("portal")
            self.app.record_plus_event("teleport", detail=f"Recebeu pet via Wi-Fi ({mode})")
            self.lbl_lan_info.setText(f"Pet '{bundle['pet_id']}' recebido e restaurado com sucesso ({mode})!")
            self.refresh_all()
        except Exception as exc:
            self.lbl_lan_info.setText(f"Falha ao aplicar pacote: {exc}")

    def _export_unified(self):
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Exportar Backup Unificado v2", f"pestinha-plus-{self.app.pet_id}.json", "JSON (*.json)"
        )
        if not path_str:
            return
        bundle = self.app.build_unified_bundle(scope="full")
        Path(path_str).write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        QMessageBox.information(self, "Backup Unificado", f"Backup v2 salvo em:\n{path_str}")

    def _import_unified(self):
        path_str, _ = QFileDialog.getOpenFileName(self, "Restaurar Backup Unificado", "", "JSON (*.json)")
        if not path_str:
            return
        try:
            raw = Path(path_str).read_text(encoding="utf-8")
            bundle = validate_bundle(raw)
            self.app.restore_unified_bundle(bundle)
            QMessageBox.information(self, "Backup Restaurado", f"Dados de '{bundle['pet_id']}' restaurados com sucesso!")
            self.refresh_all()
        except Exception as exc:
            QMessageBox.warning(self, "Erro ao restaurar", str(exc))
