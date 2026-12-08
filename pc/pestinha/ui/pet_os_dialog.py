from __future__ import annotations

import os
import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.news_radar import safe_https_url
from ..core.pet_computer import PETOS_APPS
from .icons import vector_icon
from .plus_hub.styles import DARK_QSS, LIGHT_QSS


class PetOSDialog(QDialog):
    def __init__(self, app_ref, initial_app: str = "news"):
        super().__init__()
        self.app = app_ref
        self.svc = app_ref.pet_computer_svc
        self.setWindowTitle(f"Notebook PetOS · {app_ref.nome}")
        self.resize(780, 620)
        theme = app_ref.plus_prefs.get("theme", "dark")
        self.setStyleSheet(LIGHT_QSS if theme == "light" else DARK_QSS)
        ic_col = "#1f8f3f" if theme == "light" else "#63e56f"
        self.setWindowIcon(vector_icon("work", 24, ic_col))

        root = QVBoxLayout(self)

        top = QHBoxLayout()
        title = QLabel(f"Notebook PetOS de {app_ref.nome}")
        title.setFont(QFont("Segoe UI", 12, QFont.Bold))
        top.addWidget(title, 1)
        self.btn_pet_use = QPushButton("Pedir ao pet para usar no notebook")
        self.btn_pet_use.setIcon(vector_icon("work", 16, ic_col))
        self.btn_pet_use.clicked.connect(self._ask_pet_use_current)
        top.addWidget(self.btn_pet_use)
        root.addLayout(top)

        bar = QHBoxLayout()
        self._app_ids = ["news", "health", "weather", "markets", "focus", "studio"]
        self._nav_buttons: dict[str, QPushButton] = {}
        for idx, aid in enumerate(self._app_ids):
            meta = PETOS_APPS[aid]
            b = QPushButton(meta["nome"])
            b.setIcon(vector_icon(meta["icone"], 16, ic_col))
            b.clicked.connect(lambda _=False, i=idx, a=aid: self._select_app(i, a))
            bar.addWidget(b)
            self._nav_buttons[aid] = b
        root.addLayout(bar)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_news_page(ic_col))
        self.stack.addWidget(self._build_health_page(ic_col))
        self.stack.addWidget(self._build_weather_page(ic_col))
        self.stack.addWidget(self._build_markets_page(ic_col))
        self.stack.addWidget(self._build_focus_page(ic_col))
        self.stack.addWidget(self._build_studio_page(ic_col))
        root.addWidget(self.stack, 1)

        term_box = QGroupBox("Mini-Terminal PetOS (/comandos)")
        tl = QVBoxLayout(term_box)
        self.term_out = QTextEdit()
        self.term_out.setReadOnly(True)
        self.term_out.setMaximumHeight(125)
        self.term_out.setPlaceholderText("Digite /ajuda para ver todos os comandos do PetOS...")
        tl.addWidget(self.term_out)
        trow = QHBoxLayout()
        self.term_in = QLineEdit()
        self.term_in.setPlaceholderText("/ajuda · /noticias · /clima São Paulo · /dolar · /saude · /pegar bolinha · /guardar bolinha")
        self.term_in.returnPressed.connect(self._run_terminal)
        trow.addWidget(self.term_in, 1)
        btn_run = QPushButton("Executar")
        btn_run.setIcon(vector_icon("terminal", 16, ic_col))
        btn_run.clicked.connect(self._run_terminal)
        trow.addWidget(btn_run)
        tl.addLayout(trow)
        root.addWidget(term_box)

        self.svc.news_updated.connect(self._refresh_news)
        self.svc.weather_updated.connect(self._refresh_weather)
        self.svc.quotes_updated.connect(self._refresh_markets)
        self.svc.health_updated.connect(self._refresh_health)
        self.app.focus_timer.ticked.connect(self._refresh_focus)
        self.app.focus_timer.completed.connect(self._refresh_focus)

        start_idx = self._app_ids.index(initial_app) if initial_app in self._app_ids else 0
        self._select_app(start_idx, self._app_ids[start_idx])
        self._refresh_all()

    def _select_app(self, idx: int, app_id: str):
        self.stack.setCurrentIndex(idx)
        self._current_app = app_id
        self.app.mesa.caderno.set_active_app(app_id)

    def _ask_pet_use_current(self):
        out = self.svc.run_app_on_notebook(self._current_app)
        self._append_terminal(f"[PetOS:{self._current_app}] {out}")
        self._refresh_all()

    def _build_news_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        b_ref = QPushButton("Atualizar Notícias PT-BR")
        b_ref.setIcon(vector_icon("sync", 16, ic_col))
        b_ref.clicked.connect(lambda: self.svc.refresh_news_async(announce=False))
        b_say = QPushButton("Pet comenta manchete")
        b_say.setIcon(vector_icon("news", 16, ic_col))
        b_say.clicked.connect(lambda: self.svc.announce_next_headline(force=True))
        b_open = QPushButton("Abrir selecionada")
        b_open.clicked.connect(self._open_selected_news)
        row.addWidget(b_ref)
        row.addWidget(b_say)
        row.addWidget(b_open)
        lay.addLayout(row)
        self.news_list = QListWidget()
        self.news_list.itemDoubleClicked.connect(lambda _it: self._open_selected_news())
        lay.addWidget(self.news_list, 1)
        return w

    def _build_health_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.lbl_health = QLabel("Clique em Atualizar para ler os sensores do PC.")
        self.lbl_health.setWordWrap(True)
        self.lbl_health.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lay.addWidget(self.lbl_health)
        self.lbl_health_alerts = QLabel("")
        self.lbl_health_alerts.setWordWrap(True)
        lay.addWidget(self.lbl_health_alerts)
        b = QPushButton("Verificar Saúde Agora")
        b.setIcon(vector_icon("health", 16, ic_col))
        b.clicked.connect(lambda: self.svc.check_health_now(announce_alerts=False))
        lay.addWidget(b)
        lay.addStretch(1)
        return w

    def _build_weather_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.ed_city = QLineEdit(str(self.app.plus_prefs.get("weather_city", "São Paulo")))
        self.ed_city.setPlaceholderText("Digite a cidade (ex: Curitiba, Recife, Lisboa)")
        row.addWidget(self.ed_city, 1)
        b = QPushButton("Buscar Clima")
        b.setIcon(vector_icon("weather", 16, ic_col))
        b.clicked.connect(lambda: self.svc.refresh_weather_async(self.ed_city.text().strip(), announce=True))
        row.addWidget(b)
        lay.addLayout(row)
        self.lbl_weather = QLabel("Consulte o clima para ativar efeitos climáticos no pet.")
        self.lbl_weather.setWordWrap(True)
        self.lbl_weather.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lay.addWidget(self.lbl_weather)
        lay.addStretch(1)
        return w

    def _build_markets_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.lbl_markets = QLabel("Clique para consultar Dólar, Euro e Bitcoin em reais (BRL).")
        self.lbl_markets.setWordWrap(True)
        self.lbl_markets.setFont(QFont("Segoe UI", 10, QFont.Bold))
        lay.addWidget(self.lbl_markets)
        b = QPushButton("Atualizar Cotações BRL")
        b.setIcon(vector_icon("markets", 16, ic_col))
        b.clicked.connect(lambda: self.svc.refresh_quotes_async(announce=True))
        lay.addWidget(b)
        lay.addStretch(1)
        return w

    def _build_focus_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.lbl_focus = QLabel()
        self.lbl_focus.setWordWrap(True)
        lay.addWidget(self.lbl_focus)
        row = QHBoxLayout()
        for mins in (15, 25, 45):
            b = QPushButton(f"Foco {mins} min")
            b.clicked.connect(lambda _=False, m=mins: self._start_focus(m))
            row.addWidget(b)
        b_hub = QPushButton("Abrir Tarefas & Hidratação")
        b_hub.setIcon(vector_icon("care", 16, ic_col))
        b_hub.clicked.connect(lambda: self.app.open_plus_hub(0))
        row.addWidget(b_hub)
        lay.addLayout(row)
        lay.addStretch(1)
        return w

    def _build_studio_page(self, ic_col: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        b_mel = QPushButton("Compor & Tocar Melodia Chiptune")
        b_mel.setIcon(vector_icon("musicbox", 16, ic_col))
        b_mel.clicked.connect(self._play_melody)
        b_rep = QPushButton("Gerar Relatório Diário / Cápsula")
        b_rep.setIcon(vector_icon("report", 16, ic_col))
        b_rep.clicked.connect(self._make_report)
        row.addWidget(b_mel)
        row.addWidget(b_rep)
        lay.addLayout(row)
        self.txt_report = QTextEdit()
        self.txt_report.setReadOnly(True)
        lay.addWidget(self.txt_report, 1)
        return w

    def _start_focus(self, mins: int):
        out = self.svc.run_app_on_notebook("focus", str(mins))
        self._append_terminal(out)
        self._refresh_focus()

    def _play_melody(self):
        mel = self.svc.compose_and_play()
        self._append_terminal(f"♪ Tocando '{mel['title']}' ({len(mel['notes'])} notas)")

    def _make_report(self):
        rep = self.svc.generate_daily_report()
        self.txt_report.setPlainText(rep["text"])
        self._append_terminal("Relatório Diário salvo na Cápsula de Memórias! (+10 Pesticoins)")

    def _open_selected_news(self):
        it = self.news_list.currentItem()
        if it is None:
            return
        url = str(it.data(Qt.UserRole) or "")
        if not url:
            return
        try:
            clean = safe_https_url(url)
        except ValueError:
            return
        if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
            webbrowser.open(clean)

    def _run_terminal(self):
        line = self.term_in.text().strip()
        if not line:
            return
        self.term_in.clear()
        self._append_terminal(f"> {line}")
        res = self.svc.execute_terminal_command(line)
        self._append_terminal(res.get("output", ""))
        self._refresh_all()

    def _append_terminal(self, text: str):
        self.term_out.append(text)

    def _refresh_news(self, *_args):
        self.news_list.clear()
        for art in self.svc.news_radar.articles[:40]:
            label = f"[{art.get('category', 'PT-BR')}] {art.get('publisher', '')}: {art.get('title', '')}"
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, art.get("link", ""))
            self.news_list.addItem(it)

    def _refresh_health(self, *_args):
        h = self.svc.health or self.svc.check_health_now(announce_alerts=False)
        self.lbl_health.setText(f"Status: {h.get('status', 'ok').upper()} — {h.get('summary', '')}")
        alerts = h.get("alerts") or []
        self.lbl_health_alerts.setText("Alertas: " + " | ".join(alerts) if alerts else "Sem alertas críticos no momento.")

    def _refresh_weather(self, *_args):
        w = self.svc.weather
        if w:
            self.lbl_weather.setText(f"{w.get('summary', '')}\nEfeito no pet: {w.get('mood', 'clear')}")

    def _refresh_markets(self, *_args):
        q = self.svc.quotes
        if q:
            self.lbl_markets.setText(f"{q.get('summary', '')}\nFonte: {q.get('source', '')}")

    def _refresh_focus(self, *_args):
        ft = self.app.focus_timer
        rem = max(0, int(ft.remaining))
        st = f"Ativo ({rem // 60:02d}:{rem % 60:02d})" if ft.running else "Parado"
        water = int(self.app.routine.get("water_today", 0) or 0)
        tasks = self.app.routine.get("tasks", [])
        done = sum(1 for t in tasks if isinstance(t, dict) and t.get("done"))
        self.lbl_focus.setText(f"Pomodoro: {st}  |  Água hoje: {water} copo(s)  |  Tarefas: {done}/{len(tasks)}")

    def closeEvent(self, event):
        for sig, slot in (
            (self.svc.news_updated, self._refresh_news),
            (self.svc.weather_updated, self._refresh_weather),
            (self.svc.quotes_updated, self._refresh_markets),
            (self.svc.health_updated, self._refresh_health),
            (self.app.focus_timer.ticked, self._refresh_focus),
            (self.app.focus_timer.completed, self._refresh_focus),
        ):
            try:
                sig.disconnect(slot)
            except Exception:
                pass
        super().closeEvent(event)

    def _refresh_studio(self):
        if self.svc.daily_reports.reports:
            self.txt_report.setPlainText(self.svc.daily_reports.reports[-1].get("text", ""))
        else:
            self.txt_report.setPlainText("Nenhum relatório gerado ainda. Clique em 'Gerar Relatório Diário / Cápsula'.")

    def _refresh_all(self):
        self._refresh_news()
        self._refresh_health()
        self._refresh_weather()
        self._refresh_markets()
        self._refresh_focus()
        self._refresh_studio()
