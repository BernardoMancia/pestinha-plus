from __future__ import annotations

import time

from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class CareRoutineTabMixin:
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

    def _refresh_care_tab(self):
        c = self.app.care
        self.lbl_care.setText(
            f"Fome: {round(c.hunger * 100)}%   |   Saúde: {round((1 - c.illness) * 100)}%   |   Conforto térmico: {c.comfort_label()}"
        )
        self.lbl_water.setText(f"Água hoje: {self.app.routine.get('water_today', 0)} copos")
        self.list_tasks.clear()
        for t in self.app.routine.get("tasks", []):
            prefix = "✓ " if t.get("done") else "○ "
            self.list_tasks.addItem(prefix + str(t.get("title", "")))
        self._update_pomo_label()

    def _do_care(self, action: str):
        msg = self.app.perform_care(action)
        if msg:
            self.refresh_header()
            self._refresh_care_tab()

    def _toggle_pomodoro(self):
        ft = self.app.focus_timer
        started = ft.toggle(self.spin_pomo.value())
        if started:
            if not self._pomo_timer.isActive():
                self._pomo_timer.start(500)
        else:
            self._pomo_timer.stop()
        self._update_pomo_label()

    def _update_pomo_label(self):
        ft = self.app.focus_timer
        self.btn_pomo.setText("Parar Foco" if ft.running else "Iniciar Foco")
        self.lbl_pomo.setText(ft.label_text(self.spin_pomo.value()))
        if ft.running and not self._pomo_timer.isActive():
            self._pomo_timer.start(500)
        elif not ft.running and self._pomo_timer.isActive():
            self._pomo_timer.stop()

    def _tick_pomodoro(self):
        self._update_pomo_label()
        if self.app.focus_timer.last_completed:
            self.refresh_header()

    def _add_water(self):
        self.app.routine["water_today"] = int(self.app.routine.get("water_today", 0)) + 1
        self.app.record_plus_event("water", detail="Copo de água registrado")
        self.app.sound.play("care")
        self.app.save_plus_state()
        self.refresh_header()
        self._refresh_care_tab()

    def _add_task(self):
        title = self.txt_task.text().strip()
        if not title:
            return
        tasks = self.app.routine.setdefault("tasks", [])
        tasks.append({"title": title, "done": False, "created_at": int(time.time())})
        self.txt_task.clear()
        self.app.save_plus_state()
        self._refresh_care_tab()

    def _complete_task(self):
        idx = self.list_tasks.currentRow()
        tasks = self.app.routine.get("tasks", [])
        if 0 <= idx < len(tasks) and not tasks[idx].get("done"):
            tasks[idx]["done"] = True
            self.app.record_plus_event("task_done", detail=tasks[idx]["title"])
            self.app.sound.play("win")
            self.app.pet.emit_particles("stars", 10)
            self.app.save_plus_state()
            self.refresh_header()
            self._refresh_care_tab()

    def _remove_task(self):
        idx = self.list_tasks.currentRow()
        tasks = self.app.routine.get("tasks", [])
        if 0 <= idx < len(tasks):
            tasks.pop(idx)
            self.app.save_plus_state()
            self._refresh_care_tab()
