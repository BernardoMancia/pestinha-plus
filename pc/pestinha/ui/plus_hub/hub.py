from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
)

from ... import config
from ...core.ai_chat import PetChatSession
from ...core.autonomy import AUTONOMY_LABELS, AUTONOMY_LEVELS, normalize_autonomy_level
from ...core.lan_sync import LanSyncServer
from ...plataforma.secret_store import DPAPI_PREFIX, protect_ai_config, unprotect_ai_config
from ...store import read_json, write_json
from ..icons import vector_icon
from .styles import DARK_QSS, LIGHT_QSS
from .tab_backpack_shop import BackpackShopTabMixin
from .tab_brain import BrainV3TabMixin
from .tab_care import CareRoutineTabMixin
from .tab_chat import ChatTabMixin
from .tab_fun import FunComedyTabMixin
from .tab_news import NewsTabMixin
from .tab_progression import ProgressionTabMixin
from .tab_studio import StudioTabMixin
from .tab_system import SystemLockscreenTabMixin
from .tab_teleport import TeleportBackupTabMixin
from .tab_visual import VisualAudioTabMixin


_NAV_GROUPS = (
    ("DIA A DIA", (
        (0, "Cuidados & Rotina", "care"),
        (4, "Chat IA", "chat"),
        (9, "Notícias PT-BR", "news"),
        (10, "Mochila & 14 Brinquedos", "backpack"),
    )),
    ("ESTILO & DIVERSÃO", (
        (1, "Visual, Voz & Música", "appearance"),
        (6, "Diversão & Memes", "fun"),
        (2, "Pet Studio", "studio"),
        (3, "XP & Conquistas", "trophy"),
    )),
    ("MENTE & SISTEMA", (
        (7, "Super Cérebro v7", "brain"),
        (8, "Sistema & Consciência", "lock"),
        (5, "Teletransporte & Sync", "portal"),
    )),
)


class PlusHubDialog(
    CareRoutineTabMixin,
    VisualAudioTabMixin,
    StudioTabMixin,
    ProgressionTabMixin,
    ChatTabMixin,
    TeleportBackupTabMixin,
    FunComedyTabMixin,
    BrainV3TabMixin,
    SystemLockscreenTabMixin,
    NewsTabMixin,
    BackpackShopTabMixin,
    QDialog,
):
    chat_reply_ready = Signal(dict)
    lan_received = Signal(dict, str)
    lan_pulled = Signal(str)
    lan_status = Signal(str)
    local_models_found = Signal(dict)
    local_bench_done = Signal(dict)

    def __init__(self, app_ref, initial_tab: int = 0):
        super().__init__()
        self.app = app_ref
        self.setWindowTitle(f"{config.APP_NOME}+ v{config.APP_VERSAO} • Central de {app_ref.nome}")
        self.resize(980, 680)

        self._lan_server: LanSyncServer | None = None
        self._pomo_timer = QTimer(self)
        self._pomo_timer.timeout.connect(self._tick_pomodoro)
        self._audio_timer = QTimer(self)
        self._audio_timer.timeout.connect(self._on_audio_tick)
        self._audio_dev_keys: list[str] = []
        self._syncing_nav = False
        self._syncing_hero = False
        self._tab_to_nav_row: dict[int, int] = {}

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
        root.setSpacing(10)

        hero_card = QFrame()
        hero_card.setObjectName("heroCard")
        hero_lay = QVBoxLayout(hero_card)
        hero_lay.setContentsMargins(12, 10, 12, 10)
        hero_lay.setSpacing(8)

        row_top = QHBoxLayout()
        self.lbl_header = QLabel()
        self.lbl_header.setFont(QFont("Segoe UI", 12, QFont.Bold))
        row_top.addWidget(self.lbl_header, 1)

        self.btn_rename_pet = QPushButton("Renomear Pet")
        self.btn_rename_pet.clicked.connect(self._on_rename_pet)
        row_top.addWidget(self.btn_rename_pet)

        self.btn_owner_name = QPushButton("Seu Nome")
        self.btn_owner_name.clicked.connect(self._on_edit_owner_name)
        row_top.addWidget(self.btn_owner_name)

        self.btn_petos = QPushButton("Notebook PetOS")
        self.btn_petos.clicked.connect(lambda: self.app.open_pet_os("news"))
        row_top.addWidget(self.btn_petos)

        self.btn_debug_emotion = QPushButton("Modo Debug")
        self.btn_debug_emotion.clicked.connect(lambda: self.app.open_emotion_debug())
        row_top.addWidget(self.btn_debug_emotion)

        self.btn_theme = QPushButton("Tema")
        self.btn_theme.clicked.connect(self._toggle_theme)
        row_top.addWidget(self.btn_theme)
        hero_lay.addLayout(row_top)

        row_quick = QHBoxLayout()
        self.lbl_identity = QLabel()
        row_quick.addWidget(self.lbl_identity, 1)

        row_quick.addWidget(QLabel("Autonomia:"))
        self.cmb_autonomy = QComboBox()
        for lvl in AUTONOMY_LEVELS:
            self.cmb_autonomy.addItem(AUTONOMY_LABELS[lvl], lvl)
        self.cmb_autonomy.currentIndexChanged.connect(self._on_autonomy_changed)
        row_quick.addWidget(self.cmb_autonomy)

        b_caress = QPushButton("Carinho")
        b_caress.clicked.connect(self._quick_caress)
        row_quick.addWidget(b_caress)

        b_snack = QPushButton("Petisco")
        b_snack.clicked.connect(self._quick_snack)
        row_quick.addWidget(b_snack)

        b_poll = QPushButton("Criar Enquete")
        b_poll.setProperty("primary", True)
        b_poll.clicked.connect(self._quick_poll)
        row_quick.addWidget(b_poll)
        hero_lay.addLayout(row_quick)

        root.addWidget(hero_card)

        body = QHBoxLayout()
        body.setSpacing(10)

        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(196)
        self.nav_list.setSpacing(2)
        for group_title, items in _NAV_GROUPS:
            hdr_item = QListWidgetItem(group_title)
            hdr_item.setFlags(Qt.NoItemFlags)
            hdr_item.setFont(QFont("Segoe UI", 8, QFont.Bold))
            self.nav_list.addItem(hdr_item)
            for tab_idx, label, icon_key in items:
                it = QListWidgetItem(label)
                it.setData(Qt.UserRole, tab_idx)
                it.setData(Qt.UserRole + 1, icon_key)
                self._tab_to_nav_row[tab_idx] = self.nav_list.count()
                self.nav_list.addItem(it)
        self.nav_list.currentRowChanged.connect(self._on_nav_row_changed)
        body.addWidget(self.nav_list)

        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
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
            "news",
            "backpack",
        ]
        self.tabs.addTab(self._build_care_routine_tab(), "Cuidados & Rotina")
        self.tabs.addTab(self._build_visual_audio_tab(), "Visual, Voz & Música")
        self.tabs.addTab(self._build_studio_tab(), "Pet Studio")
        self.tabs.addTab(self._build_progression_tab(), "XP & Conquistas")
        self.tabs.addTab(self._build_chat_tab(), "Chat IA")
        self.tabs.addTab(self._build_teleport_backup_tab(), "Teletransporte & Backup")
        self.tabs.addTab(self._build_fun_comedy_tab(), "Diversão & Memes")
        self.tabs.addTab(self._build_brain_v3_tab(), "Super Cérebro v7")
        self.tabs.addTab(self._build_system_lockscreen_tab(), "Sistema & Consciência")
        self.tabs.addTab(self._build_news_tab(), "Notícias PT-BR")
        self.tabs.addTab(self._build_backpack_shop_tab(), "Mochila & 14 Brinquedos")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        body.addWidget(self.tabs, 1)
        root.addLayout(body, 1)

        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)
        self._sync_nav_selection(self.tabs.currentIndex())

        self._apply_theme()
        self.refresh_all()

    def _on_nav_row_changed(self, row: int):
        if self._syncing_nav or row < 0:
            return
        it = self.nav_list.item(row)
        if it is None:
            return
        tab_idx = it.data(Qt.UserRole)
        if isinstance(tab_idx, int) and 0 <= tab_idx < self.tabs.count():
            self._syncing_nav = True
            try:
                self.tabs.setCurrentIndex(tab_idx)
            finally:
                self._syncing_nav = False

    def _sync_nav_selection(self, tab_idx: int):
        row = self._tab_to_nav_row.get(tab_idx)
        if row is None:
            return
        self._syncing_nav = True
        try:
            self.nav_list.setCurrentRow(row)
        finally:
            self._syncing_nav = False

    def _sync_audio_timer(self):
        if self.isVisible() and self.tabs.currentIndex() == 1:
            if not self._audio_timer.isActive():
                self._audio_timer.start(300)
        elif self._audio_timer.isActive():
            self._audio_timer.stop()

    def _on_tab_changed(self, index: int):
        self._sync_nav_selection(index)
        self.refresh_tab(index)
        self._sync_audio_timer()

    def _on_rename_pet(self):
        val, ok = QInputDialog.getText(
            self,
            "Renomear Pet",
            "Novo nome para o seu pet (deixe vazio para restaurar o nome padrão):",
            text=self.app.nome,
        )
        if not ok:
            return
        novo = self.app.rename_pet(val)
        self.refresh_header()
        QMessageBox.information(self, "Pet Renomeado", f"Agora o seu pet se chama {novo}!")

    def _on_edit_owner_name(self):
        cur = self.app.owner_name()
        val, ok = QInputDialog.getText(
            self,
            "Como o pet deve te chamar",
            "Digite seu nome ou apelido (deixe vazio para usar o nome detectado do computador):",
            text=cur,
        )
        if not ok:
            return
        self.app.set_owner_nickname(val)
        self.refresh_header()

    def _on_autonomy_changed(self):
        if self._syncing_hero:
            return
        lvl = str(self.cmb_autonomy.currentData() or "full")
        self.app.set_autonomy_level(lvl)

    def _quick_caress(self):
        self.app.menu_caress()
        self.refresh_header()

    def _quick_snack(self):
        ok, msg = self.app.inventory_ctl.request_take("treat", auto=False, announce=True)
        if not ok:
            self.app.perform_care("snack")
            self.app.say("Nhac! Lanchinho rápido!", icon="🍪", duration=3.5)
        self.refresh_header()

    def _quick_poll(self):
        self.app.show_interactive_card(kind="poll")

    def _on_audio_tick(self):
        if self.tabs.currentIndex() == 1:
            self._refresh_audio_panel()

    def _apply_theme(self):
        theme = self.app.plus_prefs.get("theme", "dark")
        self.setStyleSheet(LIGHT_QSS if theme == "light" else DARK_QSS)
        ic_col = "#1f8f3f" if theme == "light" else "#63e56f"
        self.setWindowIcon(vector_icon("hub", 24, ic_col))
        if hasattr(self, "btn_theme"):
            self.btn_theme.setIcon(vector_icon("theme", 18, ic_col))
        if hasattr(self, "btn_petos"):
            self.btn_petos.setIcon(vector_icon("work", 18, ic_col))
        for row in range(self.nav_list.count()):
            it = self.nav_list.item(row)
            kind = it.data(Qt.UserRole + 1)
            if isinstance(kind, str) and kind:
                it.setIcon(vector_icon(kind, 16, ic_col))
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

    def refresh_header(self):
        prog = self.app.progression
        iq = self.app.cognitive.iq_score() if hasattr(self.app, "cognitive") else 100
        energy_pct = int(round(self.app.drives.energy * 100)) if hasattr(self.app, "drives") else 100
        self.lbl_header.setText(
            f"{self.app.nome}  ·  Nível {prog.level} ({prog.xp} XP)  ·  QI {iq}/600  ·  "
            f"Humor: {self.app.pet_state.emotion}  ·  Energia: {energy_pct}%"
        )
        owner = self.app.owner_name() if hasattr(self.app, "owner_name") else ""
        self.lbl_identity.setText(
            f"Conversando com: {owner}" if owner else "Nome do usuário: não definido (clique em 'Seu Nome')"
        )
        lvl = normalize_autonomy_level(self.app.plus_prefs.get("autonomy_level", "full"))
        self._syncing_hero = True
        try:
            idx = self.cmb_autonomy.findData(lvl)
            if idx >= 0:
                self.cmb_autonomy.setCurrentIndex(idx)
        finally:
            self._syncing_hero = False

    def refresh_tab(self, index: int):
        self.refresh_header()
        if index == 0:
            self._refresh_care_tab()
        elif index == 1:
            self._refresh_visual_tab()
        elif index == 2:
            self._refresh_studio_tab()
        elif index == 3:
            self._refresh_progression_tab()
        elif index == 6:
            self._refresh_fun_tab()
        elif index == 7:
            self._refresh_brain_tab()
        elif index == 8:
            self._refresh_system_tab()
        elif index == 9:
            self._refresh_news_tab()
        elif index == 10:
            self._refresh_backpack_shop_tab()

    def refresh_all(self):
        self.refresh_header()
        self._refresh_care_tab()
        self._refresh_visual_tab()
        self._refresh_studio_tab()
        self._refresh_progression_tab()
        self._refresh_fun_tab()
        self._refresh_brain_tab()
        self._refresh_system_tab()
        self._refresh_news_tab()
        self._refresh_backpack_shop_tab()

    def _cleanup_resources(self):
        self._pomo_timer.stop()
        self._audio_timer.stop()
        self._stop_lan_server()

    def hideEvent(self, event):
        self._audio_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_audio_timer()

    def done(self, result):
        self._cleanup_resources()
        super().done(result)

    def closeEvent(self, event):
        self._cleanup_resources()
        super().closeEvent(event)
