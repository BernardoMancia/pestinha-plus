from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
)

from ... import config
from ...core.ai_chat import PetChatSession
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
        self.setWindowTitle(f"Pestinha+ v{config.APP_VERSAO} • Central de {app_ref.nome}")
        self.resize(880, 640)

        self._lan_server: LanSyncServer | None = None
        self._pomo_timer = QTimer(self)
        self._pomo_timer.timeout.connect(self._tick_pomodoro)
        self._audio_timer = QTimer(self)
        self._audio_timer.timeout.connect(self._on_audio_tick)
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
        self.btn_petos = QPushButton("Notebook PetOS")
        self.btn_petos.clicked.connect(lambda: self.app.open_pet_os("news"))
        hdr.addWidget(self.btn_petos)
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
            "news",
            "backpack",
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
        self.tabs.addTab(self._build_news_tab(), "Notícias PT-BR")
        self.tabs.addTab(self._build_backpack_shop_tab(), "Mochila & Loja")
        self.tabs.currentChanged.connect(self.refresh_tab)
        root.addWidget(self.tabs, 1)

        if 0 <= initial_tab < self.tabs.count():
            self.tabs.setCurrentIndex(initial_tab)

        self._apply_theme()
        self.refresh_all()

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
        coins = getattr(self.app, "shop", None).coins if hasattr(self.app, "shop") else 0
        self.lbl_header.setText(
            f"Pestinha+ • {self.app.nome}  |  Nível {prog.level} ({prog.xp} XP)  |  {coins} Pesticoins  |  Emoção: {self.app.pet_state.emotion}"
        )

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

    def done(self, result):
        self._cleanup_resources()
        super().done(result)

    def closeEvent(self, event):
        self._cleanup_resources()
        super().closeEvent(event)
