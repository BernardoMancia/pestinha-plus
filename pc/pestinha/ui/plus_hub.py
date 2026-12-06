from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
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
from .icons import vector_icon
from ..body.desenho_rosto import (
    ACESSORIOS,
    COR_PADRAO_ACESSORIO,
    PADRAO,
    aparencia_de,
    aparencia_para_dict,
    draw_face,
)
from ..core.ai_chat import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_URL,
    LOCAL_MODEL_PROFILES,
    PetChatSession,
    benchmark_local_model,
    discover_local_models,
)
from ..core.cognitive_brain import TRAIT_NAMES, TRICK_ACTIONS
from ..core.emotion import EYE_SHAPES
from ..plataforma.autostart import is_autostart_enabled
from ..plataforma.secret_store import DPAPI_PREFIX, protect_ai_config, unprotect_ai_config
from ..core.lan_sync import (
    LanSyncServer,
    encode_qr_matrix,
    parse_pairing_input,
    pull_bundle_from_peer,
    send_bundle_to_peer,
    sync_bundle_with_peer,
)
from ..core.pet_studio import (
    ALL_ACCESSORIES,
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
    "capa": "Capa de Super-Herói",
    "asas": "Asas Pixeladas",
    "bigode": "Bigode de Detetive",
    "cartola": "Cartola Mágica",
    "pirata": "Chapéu de Pirata",
    "jetpack": "Jetpack Voador 🚀",
}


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
        p.translate(self.width() / 2, self.height() / 2 + 8)
        p.scale(0.85, 0.85)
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


class PlusHubDialog(QDialog):

    chat_reply_ready = Signal(dict)
    lan_received = Signal(dict, str)
    lan_pulled = Signal(str)
    lan_status = Signal(str)
    local_models_found = Signal(dict)
    local_bench_done = Signal(dict)

    def __init__(self, app_ref, initial_tab: int = 0):
        super().__init__()
        self.app = app_ref
        self.setWindowTitle(f"Pestinha+ v{config.APP_VERSAO} • Central de {app_ref.nome}")
        self.resize(880, 640)

        self._lan_server: LanSyncServer | None = None
        self._pomo_remaining = 0
        self._pomo_running = False
        self._pomo_timer = QTimer(self)
        self._pomo_timer.timeout.connect(self._tick_pomodoro)
        self._audio_timer = QTimer(self)
        self._audio_timer.timeout.connect(self._refresh_audio_panel)
        self._audio_timer.start(250)
        self._audio_dev_keys: list[str] = []

        raw_ai = read_json(self.app.paths.ai_config, default={})
        if isinstance(raw_ai, dict):
            raw_key = str(raw_ai.get("gemini_api_key", "") or "").strip()
            if raw_key and not raw_key.startswith(DPAPI_PREFIX):
                try:
                    write_json(self.app.paths.ai_config, protect_ai_config(raw_ai))
                except Exception:
                    pass
        self.chat_session = PetChatSession(unprotect_ai_config(raw_ai))
        self.chat_reply_ready.connect(self._on_chat_reply)
        self.lan_received.connect(self._on_lan_bundle_received)
        self.lan_pulled.connect(self._on_lan_bundle_pulled)
        self.lan_status.connect(self._set_lan_status)
        self.local_models_found.connect(self._on_local_models_found)
        self.local_bench_done.connect(self._on_local_bench_done)

        root = QVBoxLayout(self)

        hdr = QHBoxLayout()
        self.lbl_header = QLabel()
        self.lbl_header.setFont(QFont("Segoe UI", 12, QFont.Bold))
        hdr.addWidget(self.lbl_header, 1)
        self.btn_theme = QPushButton("Alternar Tema")
        self.btn_theme.clicked.connect(self._toggle_theme)
        hdr.addWidget(self.btn_theme)
        root.addLayout(hdr)

        self.tabs = QTabWidget()
        self._tab_icon_keys = [
            "care",
            "appearance",
            "studio",
            "trophy",
            "chat",
            "portal",
            "fun",
            "brain",
            "lock",
        ]
        self.tabs.addTab(self._build_care_routine_tab(), "Cuidados & Rotina")
        self.tabs.addTab(self._build_visual_audio_tab(), "Visual & Som")
        self.tabs.addTab(self._build_studio_tab(), "Pet Studio")
        self.tabs.addTab(self._build_progression_tab(), "XP & Conquistas")
        self.tabs.addTab(self._build_chat_tab(), "Chat IA")
        self.tabs.addTab(self._build_teleport_backup_tab(), "Teletransporte & Backup")
        self.tabs.addTab(self._build_fun_comedy_tab(), "Diversão & Comédia")
        self.tabs.addTab(self._build_brain_v3_tab(), "Cérebro v4 & Evolução")
        self.tabs.addTab(self._build_system_lockscreen_tab(), "Sistema & Consciência")
        root.addWidget(self.tabs, 1)

        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)

        self._apply_theme()
        self.refresh_all()

    def _apply_theme(self):
        theme = self.app.plus_prefs.get("theme", "dark")
        self.setStyleSheet(LIGHT_QSS if theme == "light" else DARK_QSS)
        ic_col = "#1f8f3f" if theme == "light" else "#63e56f"
        self.setWindowIcon(vector_icon("hub", 24, ic_col))
        if hasattr(self, "btn_theme"):
            self.btn_theme.setIcon(vector_icon("theme", 18, ic_col))
        for idx, kind in enumerate(getattr(self, "_tab_icon_keys", [])):
            if idx < self.tabs.count():
                self.tabs.setTabIcon(idx, vector_icon(kind, 18, ic_col))
        for attr, kind in getattr(self, "_icon_buttons", []):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.setIcon(vector_icon(kind, 16, ic_col))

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
        self.preview = PetPreviewWidget(
            self.app.pet.aparencia,
            pet_id=self.app.pet_id,
            hd_art=self.app.pet.hd_art_enabled,
            art_dir=self.app.paths.art,
        )
        left.addWidget(self.preview, alignment=Qt.AlignCenter)

        self.chk_hd_art = QCheckBox("Arte HD detalhada com olhos animados")
        self.chk_hd_art.setChecked(bool(self.app.pet.hd_art_enabled))
        self.chk_hd_art.toggled.connect(self._on_hd_art_toggle)
        left.addWidget(self.chk_hd_art)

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

        g_mob = QGroupBox("Mobilidade & Jetpack Voador")
        mbl = QVBoxLayout(g_mob)
        mob_row = QHBoxLayout()
        mob_row.addWidget(QLabel("Ritmo:"))
        self.cmb_mobility = QComboBox()
        for mk, ml in (("calmo", "Calmo"), ("ativo", "Ativo (Recomendado)"), ("hiperativo", "Hiperativo")):
            self.cmb_mobility.addItem(ml, mk)
        idx_m = self.cmb_mobility.findData(self.app.behavior.mobility_mode)
        if idx_m >= 0:
            self.cmb_mobility.setCurrentIndex(idx_m)
        self.cmb_mobility.currentIndexChanged.connect(self._on_mobility_changed)
        mob_row.addWidget(self.cmb_mobility, 1)
        mbl.addLayout(mob_row)

        self.bar_jetpack_fuel = QProgressBar()
        self.bar_jetpack_fuel.setRange(0, 100)
        self.bar_jetpack_fuel.setFormat("Combustível Jetpack: %p%")
        mbl.addWidget(self.bar_jetpack_fuel)

        jp_row = QHBoxLayout()
        self.btn_jetpack_toggle = QPushButton("Equipar Jetpack")
        self.btn_jetpack_toggle.clicked.connect(self._on_jetpack_toggle)
        btn_jetpack_fly = QPushButton("Decolar Agora! 🚀")
        btn_jetpack_fly.setProperty("primary", True)
        btn_jetpack_fly.clicked.connect(self._on_jetpack_fly)
        jp_row.addWidget(self.btn_jetpack_toggle)
        jp_row.addWidget(btn_jetpack_fly)
        mbl.addLayout(jp_row)
        left.addWidget(g_mob)
        lay.addLayout(left)

        right_col = QVBoxLayout()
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
        right_col.addWidget(right, 1)

        g_ear = QGroupBox("Audição do Pet (Todas as Saídas de Áudio do PC)")
        el = QVBoxLayout(g_ear)
        self.chk_listen_audio = QCheckBox("Ouvir áudio de todas as saídas do computador (sem gravar/microfone)")
        self.chk_listen_audio.setChecked(bool(self.app.perms.get("ouvir_audio", True)))
        self.chk_listen_audio.toggled.connect(self._on_listen_audio_toggle)
        el.addWidget(self.chk_listen_audio)

        self.chk_audio_dance = QCheckBox("Balançar e soltar notas musicais no ritmo do áudio")
        self.chk_audio_dance.setChecked(bool(self.app.plus_prefs.get("audio_dance_react", True)))
        self.chk_audio_dance.toggled.connect(self._on_audio_dance_toggle)
        el.addWidget(self.chk_audio_dance)

        self.chk_audio_all = QCheckBox("Monitorar TODAS as saídas ativas automaticamente (recomendado)")
        self.chk_audio_all.setChecked(self.app.audio_analyzer.enabled_ids is None)
        self.chk_audio_all.toggled.connect(self._on_audio_all_toggle)
        el.addWidget(self.chk_audio_all)

        sens_row = QHBoxLayout()
        self.lbl_audio_sens = QLabel(f"Sensibilidade: {int(round(self.app.audio_analyzer.sensitivity * 100))}%")
        sens_row.addWidget(self.lbl_audio_sens)
        self.slider_audio_sens = QSlider(Qt.Horizontal)
        self.slider_audio_sens.setRange(25, 250)
        self.slider_audio_sens.setValue(int(round(self.app.audio_analyzer.sensitivity * 100)))
        self.slider_audio_sens.valueChanged.connect(self._on_audio_sens_change)
        sens_row.addWidget(self.slider_audio_sens, 1)
        el.addLayout(sens_row)

        self.bar_audio_level = QProgressBar()
        self.bar_audio_level.setRange(0, 100)
        self.bar_audio_level.setFormat("Áudio ouvido: %p%")
        el.addWidget(self.bar_audio_level)

        self.lbl_audio_live = QLabel("Aguardando leitura das saídas de áudio...")
        self.lbl_audio_live.setWordWrap(True)
        el.addWidget(self.lbl_audio_live)

        self.list_audio_outputs = QListWidget()
        self.list_audio_outputs.setMaximumHeight(125)
        self.list_audio_outputs.itemChanged.connect(self._on_audio_output_item_changed)
        el.addWidget(self.list_audio_outputs)

        self.lbl_media_live = QLabel("Mídia identificada: aguardando música, YouTube ou áudio...")
        self.lbl_media_live.setWordWrap(True)
        el.addWidget(self.lbl_media_live)

        aud_btns = QHBoxLayout()
        btn_rescan_aud = QPushButton("Reescanear saídas")
        btn_rescan_aud.clicked.connect(self._on_rescan_audio)
        aud_btns.addWidget(btn_rescan_aud)
        btn_comment_media = QPushButton("Comentar mídia agora")
        btn_comment_media.clicked.connect(self._on_comment_media_now)
        aud_btns.addWidget(btn_comment_media)
        el.addLayout(aud_btns)

        right_col.addWidget(g_ear, 1)
        lay.addLayout(right_col, 1)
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

    def _on_hd_art_toggle(self, on: bool):
        self.app.set_hd_art(bool(on))
        self.preview.set_aparencia(self.app.pet.aparencia, pet_id=self.app.pet_id, hd_art=bool(on))

    def _on_comment_media_now(self):
        self._media_override_until = time.monotonic() + 6.0
        res = self.app.comment_current_media(force=True)
        if res and res.get("comment"):
            self.lbl_media_live.setText(f"Comentário: {res['comment']}")
        else:
            self.lbl_media_live.setText("Nenhuma música, YouTube ou áudio de mensagem ativo detectado agora.")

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

    def _on_mobility_changed(self, idx: int):
        mode = self.cmb_mobility.itemData(idx)
        if mode:
            self.app.set_mobility_mode(str(mode))

    def _on_jetpack_toggle(self):
        self.app.toggle_jetpack()
        self.refresh_all()

    def _on_jetpack_fly(self):
        self.app.trigger_jetpack_flight(auto_equip=True)
        self.refresh_all()

    def _on_listen_audio_toggle(self, on: bool):
        self.app.apply_perms({**self.app.perms, "ouvir_audio": bool(on)})
        self._refresh_audio_panel()

    def _on_audio_dance_toggle(self, on: bool):
        self.app.set_audio_prefs(dance_react=bool(on))

    def _on_audio_sens_change(self, val: int):
        self.lbl_audio_sens.setText(f"Sensibilidade: {val}%")
        self.app.set_audio_prefs(sensitivity=val / 100.0)

    def _on_audio_all_toggle(self, all_on: bool):
        if all_on:
            self.app.set_audio_prefs(selected_ids=None)
        else:
            st = self.app.audio_state()
            ids = [d["id"] for d in st.get("devices", []) if d.get("id")]
            self.app.set_audio_prefs(selected_ids=ids if ids else None)
        self._refresh_audio_panel()

    def _on_audio_output_item_changed(self, _item):
        if not hasattr(self, "list_audio_outputs"):
            return
        ids = []
        total = self.list_audio_outputs.count()
        for idx in range(total):
            it = self.list_audio_outputs.item(idx)
            if it.checkState() == Qt.Checked:
                did = it.data(Qt.UserRole)
                if did:
                    ids.append(str(did))
        if ids and len(ids) < total:
            self.chk_audio_all.blockSignals(True)
            self.chk_audio_all.setChecked(False)
            self.chk_audio_all.blockSignals(False)
            self.app.set_audio_prefs(selected_ids=ids)
        else:
            self.chk_audio_all.blockSignals(True)
            self.chk_audio_all.setChecked(True)
            self.chk_audio_all.blockSignals(False)
            self.app.set_audio_prefs(selected_ids=None)

    def _on_rescan_audio(self):
        self.app.refresh_audio_outputs()
        self._refresh_audio_panel()

    def _refresh_audio_panel(self):
        if not hasattr(self, "bar_audio_level"):
            return
        st = self.app.audio_state()
        lvl = int(round(st.get("level", 0.0) * 100))
        self.bar_audio_level.setValue(max(0, min(100, lvl)))
        devs = st.get("devices") or []
        on = bool(self.app.perms.get("ouvir_audio", True))
        self.chk_listen_audio.blockSignals(True)
        self.chk_listen_audio.setChecked(on)
        self.chk_listen_audio.blockSignals(False)
        if not on:
            self.lbl_audio_live.setText("Audição desligada. Marque acima para ouvir todas as saídas do PC.")
        elif not devs:
            self.lbl_audio_live.setText("Nenhuma saída de áudio ativa detectada no momento.")
        else:
            src = st.get("active_device") or "silêncio"
            bpm = st.get("bpm", 0.0)
            bpm_txt = f" · ~{int(round(bpm))} BPM" if bpm >= 45 else ""
            groove = int(round(st.get("groove", 0.0) * 100))
            self.lbl_audio_live.setText(
                f"{len(devs)} saídas monitoradas ({st.get('active_count', 0)} tocando) · "
                f"Fonte: {src} · Ritmo: {groove}%{bpm_txt}"
            )
        keys = [d["id"] for d in devs]
        from PySide6.QtWidgets import QListWidgetItem
        self.list_audio_outputs.blockSignals(True)
        if keys != self._audio_dev_keys:
            self._audio_dev_keys = keys
            self.list_audio_outputs.clear()
            for d in devs:
                star = "★ " if d.get("is_default") else ""
                pct = int(round(d.get("level", 0.0) * 100))
                it = QListWidgetItem(f"{star}{d['name']} — {pct}%")
                it.setData(Qt.UserRole, d["id"])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if d.get("selected", True) else Qt.Unchecked)
                self.list_audio_outputs.addItem(it)
        else:
            for idx, d in enumerate(devs):
                it = self.list_audio_outputs.item(idx)
                if it is None:
                    continue
                star = "★ " if d.get("is_default") else ""
                pct = int(round(d.get("level", 0.0) * 100))
                tag = " ♫" if d.get("active") else ""
                it.setText(f"{star}{d['name']} — {pct}%{tag}")
                it.setCheckState(Qt.Checked if d.get("selected", True) else Qt.Unchecked)
        self.list_audio_outputs.blockSignals(False)
        if hasattr(self, "lbl_media_live") and time.monotonic() >= getattr(self, "_media_override_until", 0.0):
            ms = self.app.media_state()
            kind = ms.get("kind", "none")
            if kind == "music":
                title = ms.get("title") or "Música"
                artist = ms.get("artist") or ""
                pair = f"{title} — {artist}" if artist else title
                self.lbl_media_live.setText(f"🎵 Tocando música: {pair} ({ms.get('app', '')})")
            elif kind == "youtube_video":
                self.lbl_media_live.setText(f"▶ YouTube: {ms.get('title') or 'Vídeo em reprodução'}")
            elif kind == "whatsapp_audio":
                self.lbl_media_live.setText(f"💬 Áudio no WhatsApp ({int(ms.get('duration_s', 0))}s)")
            elif kind == "telegram_audio":
                self.lbl_media_live.setText(f"✈ Áudio no Telegram ({int(ms.get('duration_s', 0))}s)")
            elif kind == "voice_call":
                self.lbl_media_live.setText(f"🎧 Chamada de voz ({ms.get('app', '')})")
            else:
                self.lbl_media_live.setText("Mídia identificada: nenhuma música/vídeo/áudio de mensagem ativo agora.")
        if hasattr(self, "bar_jetpack_fuel"):
            self.bar_jetpack_fuel.setValue(int(round(self.app.jetpack.fuel * 100)))
            self.btn_jetpack_toggle.setText("Tirar Jetpack" if self.app.has_jetpack() else "Equipar Jetpack")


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
        for aid in ALL_ACCESSORIES:
            self.st_acc.addItem(ACCESSORY_LABELS.get(aid, aid), aid)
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
            save_custom_pet(self.app.paths.writable_pets, pid, defn)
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
        if delete_custom_pet(self.app.paths.writable_pets, pid):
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

        self.cmb_local_profile = QComboBox()
        self.cmb_local_profile.addItem("Selecionar perfil local leve recomendado...", "")
        for prof in LOCAL_MODEL_PROFILES:
            self.cmb_local_profile.addItem(prof["label"], prof["id"])
        self.cmb_local_profile.currentIndexChanged.connect(self._on_local_profile_selected)

        row_loc = QHBoxLayout()
        btn_discover = QPushButton("Detectar modelos locais")
        btn_discover.clicked.connect(self._discover_local_models)
        btn_bench = QPushButton("Testar latência (ms)")
        btn_bench.clicked.connect(self._benchmark_local_model)
        btn_save_ai = QPushButton("Salvar Configuração de IA")
        btn_save_ai.setProperty("primary", True)
        btn_save_ai.clicked.connect(self._save_ai_config)
        row_loc.addWidget(btn_discover)
        row_loc.addWidget(btn_bench)
        row_loc.addWidget(btn_save_ai)

        self.lbl_local_status = QLabel("Modelos locais leves (Ollama / LM Studio) são 100% opcionais; Offline funciona sem instalar nada.")
        self.lbl_local_status.setWordWrap(True)

        cf.addRow("Provedor:", self.cmb_ai_mode)
        cf.addRow("Gemini API Key:", self.txt_gemini_key)
        cf.addRow("Modelo Gemini:", self.txt_gemini_model)
        cf.addRow("Perfis locais leves:", self.cmb_local_profile)
        cf.addRow("URL Ollama/Local:", self.txt_ollama_url)
        cf.addRow("Modelo Local:", self.txt_ollama_model)
        cf.addRow(row_loc)
        cf.addRow(self.lbl_local_status)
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

    def _on_local_profile_selected(self, idx: int):
        mid = self.cmb_local_profile.itemData(idx)
        if not mid:
            return
        self.txt_ollama_model.setText(str(mid))
        idx_mode = self.cmb_ai_mode.findData("ollama")
        if idx_mode >= 0:
            self.cmb_ai_mode.setCurrentIndex(idx_mode)

    def _discover_local_models(self):
        url = self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL
        self.lbl_local_status.setText(f"Procurando modelos locais em {url}...")

        def _work():
            self.local_models_found.emit(discover_local_models(url))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_models_found(self, res: dict):
        if res.get("ok"):
            mods = res.get("models") or []
            if mods:
                self.txt_ollama_model.setText(mods[0])
                self.lbl_local_status.setText(
                    f"Conectado ({res['latency_ms']} ms) · {len(mods)} modelo(s): {', '.join(mods[:6])}"
                )
            else:
                self.lbl_local_status.setText(f"Servidor respondeu ({res['latency_ms']} ms), mas nenhum modelo está instalado ainda.")
        else:
            self.lbl_local_status.setText(f"Servidor local indisponível em {res.get('url', '')} ({res.get('error', '')}).")

    def _benchmark_local_model(self):
        cfg = {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }
        self.lbl_local_status.setText("Medindo latência do modelo...")

        def _work():
            self.local_bench_done.emit(benchmark_local_model(cfg))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_bench_done(self, res: dict):
        if res.get("ok"):
            self.lbl_local_status.setText(f"Benchmark OK: {res['latency_ms']} ms · Resposta: {res['reply']}")
        else:
            self.lbl_local_status.setText(f"Benchmark falhou: {res.get('error', '')}")

    def _save_ai_config(self):
        cfg = {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }
        self.chat_session.update_config(cfg)
        write_json(self.app.paths.ai_config, protect_ai_config(cfg))
        QMessageBox.information(self, "Chat IA", "Configuração salva com chave protegida localmente (DPAPI).")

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
        learned_facts = self.app.cognitive.extract_facts_from_text(msg)
        matched_trick = self.app.cognitive.match_trick(msg)
        include_mem = bool(self.app.perms.get("enviar_memorias_nuvem", False))
        cog_snap = self.app.cognitive

        def worker():
            try:
                res = self.chat_session.send(
                    pet_id,
                    pet_name,
                    msg,
                    state=state,
                    description=desc,
                    custom_phrases=phrases,
                    cognitive=cog_snap,
                    include_memories=include_mem,
                    mutate_cognitive=False,
                )
                if matched_trick is not None and not res.get("triggered_action"):
                    res["triggered_action"] = matched_trick["action"]
                if res.get("provider") == "offline":
                    if learned_facts:
                        k, v = learned_facts[0]
                        if k == "apelido":
                            res["reply"] = f"Prazer oficial, {v}! Gravei seu nome no meu hipocampo!"
                        else:
                            res["reply"] = f"Anotado no meu hipocampo: você curte '{v}'! Vou lembrar disso."
                    elif matched_trick is not None:
                        res["reply"] = matched_trick["response"]
            except Exception as exc:
                res = {
                    "reply": "Ops, tive um soluço nas sinapses agora. Tenta mandar de novo!",
                    "provider": "offline",
                    "fallback_reason": str(exc),
                    "triggered_action": matched_trick["action"] if matched_trick else None,
                }
            self.chat_reply_ready.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_chat_reply(self, res: dict):
        self.btn_chat_send.setEnabled(True)
        tag = f" [{res.get('provider', 'offline')}]"
        self.txt_chat_log.appendPlainText(f"{self.app.nome}{tag}: {res.get('reply', '')}")
        if res.get("fallback_reason"):
            self.txt_chat_log.appendPlainText(f"  ↳ {res['fallback_reason']}")
        if res.get("triggered_action"):
            self.app.execute_trick_action(res["triggered_action"])
        self.app.cognitive.observe_interaction("chat", reward=0.3)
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

    def _build_fun_comedy_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_com = QGroupBox("Motor de Comédia & Shows ao Vivo")
        cl = QVBoxLayout(g_com)
        self.lbl_comedy_out = QLabel("Toque em Piada, Horóscopo, Conselho ou Roleta da Zueira!")
        self.lbl_comedy_out.setWordWrap(True)
        cl.addWidget(self.lbl_comedy_out)
        r1 = QHBoxLayout()
        for label, fn in [
            ("Piada do Pet", self._on_joke),
            ("👍 Ri muito!", lambda: self._on_joke_vote(True)),
            ("👎 Sem graça", lambda: self._on_joke_vote(False)),
            ("Horóscopo Furado", self._on_horoscope),
            ("Conselho Absurdo", self._on_advice),
        ]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            r1.addWidget(b)
        cl.addLayout(r1)
        r2 = QHBoxLayout()
        btn_wheel = QPushButton("Girar Roleta da Zueira")
        btn_wheel.setProperty("primary", True)
        btn_wheel.clicked.connect(self._on_roulette)
        r2.addWidget(btn_wheel)
        for label, fn in [
            ("Show de Dança", self.app.trigger_dance),
            ("Modo Ninja", self.app.trigger_ninja),
            ("Drama de Novela", self.app.trigger_drama),
            ("Perseguir Cursor", self.app.trigger_cursor_chase),
        ]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            r2.addWidget(b)
        cl.addLayout(r2)
        lay.addWidget(g_com)

        g_games = QGroupBox("Mini-Games Rápidos & Transparentes")
        gl = QVBoxLayout(g_games)
        r_bug = QHBoxLayout()
        b_bug = QPushButton("Jogar Caça-Bugs Transparente na Tela")
        b_bug.setProperty("primary", True)
        b_bug.clicked.connect(self.app.open_bughunt)
        r_bug.addWidget(b_bug)
        b_sling = QPushButton("Jogar Estilingue Transparente HD")
        b_sling.clicked.connect(self.app.open_slingshot)
        r_bug.addWidget(b_sling)
        gl.addLayout(r_bug)

        self.lbl_jokenpo = QLabel("Jokenpô Trapaceiro: escolha sua jogada! (Fique de olho se o pet tentar roubar!)")
        self.lbl_jokenpo.setWordWrap(True)
        gl.addWidget(self.lbl_jokenpo)
        r_jk = QHBoxLayout()
        for mv in ("pedra", "papel", "tesoura"):
            b = QPushButton(mv.capitalize())
            b.clicked.connect(lambda _=False, m=mv: self._play_jokenpo(m))
            r_jk.addWidget(b)
        b_catch = QPushButton("Peguei no flagra!")
        b_catch.clicked.connect(self._catch_jokenpo_cheat)
        r_jk.addWidget(b_catch)
        gl.addLayout(r_jk)

        self.lbl_quiz = QLabel("Quiz & Reflexo: clique em 'Nova Pergunta' ou teste seu reflexo!")
        self.lbl_quiz.setWordWrap(True)
        gl.addWidget(self.lbl_quiz)
        r_qz_top = QHBoxLayout()
        b_qnext = QPushButton("Nova Pergunta do Quiz")
        b_qnext.clicked.connect(self._quiz_next)
        r_qz_top.addWidget(b_qnext)
        self.btn_reflex = QPushButton("Iniciar Desafio de Reflexo")
        self.btn_reflex.clicked.connect(self._reflex_click)
        r_qz_top.addWidget(self.btn_reflex)
        gl.addLayout(r_qz_top)
        self._quiz_btns: list[QPushButton] = []
        r_qopts = QHBoxLayout()
        for idx in range(4):
            b = QPushButton(f"Opção {idx + 1}")
            b.setEnabled(False)
            b.clicked.connect(lambda _=False, i=idx: self._quiz_answer(i))
            self._quiz_btns.append(b)
            r_qopts.addWidget(b)
        gl.addLayout(r_qopts)
        lay.addWidget(g_games)

        g_mis = QGroupBox("Missões Diárias Divertidas")
        ml = QVBoxLayout(g_mis)
        self.list_missions = QListWidget()
        self.list_missions.setMaximumHeight(110)
        ml.addWidget(self.list_missions)
        lay.addWidget(g_mis)

        self._reflex_armed = False
        scroll.setWidget(w)
        return scroll

    def _on_joke(self):
        res = self.app.trigger_joke()
        self.lbl_comedy_out.setText(f"[{res['estilo']}] {res['texto']}")
        self.refresh_all()

    def _on_joke_vote(self, liked: bool):
        self.app.give_joke_feedback(liked)
        self.lbl_comedy_out.setText(
            "Feedback registrado! Sinapses e Bandit UCB1 atualizados para o seu estilo de humor."
        )
        self.refresh_all()

    def _on_horoscope(self):
        self.lbl_comedy_out.setText(self.app.get_horoscope_text())

    def _on_advice(self):
        self.lbl_comedy_out.setText(self.app.get_advice_text())

    def _on_roulette(self):
        res = self.app.trigger_roulette()
        self.lbl_comedy_out.setText(f"ROLETA: {res['title']} — {res['message']}")
        self.refresh_all()

    def _play_jokenpo(self, move: str):
        res = self.app.jokenpo.play(move)
        self.app.record_plus_event("jokenpo", detail=f"Jokenpô ({res['outcome']})")
        self.app.cognitive.observe_interaction("jokenpo", reward=0.6 if res["outcome"] == "vitoria" else 0.2)
        if res["cheated"]:
            self.app.sound.play("cheat")
        elif res["outcome"] == "vitoria":
            self.app.sound.play("win")
        else:
            self.app.sound.play("poke")
        sc = res["score"]
        self.lbl_jokenpo.setText(
            f"Você: {res['player']} × Pet: {res['pet']} → {res['message']} "
            f"(Placar: {sc['wins']}V / {sc['losses']}D / {sc['draws']}E)"
        )
        self.refresh_all()

    def _catch_jokenpo_cheat(self):
        res = self.app.jokenpo.catch_cheat()
        if res["ok"]:
            self.app.record_plus_event("cheat_caught", detail="Pegou trapaça no Jokenpô")
            self.app.sound.play("achievement")
        self.lbl_jokenpo.setText(res["message"])
        self.refresh_all()

    def _quiz_next(self):
        q = self.app.quiz.next_question()
        self.lbl_quiz.setText(f"[{q['tag'].upper()}] {q['question']}")
        for idx, opt in enumerate(q["options"][:4]):
            self._quiz_btns[idx].setText(opt)
            self._quiz_btns[idx].setEnabled(True)

    def _quiz_answer(self, idx: int):
        res = self.app.quiz.answer(idx)
        for b in self._quiz_btns:
            b.setEnabled(False)
        if res.get("correct"):
            self.app.record_plus_event("quiz_ok", detail="Acertou Quiz")
            self.app.cognitive.observe_interaction("quiz", reward=0.8)
            self.app.sound.play("quiz_ok")
        self.lbl_quiz.setText(res["message"])
        self.refresh_all()

    def _reflex_click(self):
        if not self._reflex_armed:
            wait = self.app.quiz.arm_reflex()
            self._reflex_armed = True
            self.btn_reflex.setText("AGUARDE...")
            self.lbl_quiz.setText("Espere o botão ficar PRONTO e clique o mais rápido possível!")
            QTimer.singleShot(int(wait * 1000), self._reflex_ready)
        else:
            res = self.app.quiz.tap_reflex()
            self._reflex_armed = False
            self.btn_reflex.setText("Iniciar Desafio de Reflexo")
            if res.get("ok"):
                self.app.record_plus_event("reflex_ok", detail=f"Reflexo {res['ms']}ms")
                self.app.sound.play("quiz_ok")
            self.lbl_quiz.setText(res["message"])
            self.refresh_all()

    def _reflex_ready(self):
        if self._reflex_armed:
            self.btn_reflex.setText("CLIQUE AGORA! (VERDE)")

    def _build_brain_v3_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_info = QGroupBox("Super Cérebro Neural LIF v4 + Evolução Contínua Única")
        il = QVBoxLayout(g_info)
        self.lbl_brain_v3 = QLabel()
        self.lbl_brain_v3.setWordWrap(True)
        il.addWidget(self.lbl_brain_v3)
        self.lbl_routine_v3 = QLabel()
        self.lbl_routine_v3.setWordWrap(True)
        il.addWidget(self.lbl_routine_v3)
        row_evo = QHBoxLayout()
        b_cons = QPushButton("Consolidar Sono Agora")
        b_cons.clicked.connect(self._consolidate_now)
        row_evo.addWidget(b_cons)
        b_evo = QPushButton("Evoluir & Salvar Agora")
        b_evo.setProperty("primary", True)
        b_evo.clicked.connect(self._evolve_now)
        row_evo.addWidget(b_evo)
        il.addLayout(row_evo)
        lay.addWidget(g_info)

        g_mem = QGroupBox("Personalidade Única: Músicas Favoritas, Gírias & Memórias de Vida")
        ml_mem = QVBoxLayout(g_mem)
        self.lbl_fav_tracks = QLabel()
        self.lbl_fav_tracks.setWordWrap(True)
        ml_mem.addWidget(self.lbl_fav_tracks)
        self.lbl_slang = QLabel()
        self.lbl_slang.setWordWrap(True)
        ml_mem.addWidget(self.lbl_slang)
        self.list_life_memories = QListWidget()
        self.list_life_memories.setMaximumHeight(110)
        ml_mem.addWidget(self.list_life_memories)
        lay.addWidget(g_mem)

        g_tr = QGroupBox("6 Traços Evolutivos de Personalidade")
        tl = QFormLayout(g_tr)
        self._trait_bars: dict[str, QProgressBar] = {}
        for tname in TRAIT_NAMES:
            bar = QProgressBar()
            bar.setRange(0, 100)
            self._trait_bars[tname] = bar
            tl.addRow(tname.capitalize() + ":", bar)
        lay.addWidget(g_tr)

        g_tk = QGroupBox("Truques & Comandos Ensináveis")
        tkl = QVBoxLayout(g_tk)
        row_t = QHBoxLayout()
        self.txt_trick_trigger = QLineEdit()
        self.txt_trick_trigger.setPlaceholderText("Gatilho (ex: pirueta, cafe)")
        self.cmb_trick_action = QComboBox()
        for act in TRICK_ACTIONS:
            self.cmb_trick_action.addItem(act, act)
        self.txt_trick_resp = QLineEdit()
        self.txt_trick_resp.setPlaceholderText("Fala do pet ao executar...")
        b_teach = QPushButton("Ensinar")
        b_teach.clicked.connect(self._teach_trick)
        row_t.addWidget(self.txt_trick_trigger, 1)
        row_t.addWidget(self.cmb_trick_action)
        row_t.addWidget(self.txt_trick_resp, 2)
        row_t.addWidget(b_teach)
        tkl.addLayout(row_t)
        self.list_tricks = QListWidget()
        self.list_tricks.setMaximumHeight(110)
        tkl.addWidget(self.list_tricks)
        row_tb = QHBoxLayout()
        b_test_t = QPushButton("Executar Truque Selecionado")
        b_test_t.clicked.connect(self._run_selected_trick)
        b_del_t = QPushButton("Remover Truque")
        b_del_t.clicked.connect(self._delete_selected_trick)
        row_tb.addWidget(b_test_t)
        row_tb.addWidget(b_del_t)
        tkl.addLayout(row_tb)
        lay.addWidget(g_tk)

        g_f = QGroupBox("Memória de Fatos do Dono (usados no Chat e nas Piadas)")
        fl = QVBoxLayout(g_f)
        row_f = QHBoxLayout()
        self.txt_fact_key = QLineEdit()
        self.txt_fact_key.setPlaceholderText("Chave (ex: apelido, hobby)")
        self.txt_fact_val = QLineEdit()
        self.txt_fact_val.setPlaceholderText("Valor (ex: Bernardo, café)")
        b_fact = QPushButton("Memorizar")
        b_fact.clicked.connect(self._save_fact)
        row_f.addWidget(self.txt_fact_key, 1)
        row_f.addWidget(self.txt_fact_val, 2)
        row_f.addWidget(b_fact)
        fl.addLayout(row_f)
        self.lbl_facts = QLabel()
        self.lbl_facts.setWordWrap(True)
        fl.addWidget(self.lbl_facts)
        lay.addWidget(g_f)

        scroll.setWidget(w)
        return scroll

    def _consolidate_now(self):
        res = self.app.consolidate_brain_now()
        QMessageBox.information(
            self,
            "Consolidação Sináptica",
            f"Sono #{res['consolidations']} concluído!\nQI atual: {res['iq']} ({res['stage']}).",
        )
        self.refresh_all()

    def _evolve_now(self):
        res = self.app.periodic_evolve()
        if res:
            QMessageBox.information(
                self,
                "Evolução Neural v4",
                f"Ciclo #{res['evolution_cycles']} concluído e salvo com backup!\n"
                f"QI: {res['iq']} ({res['stage']}) · DNA: {res['dna']}",
            )
        self.refresh_all()

    def _teach_trick(self):
        ok, msg = self.app.cognitive.teach_trick(
            self.txt_trick_trigger.text(),
            self.cmb_trick_action.currentData(),
            self.txt_trick_resp.text(),
        )
        if not ok:
            QMessageBox.warning(self, "Ensinar Truque", msg)
            return
        self.app.record_plus_event("trick", detail=f"Ensinou truque '{msg}'")
        self.txt_trick_trigger.clear()
        self.txt_trick_resp.clear()
        self.refresh_all()

    def _run_selected_trick(self):
        item = self.list_tricks.currentItem()
        if not item:
            return
        key = item.data(Qt.UserRole)
        info = self.app.cognitive.tricks.get(key)
        if info:
            self.app.execute_trick_action(info["action"], info["response"])
            self.refresh_all()

    def _delete_selected_trick(self):
        item = self.list_tricks.currentItem()
        if not item:
            return
        self.app.cognitive.remove_trick(item.data(Qt.UserRole))
        self.refresh_all()

    def _save_fact(self):
        if self.app.cognitive.remember_fact(self.txt_fact_key.text(), self.txt_fact_val.text()):
            self.txt_fact_key.clear()
            self.txt_fact_val.clear()
            self.refresh_all()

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
        self.refresh_all()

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
        self.refresh_all()

    def _send_pet_screen(self, idx: int, instant: bool):
        if idx < 0:
            self.app.cycle_screen(instant=instant)
        else:
            self.app.send_to_screen(idx, instant=instant)
        self.refresh_all()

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
        self.preview.set_aparencia(
            self.app.pet.aparencia,
            pet_id=self.app.pet_id,
            hd_art=self.app.pet.hd_art_enabled,
        )
        if hasattr(self, "chk_hd_art"):
            self.chk_hd_art.blockSignals(True)
            self.chk_hd_art.setChecked(bool(self.app.pet.hd_art_enabled))
            self.chk_hd_art.blockSignals(False)
        active_accs = set(self._ap_dict.get("acessorios", {}).keys())
        for aid, cb in self._acc_checks.items():
            unlocked = prog.is_accessory_unlocked(aid)
            label = ACCESSORY_LABELS.get(aid, aid)
            cb.setText(label if unlocked else f"🔒 {label} ({UNLOCKABLE_ACCESSORIES[aid]['requisito']})")
            cb.blockSignals(True)
            cb.setChecked(aid in active_accs)
            cb.blockSignals(False)

        self.list_custom.clear()
        for cid, cdef in list_custom_pets(self.app.paths.writable_pets).items():
            from PySide6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(f"{cdef['nome']} ({cid})")
            item.setData(Qt.UserRole, cid)
            self.list_custom.addItem(item)

        self.lbl_xp.setText(
            f"Nível {prog.level} — {prog.xp} XP total ({into}/{span} XP para Nível {prog.level + 1}) • {len(prog.unlocked)}/{len(prog.catalog_status())} conquistas"
        )
        self.bar_xp.setValue(int(round(frac * 100)))
        self.list_ach.clear()
        for row in prog.catalog_status():
            mark = "★ " if row["done"] else "☆ "
            self.list_ach.addItem(f"{mark}{row['titulo']} (+{row['xp']} XP) — {row['descricao']}")

        self.list_journal.clear()
        for entry in reversed(prog.journal[-30:]):
            self.list_journal.addItem(f"• {entry['title']} — {entry['detail']}")

        if hasattr(self, "list_missions"):
            self.list_missions.clear()
            for m in prog.ensure_daily_missions():
                st = "✓" if m["done"] else f"{m['progress']}/{m['target']}"
                self.list_missions.addItem(f"[{st}] {m['titulo']} (+{m['xp']} XP) — {m['descricao']}")

        if hasattr(self, "lbl_brain_v3"):
            cs = self.app.cognitive.summary(self.app.brain)
            bs = cs.get("brain_stats", {})
            n_fmt = f"{bs.get('neurons', 1340):,}".replace(",", ".")
            s_fmt = f"{bs.get('synapses', 0):,}".replace(",", ".")
            mc = cs.get("media_counts", {})
            self.lbl_brain_v3.setText(
                f"QI: {cs['iq']} ({cs['stage']}) · DNA: {cs.get('dna', '')} · Traço: {cs['dominant_trait']} · Hábito: {cs.get('dominant_habit', '')}\n"
                f"Rede Neural LIF v4: {n_fmt} neurônios · {s_fmt} sinapses · {bs.get('plastic_pathways', 358)} vias plásticas · "
                f"Dopamina {bs.get('dopamine_hz', 0):.1f} Hz · Hipocampo {bs.get('hippo_hz', 0):.1f} Hz"
            )
            self.lbl_routine_v3.setText(
                f"Rotina: {cs['routine_summary']} · Ciclos de evolução: {cs.get('evolution_cycles', 0)} · "
                f"Idade: {cs.get('age_minutes', 0):.0f} min · Sono: {cs['sleep_consolidations']} · "
                f"Mídias: {mc.get('music', 0)} músicas / {mc.get('videos', 0)} vídeos / {mc.get('whatsapp', 0)} WA / {mc.get('telegram', 0)} TG"
            )
            if hasattr(self, "lbl_fav_tracks"):
                favs = cs.get("favorite_tracks") or []
                if favs:
                    ftxt = " · ".join(
                        f"{r['title']}" + (f" ({r['artist']})" if r.get("artist") else "") + f" [{r['plays']}x]"
                        for r in favs[:4]
                    )
                    self.lbl_fav_tracks.setText(f"🎵 Músicas favoritas juntas: {ftxt}")
                else:
                    self.lbl_fav_tracks.setText("🎵 Músicas favoritas: ainda conhecendo sua playlist.")
            if hasattr(self, "lbl_slang"):
                slang = cs.get("learned_slang") or []
                self.lbl_slang.setText(
                    f"🗣 Vocabulário/gírias aprendidas: {', '.join(slang)}"
                    if slang
                    else "🗣 Vocabulário aprendido: converse no Chat para o pet absorver seu jeito de falar."
                )
            if hasattr(self, "list_life_memories"):
                self.list_life_memories.clear()
                for m in reversed(cs.get("life_memories") or []):
                    self.list_life_memories.addItem(f"[{m.get('kind', 'evento')}] {m.get('text', '')}")
            for tname, bar in self._trait_bars.items():
                bar.setValue(int(round(cs["traits"].get(tname, 50.0))))
            self.list_tricks.clear()
            from PySide6.QtWidgets import QListWidgetItem
            for key, info in cs["tricks"].items():
                it = QListWidgetItem(f"'{key}' → [{info['action']}] {info['response']} (usos: {info['uses']})")
                it.setData(Qt.UserRole, key)
                self.list_tricks.addItem(it)
            facts = cs.get("owner_facts") or {}
            self.lbl_facts.setText(
                " • ".join(f"{k}: {v}" for k, v in facts.items()) if facts else "Nenhum fato salvo ainda (diga 'meu nome é ...' no Chat ou adicione acima)."
            )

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

        if hasattr(self, "cmb_mobility"):
            idx_m = self.cmb_mobility.findData(self.app.behavior.mobility_mode)
            if idx_m >= 0:
                self.cmb_mobility.blockSignals(True)
                self.cmb_mobility.setCurrentIndex(idx_m)
                self.cmb_mobility.blockSignals(False)
        if hasattr(self, "bar_jetpack_fuel"):
            self.bar_jetpack_fuel.setValue(int(round(self.app.jetpack.fuel * 100)))
            self.btn_jetpack_toggle.setText("Tirar Jetpack" if self.app.has_jetpack() else "Equipar Jetpack")
        self._refresh_audio_panel()

    def _cleanup_resources(self):
        self._pomo_timer.stop()
        self._audio_timer.stop()
        self._stop_lan_server()

    def done(self, result):
        self._cleanup_resources()
        super().done(result)

    def closeEvent(self, event):
        self._cleanup_resources()
        super().closeEvent(event)
