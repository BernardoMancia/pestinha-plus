from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import config
from ..body.desenho_rosto import (
    ACESSORIOS,
    COR_PADRAO_ACESSORIO,
    PADRAO,
    aparencia_de,
    aparencia_para_dict,
    draw_face,
)
from ..core.ai_chat import DEFAULT_GEMINI_MODEL, DEFAULT_OLLAMA_MODEL, DEFAULT_OLLAMA_URL, PetChatSession
from ..core.emotion import EYE_SHAPES
from ..core.lan_sync import (
    LanSyncServer,
    encode_qr_matrix,
    parse_pairing_input,
    pull_bundle_from_peer,
    send_bundle_to_peer,
)
from ..core.pet_studio import (
    TEMPERAMENT_SLIDERS,
    build_pet_definition,
    delete_custom_pet,
    list_custom_pets,
    save_custom_pet,
)
from ..core.progression import UNLOCKABLE_ACCESSORIES
from ..core.unified_backup import validate_bundle
from ..store import read_json, write_json

DARK_QSS = """
QDialog, QWidget { background: #101512; color: #eef6ef; font-family: 'Segoe UI'; font-size: 10pt; }
QTabWidget::pane { border: 1px solid #304235; border-radius: 8px; background: #151c17; }
QTabBar::tab { background: #1b241e; color: #a0b3a4; padding: 8px 14px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }
QTabBar::tab:selected { background: #26362b; color: #63e56f; font-weight: bold; }
QGroupBox { border: 1px solid #304235; border-radius: 8px; margin-top: 10px; padding-top: 10px; font-weight: bold; color: #63e56f; }
QPushButton { background: #223026; color: #eef6ef; border: 1px solid #38503e; border-radius: 6px; padding: 6px 12px; }
QPushButton:hover { background: #2d4033; }
QPushButton[primary="true"] { background: #63e56f; color: #101512; font-weight: bold; border: none; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QListWidget { background: #18211b; color: #eef6ef; border: 1px solid #304235; border-radius: 6px; padding: 4px 6px; }
QProgressBar { border: 1px solid #304235; border-radius: 5px; background: #18211b; text-align: center; }
QProgressBar::chunk { background: #63e56f; border-radius: 4px; }
"""

LIGHT_QSS = """
QDialog, QWidget { background: #f4f7f5; color: #162119; font-family: 'Segoe UI'; font-size: 10pt; }
QTabWidget::pane { border: 1px solid #c4d4c9; border-radius: 8px; background: #ffffff; }
QTabBar::tab { background: #e3ece6; color: #44594a; padding: 8px 14px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }
QTabBar::tab:selected { background: #ffffff; color: #1d7a34; font-weight: bold; }
QGroupBox { border: 1px solid #c4d4c9; border-radius: 8px; margin-top: 10px; padding-top: 10px; font-weight: bold; color: #1d7a34; }
QPushButton { background: #e7f0ea; color: #162119; border: 1px solid #b5cabd; border-radius: 6px; padding: 6px 12px; }
QPushButton:hover { background: #d5e6db; }
QPushButton[primary="true"] { background: #279e43; color: #ffffff; font-weight: bold; border: none; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QListWidget { background: #ffffff; color: #162119; border: 1px solid #bfd0c5; border-radius: 6px; padding: 4px 6px; }
QProgressBar { border: 1px solid #bfd0c5; border-radius: 5px; background: #e9f0eb; text-align: center; }
QProgressBar::chunk { background: #279e43; border-radius: 4px; }
"""

ACCESSORY_LABELS = {
    "aura_neon": "Aura Neon",
    "faixa": "Faixa",
    "gravata": "Gravata",
    "barba": "Barba",
    "laco": "Laço",
    "oculos": "Óculos",
    "oculos_escuros": "Óculos Escuros",
    "elmo_viking": "Elmo Viking",
    "coroa": "Coroa Real",
    "chapeu_mago": "Chapéu de Mago",
    "fone_gamer": "Fone Gamer",
}


class PetPreviewWidget(QWidget):

    def __init__(self, aparencia=PADRAO):
        super().__init__()
        self.setFixedSize(170, 140)
        self.aparencia = aparencia

    def set_aparencia(self, aparencia):
        self.aparencia = aparencia
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2 + 8)
        p.scale(0.85, 0.85)
        draw_face(p, dict(EYE_SHAPES["feliz"]), (0.0, 0.0), 1.0, "feliz", aparencia=self.aparencia)
        p.end()


class QrCodeWidget(QWidget):

    def __init__(self):
        super().__init__()
        self.setFixedSize(180, 180)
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
            p.drawText(self.rect(), Qt.AlignCenter, "Inicie o servidor LAN\npara gerar o QR Code")
            p.end()
            return
        n = len(self._matrix)
        margin = 12.0
        cell = (min(self.width(), self.height()) - margin * 2) / n
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#000000"))
        for r, row in enumerate(self._matrix):
            for c, val in enumerate(row):
                if val:
                    p.drawRect(QRectF(margin + c * cell, margin + r * cell, cell + 0.3, cell + 0.3))
        p.end()


class PlusHubDialog(QDialog):

    chat_reply_ready = Signal(dict)
    lan_received = Signal(dict, str)
    lan_status = Signal(str)

    def __init__(self, app_ref, initial_tab: int = 0):
        super().__init__()
        self.app = app_ref
        self.setWindowTitle(f"Pestinha+ • Central de {app_ref.nome}")
        self.resize(740, 560)

        self._lan_server: LanSyncServer | None = None
        self._pomo_remaining = 0
        self._pomo_running = False
        self._pomo_timer = QTimer(self)
        self._pomo_timer.timeout.connect(self._tick_pomodoro)

        self.chat_session = PetChatSession(read_json(self.app.paths.ai_config, default={}))
        self.chat_reply_ready.connect(self._on_chat_reply)
        self.lan_received.connect(self._on_lan_bundle_received)
        self.lan_status.connect(self._set_lan_status)

        root = QVBoxLayout(self)

        hdr = QHBoxLayout()
        self.lbl_header = QLabel()
        self.lbl_header.setFont(QFont("Segoe UI", 12, QFont.Bold))
        hdr.addWidget(self.lbl_header, 1)
        btn_theme = QPushButton("Alternar Tema")
        btn_theme.clicked.connect(self._toggle_theme)
        hdr.addWidget(btn_theme)
        root.addLayout(hdr)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_care_routine_tab(), "Cuidados & Rotina")
        self.tabs.addTab(self._build_visual_audio_tab(), "Visual & Som")
        self.tabs.addTab(self._build_studio_tab(), "Pet Studio")
        self.tabs.addTab(self._build_progression_tab(), "XP & Conquistas")
        self.tabs.addTab(self._build_chat_tab(), "Chat IA")
        self.tabs.addTab(self._build_teleport_backup_tab(), "Teletransporte & Backup")
        root.addWidget(self.tabs, 1)

        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)

        self._apply_theme()
        self.refresh_all()

    def _apply_theme(self):
        theme = self.app.plus_prefs.get("theme", "dark")
        self.setStyleSheet(LIGHT_QSS if theme == "light" else DARK_QSS)

    def _toggle_theme(self):
        cur = self.app.plus_prefs.get("theme", "dark")
        self.app.plus_prefs["theme"] = "light" if cur == "dark" else "dark"
        self.app.save_plus_state()
        self._apply_theme()


    def _build_care_routine_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        g_care = QGroupBox("Cuidados do Pet (simulados)")
        cl = QVBoxLayout(g_care)
        self.lbl_care = QLabel()
        cl.addWidget(self.lbl_care)
        row_c = QHBoxLayout()
        for label, act in [
            ("Servir Lanche", "feed"),
            ("Cuidar / Descansar", "treat"),
            ("Cobertor (Frio)", "warm"),
            ("Sombra (Calor)", "cool"),
        ]:
            b = QPushButton(label)
            if act == "feed":
                b.setProperty("primary", True)
            b.clicked.connect(lambda _=False, a=act: self._do_care(a))
            row_c.addWidget(b)
        cl.addLayout(row_c)
        lay.addWidget(g_care)

        g_pomo = QGroupBox("Foco (Pomodoro) & Hidratação")
        pl = QHBoxLayout(g_pomo)
        self.spin_pomo = QSpinBox()
        self.spin_pomo.setRange(1, 90)
        self.spin_pomo.setValue(25)
        self.spin_pomo.setSuffix(" min")
        pl.addWidget(self.spin_pomo)
        self.lbl_pomo = QLabel("Pronto (25:00)")
        pl.addWidget(self.lbl_pomo, 1)
        self.btn_pomo = QPushButton("Iniciar Foco")
        self.btn_pomo.setProperty("primary", True)
        self.btn_pomo.clicked.connect(self._toggle_pomodoro)
        pl.addWidget(self.btn_pomo)

        self.lbl_water = QLabel()
        pl.addWidget(self.lbl_water)
        btn_water = QPushButton("+1 Copo d'água")
        btn_water.clicked.connect(self._add_water)
        pl.addWidget(btn_water)
        lay.addWidget(g_pomo)

        g_tasks = QGroupBox("Tarefas da Rotina")
        tl = QVBoxLayout(g_tasks)
        row_add = QHBoxLayout()
        self.txt_task = QLineEdit()
        self.txt_task.setPlaceholderText("Nova tarefa com prazo ou entrega...")
        row_add.addWidget(self.txt_task, 1)
        btn_add = QPushButton("Adicionar")
        btn_add.clicked.connect(self._add_task)
        row_add.addWidget(btn_add)
        tl.addLayout(row_add)
        self.list_tasks = QListWidget()
        tl.addWidget(self.list_tasks, 1)
        row_t = QHBoxLayout()
        btn_done = QPushButton("Concluir selecionada (+25 XP)")
        btn_done.setProperty("primary", True)
        btn_done.clicked.connect(self._complete_task)
        btn_del = QPushButton("Remover")
        btn_del.clicked.connect(self._remove_task)
        row_t.addWidget(btn_done)
        row_t.addWidget(btn_del)
        tl.addLayout(row_t)
        lay.addWidget(g_tasks, 1)
        return w

    def _do_care(self, action: str):
        msg = self.app.perform_care(action)
        if msg:
            self.refresh_all()

    def _toggle_pomodoro(self):
        if self._pomo_running:
            self._pomo_running = False
            self._pomo_timer.stop()
            self.btn_pomo.setText("Iniciar Foco")
            self.lbl_pomo.setText("Foco pausado")
        else:
            self._pomo_remaining = self.spin_pomo.value() * 60
            self._pomo_running = True
            self.btn_pomo.setText("Parar Foco")
            self._pomo_timer.start(1000)
            self._update_pomo_label()

    def _update_pomo_label(self):
        m, s = divmod(max(0, self._pomo_remaining), 60)
        self.lbl_pomo.setText(f"Foco ativo: {m:02d}:{s:02d}")

    def _tick_pomodoro(self):
        self._pomo_remaining -= 1
        if self._pomo_remaining <= 0:
            self._pomo_running = False
            self._pomo_timer.stop()
            self.btn_pomo.setText("Iniciar Foco")
            self.lbl_pomo.setText("Sessão concluída! (+35 XP)")
            self.app.record_plus_event("focus_done", detail="Sessão de foco concluída")
            self.app.sound.play("achievement")
            self.app.pet.emit_particles("stars", 12)
            self.refresh_all()
        else:
            self._update_pomo_label()

    def _add_water(self):
        self.app.routine["water_today"] = int(self.app.routine.get("water_today", 0)) + 1
        self.app.record_plus_event("water", detail="Copo de água registrado")
        self.app.sound.play("care")
        self.app.save_plus_state()
        self.refresh_all()

    def _add_task(self):
        title = self.txt_task.text().strip()
        if not title:
            return
        tasks = self.app.routine.setdefault("tasks", [])
        tasks.append({"title": title, "done": False, "created_at": int(time.time())})
        self.txt_task.clear()
        self.app.save_plus_state()
        self.refresh_all()

    def _complete_task(self):
        idx = self.list_tasks.currentRow()
        tasks = self.app.routine.get("tasks", [])
        if 0 <= idx < len(tasks) and not tasks[idx].get("done"):
            tasks[idx]["done"] = True
            self.app.record_plus_event("task_done", detail=tasks[idx]["title"])
            self.app.sound.play("win")
            self.app.pet.emit_particles("stars", 10)
            self.app.save_plus_state()
            self.refresh_all()

    def _remove_task(self):
        idx = self.list_tasks.currentRow()
        tasks = self.app.routine.get("tasks", [])
        if 0 <= idx < len(tasks):
            tasks.pop(idx)
            self.app.save_plus_state()
            self.refresh_all()


    def _build_visual_audio_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        left = QVBoxLayout()
        self.preview = PetPreviewWidget(self.app.pet.aparencia)
        left.addWidget(self.preview, alignment=Qt.AlignCenter)

        self._ap_dict = aparencia_para_dict(self.app.pet.aparencia)
        g_col = QGroupBox("Cores do Pet")
        cl = QVBoxLayout(g_col)
        for key, label in [("moldura", "Moldura"), ("olho", "Olhos"), ("tela", "Tela"), ("casca", "Casca")]:
            btn = QPushButton(f"Cor: {label}")
            btn.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            cl.addWidget(btn)
        btn_reset = QPushButton("Restaurar Original")
        btn_reset.clicked.connect(self._reset_appearance)
        cl.addWidget(btn_reset)
        left.addWidget(g_col)

        g_sfx = QGroupBox("Áudio Retrô & Ambiente")
        sl = QVBoxLayout(g_sfx)
        self.chk_sound = QCheckBox("Ativar efeitos sonoros retrô (chiptune)")
        self.chk_sound.setChecked(self.app.sound.enabled)
        self.chk_sound.toggled.connect(self._on_sound_toggle)
        sl.addWidget(self.chk_sound)

        self.slider_vol = QSlider(Qt.Horizontal)
        self.slider_vol.setRange(0, 100)
        self.slider_vol.setValue(int(round(self.app.sound.volume * 100)))
        self.slider_vol.valueChanged.connect(self._on_volume_change)
        sl.addWidget(self.slider_vol)

        btn_test_sfx = QPushButton("Testar Som")
        btn_test_sfx.clicked.connect(lambda: self.app.sound.play("caress"))
        sl.addWidget(btn_test_sfx)

        self.chk_daynight = QCheckBox("Ciclo visual dia/noite sutil")
        self.chk_daynight.setChecked(bool(self.app.plus_prefs.get("day_night", True)))
        self.chk_daynight.toggled.connect(self._on_daynight_toggle)
        sl.addWidget(self.chk_daynight)
        left.addWidget(g_sfx)
        lay.addLayout(left)

        right = QGroupBox("Acessórios Combináveis em Camadas")
        rl = QVBoxLayout(right)
        self._acc_checks: dict[str, QCheckBox] = {}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        il = QVBoxLayout(inner)
        for aid in ACESSORIOS:
            cb = QCheckBox(ACCESSORY_LABELS.get(aid, aid))
            cb.toggled.connect(lambda checked, a=aid: self._toggle_accessory(a, checked))
            self._acc_checks[aid] = cb
            il.addWidget(cb)
        il.addStretch(1)
        scroll.setWidget(inner)
        rl.addWidget(scroll)
        btn_apply_ap = QPushButton("Salvar Visual do Pet")
        btn_apply_ap.setProperty("primary", True)
        btn_apply_ap.clicked.connect(self._save_appearance)
        rl.addWidget(btn_apply_ap)
        lay.addWidget(right, 1)
        return w

    def _pick_color(self, key: str):
        cur = QColor(self._ap_dict.get(key, "#63e56f"))
        chosen = QColorDialog.getColor(cur, self, f"Escolher cor ({key})")
        if chosen.isValid():
            self._ap_dict[key] = chosen.name()
            self._update_appearance_preview()

    def _toggle_accessory(self, aid: str, checked: bool):
        accs = self._ap_dict.setdefault("acessorios", {})
        if checked:
            if not self.app.progression.is_accessory_unlocked(aid):
                cb = self._acc_checks[aid]
                cb.blockSignals(True)
                cb.setChecked(False)
                cb.blockSignals(False)
                req = UNLOCKABLE_ACCESSORIES[aid]["requisito"]
                QMessageBox.information(self, "Acessório bloqueado", f"Desbloqueie '{ACCESSORY_LABELS[aid]}': {req}")
                return
            accs[aid] = accs.get(aid) or COR_PADRAO_ACESSORIO.get(aid, "#ffffff")
        else:
            accs.pop(aid, None)
        self._update_appearance_preview()

    def _update_appearance_preview(self):
        ap = aparencia_de(self._ap_dict)
        self.preview.set_aparencia(ap)

    def _save_appearance(self):
        self.app.apply_custom_appearance(self._ap_dict)
        if len(self._ap_dict.get("acessorios", {})) >= 2:
            self.app.record_plus_event("layered_style", detail="Combinou múltiplos acessórios")
        self.app.sound.play("care")
        self.refresh_all()

    def _reset_appearance(self):
        pet_def = config.load_pet(self.app.paths, self.app.pet_id)
        self._ap_dict = aparencia_para_dict(aparencia_de(pet_def.get("aparencia")))
        self.app.apply_custom_appearance(self._ap_dict)
        self.refresh_all()

    def _on_sound_toggle(self, on: bool):
        self.app.sound.enabled = on
        self.app.plus_prefs["sound_enabled"] = on
        self.app.save_plus_state()

    def _on_volume_change(self, val: int):
        self.app.sound.set_volume(val / 100.0)
        self.app.plus_prefs["sound_volume"] = round(val / 100.0, 2)
        self.app.save_plus_state()

    def _on_daynight_toggle(self, on: bool):
        self.app.plus_prefs["day_night"] = on
        self.app.pet.day_night_enabled = on
        self.app.save_plus_state()


    def _build_studio_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        left = QVBoxLayout()
        left.addWidget(QLabel("Pets personalizados criados:"))
        self.list_custom = QListWidget()
        left.addWidget(self.list_custom, 1)
        btn_del = QPushButton("Excluir selecionado")
        btn_del.clicked.connect(self._studio_delete)
        left.addWidget(btn_del)
        lay.addLayout(left, 1)

        right = QGroupBox("Criar Novo Personagem")
        form = QFormLayout(right)
        self.st_name = QLineEdit()
        self.st_name.setPlaceholderText("Ex.: Pipoca, CyberCat, Astro...")
        self.st_desc = QLineEdit()
        self.st_desc.setPlaceholderText("Personalidade e história curta")
        self.st_frame = QLineEdit("#4fc3f7")
        self.st_eye = QLineEdit("#80deea")
        self.st_acc = QComboBox()
        self.st_acc.addItem("Sem acessório", "")
        for aid in ACESSORIOS:
            self.st_acc.addItem(ACCESSORY_LABELS[aid], aid)
        self.st_phrases = QPlainTextEdit()
        self.st_phrases.setPlaceholderText("Uma frase por linha (recadinhos do seu pet)")
        self.st_phrases.setMaximumHeight(75)

        form.addRow("Nome:", self.st_name)
        form.addRow("Descrição:", self.st_desc)
        form.addRow("Cor moldura (#hex):", self.st_frame)
        form.addRow("Cor olhos (#hex):", self.st_eye)
        form.addRow("Acessório inicial:", self.st_acc)
        form.addRow("Frases:", self.st_phrases)

        self._temp_sliders: dict[str, QSlider] = {}
        for key, label in TEMPERAMENT_SLIDERS[:4]:
            sl = QSlider(Qt.Horizontal)
            sl.setRange(50, 200)
            sl.setValue(120)
            self._temp_sliders[key] = sl
            form.addRow(f"{label}:", sl)

        btn_create = QPushButton("Criar Personagem (+40 XP)")
        btn_create.setProperty("primary", True)
        btn_create.clicked.connect(self._studio_create)
        form.addRow(btn_create)
        lay.addWidget(right, 2)
        return w

    def _studio_create(self):
        nome = self.st_name.text().strip()
        if not nome:
            QMessageBox.warning(self, "Pet Studio", "Informe um nome para o novo personagem.")
            return
        acc_val = self.st_acc.currentData()
        accs = [acc_val] if acc_val else []
        temp = {k: sl.value() / 100.0 for k, sl in self._temp_sliders.items()}
        frases = [ln.strip() for ln in self.st_phrases.toPlainText().splitlines() if ln.strip()]
        try:
            pid, defn = build_pet_definition(
                nome=nome,
                descricao=self.st_desc.text().strip(),
                cores={"moldura": self.st_frame.text().strip(), "olho": self.st_eye.text().strip()},
                acessorios=accs,
                temperamento=temp,
                frases=frases,
            )
            save_custom_pet(self.app.paths.pets, pid, defn)
            self.app.record_plus_event("pet_created", detail=f"Criou {nome}")
            self.app.sound.play("achievement")
            self.st_name.clear()
            self.st_desc.clear()
            self.st_phrases.clear()
            QMessageBox.information(self, "Pet Studio", f"Personagem '{nome}' ({pid}) criado! Já está disponível em Configurações e no Modo Duo.")
            self.refresh_all()
        except Exception as exc:
            QMessageBox.warning(self, "Erro no Pet Studio", str(exc))

    def _studio_delete(self):
        item = self.list_custom.currentItem()
        if not item:
            return
        pid = item.data(Qt.UserRole)
        if delete_custom_pet(self.app.paths.pets, pid):
            self.refresh_all()


    def _build_progression_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.lbl_xp = QLabel()
        self.lbl_xp.setFont(QFont("Segoe UI", 11, QFont.Bold))
        lay.addWidget(self.lbl_xp)
        self.bar_xp = QProgressBar()
        self.bar_xp.setRange(0, 100)
        lay.addWidget(self.bar_xp)
        self.list_ach = QListWidget()
        lay.addWidget(self.list_ach, 2)
        lay.addWidget(QLabel("Diário de Evolução:"))
        self.list_journal = QListWidget()
        lay.addWidget(self.list_journal, 1)
        return w


    def _build_chat_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        g_cfg = QGroupBox("Configuração do Chat (100% Opcional — Offline por padrão)")
        cf = QFormLayout(g_cfg)
        self.cmb_ai_mode = QComboBox()
        self.cmb_ai_mode.addItem("Offline (Personalidade e emoção local — sem internet)", "off")
        self.cmb_ai_mode.addItem("Gemini API (chave própria do usuário)", "gemini")
        self.cmb_ai_mode.addItem("Ollama / Servidor Local OpenAI-compatível", "ollama")
        self.txt_gemini_key = QLineEdit()
        self.txt_gemini_key.setEchoMode(QLineEdit.Password)
        self.txt_gemini_key.setPlaceholderText("Cole sua Gemini API Key (salva só localmente em memory/)")
        self.txt_gemini_model = QLineEdit(DEFAULT_GEMINI_MODEL)
        self.txt_ollama_url = QLineEdit(DEFAULT_OLLAMA_URL)
        self.txt_ollama_model = QLineEdit(DEFAULT_OLLAMA_MODEL)

        cfg = self.chat_session.config
        idx = self.cmb_ai_mode.findData(cfg["mode"])
        if idx >= 0:
            self.cmb_ai_mode.setCurrentIndex(idx)
        self.txt_gemini_key.setText(cfg["gemini_api_key"])
        self.txt_gemini_model.setText(cfg["gemini_model"])
        self.txt_ollama_url.setText(cfg["ollama_url"])
        self.txt_ollama_model.setText(cfg["ollama_model"])

        btn_save_ai = QPushButton("Salvar Configuração de IA")
        btn_save_ai.clicked.connect(self._save_ai_config)
        cf.addRow("Provedor:", self.cmb_ai_mode)
        cf.addRow("Gemini API Key:", self.txt_gemini_key)
        cf.addRow("Modelo Gemini:", self.txt_gemini_model)
        cf.addRow("URL Ollama/Local:", self.txt_ollama_url)
        cf.addRow("Modelo Local:", self.txt_ollama_model)
        cf.addRow(btn_save_ai)
        lay.addWidget(g_cfg)

        self.txt_chat_log = QPlainTextEdit()
        self.txt_chat_log.setReadOnly(True)
        lay.addWidget(self.txt_chat_log, 1)

        row_send = QHBoxLayout()
        self.txt_chat_msg = QLineEdit()
        self.txt_chat_msg.setPlaceholderText(f"Converse com {self.app.nome}...")
        self.txt_chat_msg.returnPressed.connect(self._send_chat)
        row_send.addWidget(self.txt_chat_msg, 1)
        self.btn_chat_send = QPushButton("Enviar")
        self.btn_chat_send.setProperty("primary", True)
        self.btn_chat_send.clicked.connect(self._send_chat)
        row_send.addWidget(self.btn_chat_send)
        lay.addLayout(row_send)
        return w

    def _save_ai_config(self):
        cfg = {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }
        self.chat_session.update_config(cfg)
        write_json(self.app.paths.ai_config, cfg)
        QMessageBox.information(self, "Chat IA", "Configuração salva localmente em memory/ai_chat.json.")

    def _send_chat(self):
        msg = self.txt_chat_msg.text().strip()
        if not msg:
            return
        self.txt_chat_msg.clear()
        self.txt_chat_log.appendPlainText(f"Você: {msg}")
        self.btn_chat_send.setEnabled(False)
        state = {
            "emotion": self.app.pet_state.emotion,
            "energy": self.app.drives.energy,
            "hunger": self.app.care.hunger,
            "context": self.app.activity,
            "level": self.app.progression.level,
        }
        pet_id = self.app.pet_id
        pet_name = self.app.nome
        desc = self.app.pet_def.get("descricao", "")
        phrases = self.app.pet_def.get("frases")

        def worker():
            res = self.chat_session.send(pet_id, pet_name, msg, state=state, description=desc, custom_phrases=phrases)
            self.chat_reply_ready.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_chat_reply(self, res: dict):
        self.btn_chat_send.setEnabled(True)
        tag = f" [{res.get('provider', 'offline')}]"
        self.txt_chat_log.appendPlainText(f"{self.app.nome}{tag}: {res.get('reply', '')}")
        if res.get("fallback_reason"):
            self.txt_chat_log.appendPlainText(f"  ↳ {res['fallback_reason']}")
        self.app.record_plus_event("chat", detail="Conversou no Chat")
        self.app.sound.play("caress")
        self.refresh_all()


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
        btn_srv_send = QPushButton("Abrir Portal p/ Enviar ao Android")
        btn_srv_send.setProperty("primary", True)
        btn_srv_send.clicked.connect(lambda: self._start_lan_server("send"))
        btn_srv_recv = QPushButton("Aguardar Recebimento do Android")
        btn_srv_recv.clicked.connect(lambda: self._start_lan_server("receive"))
        row_srv.addWidget(btn_srv_send)
        row_srv.addWidget(btn_srv_recv)
        ctrl.addLayout(row_srv)

        self.lbl_lan_info = QLabel("Servidor parado. Mesma rede Wi-Fi exigida.")
        self.lbl_lan_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_lan_info.setWordWrap(True)
        ctrl.addWidget(self.lbl_lan_info)

        row_cli = QHBoxLayout()
        self.txt_peer = QLineEdit()
        self.txt_peer.setPlaceholderText("Conectar ao Android: IP:PORTA PIN ou pestinha://sync?...")
        row_cli.addWidget(self.txt_peer, 1)
        btn_push = QPushButton("Enviar para Android")
        btn_push.clicked.connect(self._lan_push_to_peer)
        btn_pull = QPushButton("Puxar do Android")
        btn_pull.clicked.connect(self._lan_pull_from_peer)
        row_cli.addWidget(btn_push)
        row_cli.addWidget(btn_pull)
        ctrl.addLayout(row_cli)
        ll.addLayout(ctrl, 1)
        lay.addWidget(g_lan)

        g_bk = QGroupBox("Backup Unificado Completo v2 (.json)")
        bl = QHBoxLayout(g_bk)
        btn_exp = QPushButton("Exportar Backup Completo v2...")
        btn_exp.setProperty("primary", True)
        btn_exp.clicked.connect(self._export_unified)
        btn_imp = QPushButton("Restaurar Backup (v2 ou v1 legado)...")
        btn_imp.clicked.connect(self._import_unified)
        bl.addWidget(btn_exp)
        bl.addWidget(btn_imp)
        lay.addWidget(g_bk)
        return w

    def _stop_lan_server(self):
        if self._lan_server is not None:
            self._lan_server.stop()
            self._lan_server = None

    def _set_lan_status(self, msg: str):
        self.lbl_lan_info.setText(msg)

    def _start_lan_server(self, role: str):
        self._stop_lan_server()
        mode = self.cmb_lan_mode.currentData()
        self._lan_server = LanSyncServer(
            device_name="Pestinha+ PC",
            mode=mode,
            role=role,
            on_receive=lambda bundle, m: self.lan_received.emit(bundle, m),
            bundle_provider=lambda: self.app.build_unified_bundle(scope="full"),
            timeout_seconds=300,
        )
        info = self._lan_server.start()
        self.qr_widget.set_text(info["uri"])
        acao = "Aguardando Android buscar o pet" if role == "send" else "Aguardando Android enviar o pet"
        self.lbl_lan_info.setText(
            f"{acao} ({mode})\nEndereço: {info['host']}:{info['port']}   |   PIN: {info['pin']}\nURI: {info['uri']}"
        )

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


    def refresh_all(self):
        prog = self.app.progression
        into, span, frac = prog.progress_in_level()
        self.lbl_header.setText(
            f"Pestinha+ • {self.app.nome}  |  Nível {prog.level} ({prog.xp} XP)  |  Emoção: {self.app.pet_state.emotion}"
        )
        c = self.app.care
        self.lbl_care.setText(
            f"Fome: {round(c.hunger * 100)}%   |   Saúde: {round((1 - c.illness) * 100)}%   |   Conforto térmico: {c.comfort_label()}"
        )
        self.lbl_water.setText(f"Água hoje: {self.app.routine.get('water_today', 0)} copos")

        self.list_tasks.clear()
        for t in self.app.routine.get("tasks", []):
            prefix = "✓ " if t.get("done") else "○ "
            self.list_tasks.addItem(prefix + str(t.get("title", "")))

        self._ap_dict = aparencia_para_dict(self.app.pet.aparencia)
        self.preview.set_aparencia(self.app.pet.aparencia)
        active_accs = set(self._ap_dict.get("acessorios", {}).keys())
        for aid, cb in self._acc_checks.items():
            unlocked = prog.is_accessory_unlocked(aid)
            label = ACCESSORY_LABELS.get(aid, aid)
            cb.setText(label if unlocked else f"🔒 {label} ({UNLOCKABLE_ACCESSORIES[aid]['requisito']})")
            cb.blockSignals(True)
            cb.setChecked(aid in active_accs)
            cb.blockSignals(False)

        self.list_custom.clear()
        for cid, cdef in list_custom_pets(self.app.paths.pets).items():
            from PySide6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(f"{cdef['nome']} ({cid})")
            item.setData(Qt.UserRole, cid)
            self.list_custom.addItem(item)

        self.lbl_xp.setText(
            f"Nível {prog.level} — {prog.xp} XP total ({into}/{span} XP para Nível {prog.level + 1}) • {len(prog.unlocked)}/16 conquistas"
        )
        self.bar_xp.setValue(int(round(frac * 100)))
        self.list_ach.clear()
        for row in prog.catalog_status():
            mark = "★ " if row["done"] else "☆ "
            self.list_ach.addItem(f"{mark}{row['titulo']} (+{row['xp']} XP) — {row['descricao']}")

        self.list_journal.clear()
        for entry in reversed(prog.journal[-30:]):
            self.list_journal.addItem(f"• {entry['title']} — {entry['detail']}")

    def closeEvent(self, event):
        self._pomo_timer.stop()
        self._stop_lan_server()
        super().closeEvent(event)
