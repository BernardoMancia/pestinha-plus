from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ...core.pet_studio import (
    ALL_ACCESSORIES,
    TEMPERAMENT_SLIDERS,
    build_pet_definition,
    delete_custom_pet,
    list_custom_pets,
    save_custom_pet,
)
from .styles import ACCESSORY_LABELS


class StudioTabMixin:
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

    def _refresh_studio_tab(self):
        self.list_custom.clear()
        for cid, cdef in list_custom_pets(self.app.paths.writable_pets).items():
            item = QListWidgetItem(f"{cdef['nome']} ({cid})")
            item.setData(Qt.UserRole, cid)
            self.list_custom.addItem(item)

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
            QMessageBox.information(
                self,
                "Pet Studio",
                f"Personagem '{nome}' ({pid}) criado! Já está disponível em Configurações e no Modo Duo.",
            )
            self.refresh_header()
            self._refresh_studio_tab()
        except Exception as exc:
            QMessageBox.warning(self, "Erro no Pet Studio", str(exc))

    def _studio_delete(self):
        item = self.list_custom.currentItem()
        if not item:
            return
        pid = item.data(Qt.UserRole)
        if delete_custom_pet(self.app.paths.writable_pets, pid):
            self._refresh_studio_tab()
