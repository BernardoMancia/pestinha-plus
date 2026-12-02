from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
)

from ..config import APP_NOME
from .ui import STYLE, face_icon

DEV_NOTICE = (
    "Este é um projeto em desenvolvimento. Algumas coisas podem não funcionar direito, "
    "ainda há bugs a corrigir e o comportamento pode mudar bastante entre versões. "
    "Obrigado por testar!"
)

PAGES = [
    ("Projeto em desenvolvimento",
     DEV_NOTICE),
    ("Oi, eu sou o {nome}",
     "Sou uma telinha com dois olhinhos que mora no seu monitor principal. Eu caio, quico, "
     "pouso nas janelas, fico tristinho, brinco com a bolinha e, às vezes, apronto com "
     "post-its e memes.\n\nVocê pode me cutucar, me dar carinho, me jogar e abrir meu menu "
     "com o botão direito."),
    ("O que eu vejo (e o que não vejo)",
     "Eu vejo o nome do programa em primeiro plano, o tempo sem usar o teclado ou o mouse, "
     "e a posição das janelas para pousar nelas.\n\nNunca leio o conteúdo de nenhuma janela, "
     "página, documento ou conversa. Os detalhes estão em PRIVACIDADE.md."),
    ("Agora você escolhe",
     "Na próxima tela você decide o que eu posso fazer: travessuras, bolinha, carinho e "
     "mais. Tudo pode ser mudado depois, pelo menu da bandeja ou pelo botão direito em mim.\n\n"
     "Atalho de pânico: Ctrl + Alt + Shift + B desliga tudo na hora."),
]


class Onboarding(QDialog):
    def __init__(self, nome):
        super().__init__()
        self.setWindowTitle(f"{APP_NOME} · primeira vez")
        self.setWindowIcon(face_icon())
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(480)
        self.index = 0

        root = QVBoxLayout(self)
        self.stack = QStackedWidget()
        for title, body in PAGES:
            title = title.format(nome=nome)
            page = QLabel(
                f"<h3 style='color:#63e56f'>{title}</h3>"
                f"<p style='font-size:13px'>{body.replace(chr(10), '<br>')}</p>"
            )
            page.setWordWrap(True)
            page.setTextFormat(Qt.RichText)
            page.setAlignment(Qt.AlignTop)
            self.stack.addWidget(page)
        root.addWidget(self.stack, 1)

        self.counter = QLabel()
        self.counter.setObjectName("hint")
        root.addWidget(self.counter)

        buttons = QHBoxLayout()
        self.skip = QPushButton("Pular")
        self.skip.clicked.connect(self.accept)
        self.back = QPushButton("Voltar")
        self.back.clicked.connect(self.previous)
        self.next = QPushButton("Próximo")
        self.next.setObjectName("start")
        self.next.clicked.connect(self.advance)
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        buttons.addWidget(self.back)
        buttons.addWidget(self.next)
        root.addLayout(buttons)

        self._refresh()

    def _refresh(self):
        last = self.index == len(PAGES) - 1
        self.stack.setCurrentIndex(self.index)
        self.back.setEnabled(self.index > 0)
        self.next.setText("Começar" if last else "Próximo")
        self.counter.setText(f"{self.index + 1} de {len(PAGES)}")

    def advance(self):
        if self.index == len(PAGES) - 1:
            self.accept()
            return
        self.index += 1
        self._refresh()

    def previous(self):
        if self.index > 0:
            self.index -= 1
            self._refresh()
