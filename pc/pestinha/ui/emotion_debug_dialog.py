from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.emotion_debug import format_emotion_debug_text
from .plus_hub.styles import DARK_QSS, LIGHT_QSS


IMPACT_COLORS_DARK = {
    "positivo": "#5fe07a",
    "negativo": "#ff6b6b",
    "alerta": "#ffb347",
    "neutro": "#7ec8ff",
}

IMPACT_COLORS_LIGHT = {
    "positivo": "#1a7f37",
    "negativo": "#cf222e",
    "alerta": "#9a6700",
    "neutro": "#0969da",
}


class EmotionDebugDialog(QDialog):
    def __init__(self, app_ref):
        super().__init__()
        self.app = app_ref
        self._last_theme = ""
        self._last_report: dict = {}
        self.setWindowTitle(f"{app_ref.nome} · Modo Debug de Sentimentos")
        self.resize(740, 720)
        self.setMinimumSize(560, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        hero = QFrame()
        hero.setObjectName("heroCard")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setContentsMargins(12, 10, 12, 10)
        hero_lay.setSpacing(6)

        top_row = QHBoxLayout()
        self.lbl_emotion = QLabel("Observando")
        self.lbl_emotion.setFont(QFont("Segoe UI", 16, QFont.Bold))
        top_row.addWidget(self.lbl_emotion, 1)

        self.lbl_meta = QLabel("")
        self.lbl_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top_row.addWidget(self.lbl_meta)
        hero_lay.addLayout(top_row)

        self.lbl_primary = QLabel("")
        self.lbl_primary.setWordWrap(True)
        self.lbl_primary.setFont(QFont("Segoe UI", 10, QFont.Bold))
        hero_lay.addWidget(self.lbl_primary)

        self.lbl_quadrant = QLabel("")
        self.lbl_quadrant.setWordWrap(True)
        hero_lay.addWidget(self.lbl_quadrant)

        axis_row = QHBoxLayout()
        self.lbl_valence = QLabel("Valência: +0.00")
        self.bar_valence = QProgressBar()
        self.bar_valence.setRange(0, 100)
        self.bar_valence.setTextVisible(False)
        self.bar_valence.setMaximumHeight(10)
        axis_row.addWidget(self.lbl_valence)
        axis_row.addWidget(self.bar_valence, 1)

        self.lbl_arousal = QLabel("Agitação: +0.00")
        self.bar_arousal = QProgressBar()
        self.bar_arousal.setRange(0, 100)
        self.bar_arousal.setTextVisible(False)
        self.bar_arousal.setMaximumHeight(10)
        axis_row.addWidget(self.lbl_arousal)
        axis_row.addWidget(self.bar_arousal, 1)
        hero_lay.addLayout(axis_row)

        actions_row = QHBoxLayout()
        self.chk_top = QCheckBox("Fixar no topo")
        self.chk_top.toggled.connect(self._toggle_always_on_top)
        actions_row.addWidget(self.chk_top)
        actions_row.addStretch(1)

        b_caress = QPushButton("Dar Carinho")
        b_caress.clicked.connect(self._do_caress)
        actions_row.addWidget(b_caress)

        b_poll = QPushButton("Criar Enquete")
        b_poll.clicked.connect(self._do_poll)
        actions_row.addWidget(b_poll)

        b_neural = QPushButton("Monitor Neural")
        b_neural.clicked.connect(lambda: self.app.floats.open("neural"))
        actions_row.addWidget(b_neural)

        self.btn_copy = QPushButton("Copiar Diagnóstico")
        self.btn_copy.setProperty("primary", True)
        self.btn_copy.clicked.connect(self._copy_report)
        actions_row.addWidget(self.btn_copy)
        hero_lay.addLayout(actions_row)

        root.addWidget(hero)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 4, 0)
        body_lay.setSpacing(10)

        g_reasons = QGroupBox("Motivos que fizeram ele se sentir assim (ao vivo)")
        rl = QVBoxLayout(g_reasons)
        self.list_reasons = QListWidget()
        self.list_reasons.setMinimumHeight(185)
        self.list_reasons.setWordWrap(True)
        rl.addWidget(self.list_reasons)
        body_lay.addWidget(g_reasons)

        g_vitals = QGroupBox("Necessidades, Protestos & 14 Neuromoduladores (Super Cérebro LIF v7)")
        vl = QVBoxLayout(g_vitals)
        grid = QGridLayout()
        self._vital_bars: dict[str, QProgressBar] = {}
        self._vital_vals: dict[str, QLabel] = {}
        vital_defs = (
            ("energy", "Energia", 0, 0),
            ("contact", "Carência / Solidão", 0, 1),
            ("stimulation", "Estímulo", 1, 0),
            ("hunger", "Fome", 1, 1),
            ("anger_pct", "Raiva (Protesto)", 2, 0),
            ("sad_pct", "Tristeza (Saudade)", 2, 1),
        )
        for key, label, r_idx, c_idx in vital_defs:
            box = QHBoxLayout()
            lbl = QLabel(label + ":")
            lbl.setMinimumWidth(118)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(False)
            bar.setMaximumHeight(12)
            val = QLabel("0%")
            val.setMinimumWidth(38)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            box.addWidget(lbl)
            box.addWidget(bar, 1)
            box.addWidget(val)
            grid.addLayout(box, r_idx, c_idx)
            self._vital_bars[key] = bar
            self._vital_vals[key] = val
        vl.addLayout(grid)

        self.lbl_neuro = QLabel("")
        self.lbl_neuro.setWordWrap(True)
        vl.addWidget(self.lbl_neuro)
        body_lay.addWidget(g_vitals)

        g_cog = QGroupBox("Cognição v7 — Autoconsciência, Teoria da Mente, Metas, Identidade & Sonhos")
        cl = QVBoxLayout(g_cog)
        self.lbl_cognition_v6 = QLabel("")
        self.lbl_cognition_v6.setWordWrap(True)
        cl.addWidget(self.lbl_cognition_v6)
        body_lay.addWidget(g_cog)

        g_signals = QGroupBox("Sensores & Motores Neurais Ativos Agora")
        sl = QVBoxLayout(g_signals)
        self.lbl_motors = QLabel("")
        self.lbl_motors.setWordWrap(True)
        sl.addWidget(self.lbl_motors)
        self.lbl_sensors = QLabel("")
        self.lbl_sensors.setWordWrap(True)
        sl.addWidget(self.lbl_sensors)
        body_lay.addWidget(g_signals)

        g_hist = QGroupBox("Linha do Tempo — Mudanças de Humor")
        hl = QVBoxLayout(g_hist)
        self.list_history = QListWidget()
        self.list_history.setMinimumHeight(110)
        self.list_history.setMaximumHeight(150)
        self.list_history.setWordWrap(True)
        hl.addWidget(self.list_history)
        body_lay.addWidget(g_hist)

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        self.lbl_tip = QLabel("")
        self.lbl_tip.setWordWrap(True)
        root.addWidget(self.lbl_tip)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._apply_theme()
        self.refresh()

    def _is_light(self) -> bool:
        return str(getattr(self.app, "plus_prefs", {}).get("theme", "dark")) == "light"

    def _apply_theme(self):
        theme = "light" if self._is_light() else "dark"
        if theme != self._last_theme:
            self._last_theme = theme
            self.setStyleSheet(LIGHT_QSS if theme == "light" else DARK_QSS)

    def _toggle_always_on_top(self, checked: bool):
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(checked))
        if was_visible:
            self.show()
            self.raise_()

    def _do_caress(self):
        if hasattr(self.app, "menu_caress"):
            self.app.menu_caress()
        self.refresh()

    def _do_poll(self):
        if hasattr(self.app, "show_interactive_card"):
            self.app.show_interactive_card()
        self.refresh()

    def _copy_report(self):
        report = self._last_report or self.app.emotion_debug_report()
        text = format_emotion_debug_text(report)
        cb = QGuiApplication.clipboard()
        if cb is not None:
            cb.setText(text)
        self.btn_copy.setText("Copiado!")
        QTimer.singleShot(1400, lambda: self.btn_copy.setText("Copiar Diagnóstico"))

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_theme()
        self.refresh()
        if not self._timer.isActive():
            self._timer.start(400)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)

    def refresh(self):
        self._apply_theme()
        report = self.app.emotion_debug_report()
        self._last_report = report
        palette = IMPACT_COLORS_LIGHT if self._is_light() else IMPACT_COLORS_DARK
        em_color = palette.get(report.get("emotion_tag", "neutro"), palette["neutro"])

        self.setWindowTitle(f"{report['pet_name']} · Modo Debug de Sentimentos")
        self.lbl_emotion.setText(f"Sentindo: {report['emotion_label']}")
        self.lbl_emotion.setStyleSheet(f"color: {em_color}; font-weight: bold;")
        self.lbl_meta.setText(f"há {report['duration_text']}  •  {report['source']}")
        self.lbl_primary.setText(report["primary_reason"])
        self.lbl_quadrant.setText(report["quadrant_explanation"])

        val = float(report.get("valence", 0.0))
        aro = float(report.get("arousal", 0.0))
        self.lbl_valence.setText(f"Valência (Humor): {val:+.2f}")
        self.bar_valence.setValue(int(round(max(0.0, min(100.0, (val + 1.0) * 50.0)))))
        self.lbl_arousal.setText(f"Agitação: {aro:+.2f}")
        self.bar_arousal.setValue(int(round(max(0.0, min(100.0, (aro + 1.0) * 50.0)))))

        self.list_reasons.clear()
        for idx, r in enumerate(report.get("reasons", []), 1):
            imp = str(r.get("impact", "neutro"))
            tag = imp.upper()
            txt = f"{idx}. [{tag} · {r.get('score', 0)}%] {r.get('title', '')}\n    {r.get('detail', '')}"
            item = QListWidgetItem(txt)
            item.setForeground(QColor(palette.get(imp, palette["neutro"])))
            self.list_reasons.addItem(item)

        v = report.get("vitals", {})
        for key, bar in self._vital_bars.items():
            pct = int(v.get(key, 0))
            bar.setValue(max(0, min(100, pct)))
            self._vital_vals[key].setText(f"{pct}%")

        iq_part = f" · QI {report['iq']} ({report['cognitive_stage']})" if report.get("iq") is not None else ""
        bs = report.get("brain_scale", {})
        syn_part = f" · {bs.get('synapses', 0):,} sinapses".replace(",", ".") if bs.get("synapses") else ""
        self.lbl_neuro.setText(
            f"Dopamina: {v.get('dopamine_hz', 0):.1f} Hz  ·  Serotonina: {v.get('serotonin_hz', 0):.1f} Hz  ·  "
            f"Noradrenalina: {v.get('noradren_hz', 0):.1f} Hz  ·  Acetilcolina: {v.get('acetylcholine_hz', 0):.1f} Hz\n"
            f"Oxitocina: {v.get('oxytocin_hz', 0):.1f} Hz  ·  Endorfina: {v.get('endorphin_hz', 0):.1f} Hz  ·  "
            f"Cortisol: {v.get('cortisol_hz', 0):.1f} Hz  ·  Melatonina: {v.get('melatonin_hz', 0):.1f} Hz  ·  "
            f"GABA: {v.get('gaba_hz', 0):.1f} Hz  ·  Glutamato: {v.get('glutamate_hz', 0):.1f} Hz\n"
            f"Anandamida: {v.get('anandamide_hz', 0):.1f} Hz  ·  Adenosina: {v.get('adenosine_hz', 0):.1f} Hz  ·  "
            f"Histamina: {v.get('histamine_hz', 0):.1f} Hz  ·  Vasopressina: {v.get('vasopressin_hz', 0):.1f} Hz\n"
            f"Protesto Raiva: estágio {v.get('anger_stage', 0)} ({v.get('anger_pct', 0)}%)  ·  "
            f"Tristeza/Saudade: estágio {v.get('sad_stage', 0)} ({v.get('sad_pct', 0)}%)  ·  "
            f"Saúde: {v.get('health', 100)}%{iq_part}{syn_part}"
        )

        c6 = report.get("cognition_v6") or {}
        mc = c6.get("metacognition") or {}
        om = c6.get("owner_model") or {}
        ag = c6.get("active_goal") or {}
        ld = c6.get("latest_dream") or {}
        wm = c6.get("working_memory") or []
        cog_lines = []
        if mc.get("inner_thought"):
            cog_lines.append(f"Pensamento interno: {mc['inner_thought']}")
            cog_lines.append(
                f"Clareza {int(round(float(mc.get('clarity', 0)) * 100))}% · "
                f"Confiança {int(round(float(mc.get('confidence', 0)) * 100))}% · "
                f"Carga cognitiva {int(round(float(mc.get('cognitive_load', 0)) * 100))}%"
            )
        if om.get("label"):
            cog_lines.append(
                f"Teoria da Mente (humano): {om['label']} ({int(round(float(om.get('confidence', 0)) * 100))}%) · "
                f"Tom: {om.get('tone', '')}"
            )
        if ag.get("title"):
            cog_lines.append(
                f"Meta própria ativa: {ag['title']} ({ag.get('progress', 0)}/{ag.get('target', 1)}) · "
                f"Concluídas: {c6.get('goals_completed', 0)}"
            )
        if wm:
            wm_s = " | ".join(x.get("summary", "")[:42] for x in wm[:3])
            cog_lines.append(f"Memória de trabalho: {wm_s}")
        if ld.get("title"):
            cog_lines.append(f"Último sonho: {ld['title']} — {ld.get('story', '')[:95]}")
        self.lbl_cognition_v6.setText("\n".join(cog_lines) if cog_lines else "Camadas cognitivas v7 em observação ativa.")

        motors = report.get("motor_contributions", [])
        if motors:
            m_txt = "  |  ".join(
                f"{m['label']} {m['hz']:.1f} Hz (V {m['valence_pull']:+.2f}, A {m['arousal_pull']:+.2f})"
                for m in motors[:4]
            )
        else:
            m_txt = "Motores em repouso equilibrado."
        self.lbl_motors.setText(f"Motores puxando o humor: {m_txt}")

        sensors = report.get("top_sensors", [])
        if sensors:
            s_txt = "  |  ".join(f"{s['label']} ({s['pct']}%)" for s in sensors[:5])
        else:
            s_txt = "Nenhum sensor em destaque no momento."
        self.lbl_sensors.setText(f"Sensores ativos: {s_txt}")

        self.list_history.clear()
        hist = report.get("history", [])
        if hist:
            for h in hist[:15]:
                self.list_history.addItem(
                    f"[{h['time']}] {h['from_label']} → {h['to_label']} ({h['source']}): {h['reason']}"
                )
        else:
            self.list_history.addItem("Ainda sem mudanças de humor registradas nesta sessão.")

        self.lbl_tip.setText(report.get("tip", ""))
