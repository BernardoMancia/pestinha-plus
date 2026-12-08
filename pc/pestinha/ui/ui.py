from .. import plataforma

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QWidget,
    QVBoxLayout,
)

from .. import config
from ..sense import timeline
from ..core.emotion import EYE_SHAPES
from ..body.pet import draw_face
from .icons import vector_icon

STYLE = """
QDialog { background: #0c1f13; }
QScrollArea { background: #0c1f13; border: none; }
QWidget#conteudo, QWidget#qt_scrollarea_viewport { background: #0c1f13; }
QLabel { color: #b9f5c8; }
QLabel#title { color: #63e56f; font: bold 20px 'Consolas'; }
QLabel#hint { color: #6f9c7b; font-size: 11px; }
QGroupBox { color: #63e56f; font: bold 12px; border: 1px solid #24402c;
            border-radius: 8px; margin-top: 14px; padding: 10px 8px 6px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
QCheckBox { color: #dfffe6; font-size: 13px; spacing: 8px; }
QCheckBox:disabled { color: #4d6655; }
QComboBox { background: #17201a; color: #dfffe6; border: 1px solid #2c5236; padding: 3px 6px; }
QPushButton { background: #17201a; color: #dfffe6; border: 1px solid #2c5236;
              border-radius: 6px; padding: 7px 18px; font-size: 13px; }
QPushButton#start { background: #2c8a40; border-color: #63e56f; font-weight: bold; }
QPushButton:hover { border-color: #63e56f; }
"""


def face_icon(emotion="observando"):
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(64, 64)
    p.scale(0.95, 0.95)
    draw_face(p, EYE_SHAPES[emotion])
    p.end()
    return QIcon(pix)


class SettingsDialog(QDialog):

    changed = Signal(dict)
    wipe_all = Signal()
    history_wiped = Signal()

    def __init__(self, perms, paths, first_run=True):
        super().__init__()
        self.perms = dict(perms)
        self.paths = paths
        self.setWindowTitle(config.APP_NOME)
        self.setWindowIcon(face_icon())
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(460)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(500, min(760, int(screen.height() * 0.85)))
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(scroll.Shape.NoFrame)
        content = QWidget()
        content.setObjectName("conteudo")
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        self._outer = outer
        self.boxes = {}

        root = QVBoxLayout(content)
        root.setSpacing(8)
        title = QLabel(config.APP_NOME.upper())
        title.setObjectName("title")
        root.addWidget(title)
        if first_run:
            welcome = QLabel(
                f"Bem-vindo! Por padrão o {config.APP_NOME} roda 100% localmente, observa nome de programas ativos, "
                "nível de áudio e contexto visual local (bloqueando bancos, senhas e abas privadas). "
                "Recursos de IA externa (Chat/Visão) vêm desligados e só enviam dados se você ativar. "
                "Detalhes em PRIVACIDADE.md.\n"
                "Escolha abaixo o que ele pode fazer e clique em Começar. Tudo pode ser mudado depois.")
            welcome.setObjectName("hint")
            welcome.setWordWrap(True)
            root.addWidget(welcome)
        hint = QLabel("Escolha o que o pet pode fazer nesta sessão. Fica salvo para a próxima.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        top = QGroupBox(config.APP_NOME)
        top_layout = QVBoxLayout(top)
        self.active_box = QCheckBox(f"{config.APP_NOME} ligado")
        self.active_box.setChecked(perms["ativo"])
        self.active_box.toggled.connect(lambda on: self._set("ativo", on))
        top_layout.addWidget(self.active_box)
        if not perms["ativo"]:
            warn = QLabel(f"O pânico desligou o {config.APP_NOME} na última vez. Marque acima para religar.")
            warn.setObjectName("hint")
            warn.setWordWrap(True)
            top_layout.addWidget(warn)

        pet_row = QHBoxLayout()
        pet_row.addWidget(QLabel("Personagem:"))
        self.pet_combo = QComboBox()
        for pet_id in config.list_pets(self.paths):
            self.pet_combo.addItem(config.load_pet(self.paths, pet_id)["nome"], pet_id)
        atual = config.escolher_pet(self.paths, perms["pet"])
        self.pet_combo.setCurrentIndex(max(0, self.pet_combo.findData(atual)))
        self.pet_combo.currentIndexChanged.connect(self._trocar_pet)
        pet_row.addWidget(self.pet_combo, 1)
        top_layout.addLayout(pet_row)
        self.pet_aviso = QLabel("Vale na próxima vez que abrir. Cada personagem tem a própria memória.")
        self.pet_aviso.setObjectName("hint")
        self.pet_aviso.setWordWrap(True)
        self.pet_aviso.setVisible(not first_run)
        top_layout.addWidget(self.pet_aviso)
        root.addWidget(top)

        for group_title, items in config.PERMISSION_GROUPS:
            group = QGroupBox(group_title)
            layout = QVBoxLayout(group)
            for key, label, description in items:
                box = QCheckBox(label)
                box.setChecked(bool(perms[key]))
                box.setToolTip(description)
                box.toggled.connect(lambda on, k=key: self._set(k, on))
                self.boxes[key] = box
                layout.addWidget(box)
                desc = QLabel(description)
                desc.setObjectName("hint")
                desc.setWordWrap(True)
                desc.setContentsMargins(26, 0, 0, 4)
                layout.addWidget(desc)
            if group_title == "Travessuras":
                self.resumo = self._asset_summary()
                layout.addWidget(self.resumo)
            if group_title == "Rotina":
                row = QHBoxLayout()
                self.history_label = QLabel()
                self.history_label.setObjectName("hint")
                row.addWidget(self.history_label, 1)
                wipe = QPushButton("Apagar histórico")
                wipe.clicked.connect(self._wipe_history)
                row.addWidget(wipe)
                layout.addLayout(row)
                everything = QPushButton(f"Apagar todos os dados do {config.APP_NOME}")
                everything.clicked.connect(self._wipe_everything)
                layout.addWidget(everything)
                self._update_history_label()
            root.addWidget(group)

        panic = QLabel(f"Pânico (desliga tudo e fica desligado): {config.PANIC_HOTKEY_TEXT}")
        panic.setObjectName("hint")
        root.addWidget(panic)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        if first_run:
            leave = QPushButton("Sair")
            leave.clicked.connect(self.reject)
            buttons.addWidget(leave)
            go = QPushButton("Começar")
            go.setObjectName("start")
            go.clicked.connect(self.accept)
        else:
            go = QPushButton("Fechar")
            go.setObjectName("start")
            go.clicked.connect(self.accept)
        buttons.addWidget(go)
        self._outer.addLayout(buttons)

        self._sync_enabled()

    def _asset_summary(self):
        label = QLabel()
        label.setWordWrap(True)
        label.setObjectName("hint")
        self.resumo = label
        self._atualizar_resumo()
        return label

    def _atualizar_resumo(self):
        if not hasattr(self, "resumo"):
            return
        pet = config.escolher_pet(self.paths, self.perms["pet"])
        conteudo = self.paths.conteudo(pet)
        memes = sum(len(config.list_images(conteudo.memes / e)) for e in config.EMOTIONS)
        trabalho = len(config.list_images(conteudo.memes_trabalho))
        photos = len(config.list_images(conteudo.fotos))
        notes = config.Notes(conteudo.notes)
        notes._reload()
        tristes = config.Notes(conteudo.notes_sad)
        tristes._reload()
        nome = config.load_pet(self.paths, pet)["nome"]
        self.resumo.setText(f"Conteúdo de {nome}: {memes} memes de emoção, {trabalho} de trabalho, {photos} fotos, "
                            f"{len(notes.lines)} recadinhos e {len(tristes.lines)} bilhetes tristes.")

    def _update_history_label(self):
        minutes = timeline.count_rows(self.paths.timeline)
        self.history_label.setText(f"Histórico: {minutes} minutos ({minutes / 60:.1f} h) gravados.")

    def _wipe_history(self):
        answer = QMessageBox.question(
            self, "Apagar histórico",
            "Apagar todo o histórico da sua rotina (memory/timeline.csv)? Não dá para desfazer.",
        )
        if answer == QMessageBox.Yes:
            try:
                self.paths.timeline.unlink(missing_ok=True)
            except OSError as error:
                QMessageBox.warning(self, "Apagar histórico", f"Não deu para apagar: {error}")
            self.history_wiped.emit()
            self._update_history_label()

    def _wipe_everything(self):
        answer = QMessageBox.question(
            self, "Apagar todos os dados",
            f"Apagar tudo que o {config.APP_NOME} guardou (pasta memory/: a memória de todos os "
            f"personagens, histórico, painéis, permissões)? O {config.APP_NOME} vai fechar. Não dá para desfazer.",
        )
        if answer == QMessageBox.Yes:
            self.wipe_all.emit()

    def _trocar_pet(self, _indice):
        self._set("pet", self.pet_combo.currentData())
        self._atualizar_resumo()

    def _set(self, key, value):
        self.perms[key] = value
        self._sync_enabled()
        self.changed.emit({key: value})

    def _sync_enabled(self):
        master = self.perms["travessuras"]
        for key in ("memes", "fotos", "bilhetes"):
            self.boxes[key].setEnabled(master)
        self.boxes["mostrar_emocao"].setEnabled(self.perms["modo_teste"])

    def set_active(self, on):
        self.active_box.blockSignals(True)
        self.active_box.setChecked(on)
        self.active_box.blockSignals(False)


class Tray(QObject):
    open_plus = Signal()
    open_emotion_debug = Signal()
    open_pet_os = Signal()
    open_news = Signal()
    open_backpack = Signal()
    open_fun = Signal()
    open_brain_v3 = Signal()
    open_standby = Signal()
    switch_screen = Signal()
    bring_to_front = Signal()
    open_bughunt = Signal()
    open_slingshot = Signal()
    open_brick = Signal()
    open_chat = Signal()
    open_teleport = Signal()
    open_settings = Signal()
    open_monitor = Signal()
    open_panel = Signal()
    toggle_floating = Signal()
    toggle_pause = Signal()
    toggle_hidden = Signal()
    clear_things = Signal()
    panic = Signal()
    quit = Signal()

    def __init__(self, nome):
        super().__init__()
        self.titulo = f"{config.APP_NOME} · {nome}"
        self.icon = QSystemTrayIcon(face_icon())
        self.icon.setToolTip(self.titulo)
        menu = QMenu()
        self.actions = {}

        def _add(target, key, text, signal, icon_kind):
            action = QAction(vector_icon(icon_kind, 18, "#63e56f"), text, target)
            action.triggered.connect(signal.emit)
            target.addAction(action)
            self.actions[key] = action

        _add(menu, "plus", f"Central {config.APP_NOME} v{config.APP_VERSAO}...", self.open_plus, "hub")
        _add(menu, "debug", "Modo Debug: Sentimentos...", self.open_emotion_debug, "debug")
        _add(menu, "petos", "Notebook PetOS...", self.open_pet_os, "terminal")
        _add(menu, "chat", "Conversar (Chat IA)...", self.open_chat, "chat")
        menu.addSeparator()

        sub_quick = menu.addMenu(vector_icon("fun", 18, "#63e56f"), "Atalhos Rápidos")
        for key, text, signal, icon_kind in [
            ("news", "Radar de Notícias PT-BR...", self.open_news, "news"),
            ("backpack", "Mochila & Loja de Pesticoins...", self.open_backpack, "backpack"),
            ("fun", "Diversão & Comédia...", self.open_fun, "fun"),
            ("brain_v3", "Super Cérebro v5 & Evolução...", self.open_brain_v3, "brain"),
            ("teleport", "Teletransporte & Sync...", self.open_teleport, "portal"),
            ("standby", "Modo Descanso / Tela Bloqueada...", self.open_standby, "lock"),
        ]:
            _add(sub_quick, key, text, signal, icon_kind)

        sub_tools = menu.addMenu(vector_icon("arcade", 18, "#63e56f"), "Jogos & Ferramentas")
        for key, text, signal, icon_kind in [
            ("bughunt", "Caça-Bugs Transparente", self.open_bughunt, "bughunt"),
            ("slingshot", "Estilingue Transparente", self.open_slingshot, "slingshot"),
            ("brick", "Quebra-blocos Transparente", self.open_brick, "arcade"),
            ("screen", "Enviar para outra tela", self.switch_screen, "monitor"),
            ("monitor", "Monitor neural", self.open_monitor, "neural"),
            ("panel", "Painel de protesto", self.open_panel, "protest"),
            ("floating", "Esconder painéis de teste", self.toggle_floating, "panel"),
            ("clear", "Limpar travessuras", self.clear_things, "mischief"),
        ]:
            _add(sub_tools, key, text, signal, icon_kind)

        _add(menu, "front", "Trazer para frente das telas", self.bring_to_front, "shield")
        _add(menu, "settings", "Configurações...", self.open_settings, "settings")
        menu.addSeparator()
        _add(menu, "pause", "Pausar", self.toggle_pause, "pause")
        _add(menu, "hide", "Esconder", self.toggle_hidden, "hide")
        menu.addSeparator()
        _add(menu, "panic", f"Pânico ({config.PANIC_HOTKEY_TEXT})", self.panic, "shield")
        _add(menu, "quit", "Sair", self.quit, "close")

        self.menu = menu
        self.icon.setContextMenu(menu)
        self.icon.activated.connect(
            lambda reason: self.open_plus.emit() if reason == QSystemTrayIcon.DoubleClick else None
        )
        self.icon.show()

    def set_pet_name(self, nome):
        self.titulo = f"{config.APP_NOME} · {nome}"
        self.icon.setToolTip(self.titulo)

    def set_state(self, paused, hidden, test_mode):
        self.actions["pause"].setText("Continuar" if paused else "Pausar")
        self.actions["hide"].setText("Mostrar" if hidden else "Esconder")
        self.icon.setToolTip(self.titulo + ("  [MODO TESTE]" if test_mode else ""))


class PanicHotkey(QObject):

    pressed = Signal()

    def __init__(self):
        super().__init__()
        self.ok = plataforma.iniciar_atalho(self.pressed.emit)
