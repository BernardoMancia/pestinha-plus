from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QListWidget, QProgressBar, QVBoxLayout, QWidget


class ProgressionTabMixin:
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

    def _refresh_progression_tab(self):
        prog = self.app.progression
        into, span, frac = prog.progress_in_level()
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
