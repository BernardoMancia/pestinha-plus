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
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.cognitive_brain import TRAIT_NAMES, TRICK_ACTIONS


class BrainV3TabMixin:
    def _build_brain_v3_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_info = QGroupBox("Super Cérebro Neural LIF v6 (2M+ Sinapses) + Cognição v6")
        il = QVBoxLayout(g_info)
        self.lbl_brain_v3 = QLabel()
        self.lbl_brain_v3.setWordWrap(True)
        il.addWidget(self.lbl_brain_v3)
        self.lbl_routine_v3 = QLabel()
        self.lbl_routine_v3.setWordWrap(True)
        il.addWidget(self.lbl_routine_v3)
        self.lbl_intel_v5 = QLabel()
        self.lbl_intel_v5.setWordWrap(True)
        il.addWidget(self.lbl_intel_v5)
        row_evo = QHBoxLayout()
        b_dbg = QPushButton("Modo Debug (Sentimentos & Motivos)")
        b_dbg.clicked.connect(lambda: self.app.open_emotion_debug())
        row_evo.addWidget(b_dbg)
        b_cons = QPushButton("Sonhar & Consolidar Agora")
        b_cons.clicked.connect(self._consolidate_now)
        row_evo.addWidget(b_cons)
        b_evo = QPushButton("Evoluir & Salvar Agora")
        b_evo.setProperty("primary", True)
        b_evo.clicked.connect(self._evolve_now)
        row_evo.addWidget(b_evo)
        il.addLayout(row_evo)
        lay.addWidget(g_info)

        g_c6 = QGroupBox("6 Camadas Cognitivas v6 (Metacognição, Teoria da Mente, Metas, Memória & Sonhos)")
        c6l = QVBoxLayout(g_c6)
        self.lbl_metacog_v6 = QLabel()
        self.lbl_metacog_v6.setWordWrap(True)
        c6l.addWidget(self.lbl_metacog_v6)
        self.lbl_goals_v6 = QLabel()
        self.lbl_goals_v6.setWordWrap(True)
        c6l.addWidget(self.lbl_goals_v6)
        self.lbl_wm_domains_v6 = QLabel()
        self.lbl_wm_domains_v6.setWordWrap(True)
        c6l.addWidget(self.lbl_wm_domains_v6)
        self.list_dreams_v6 = QListWidget()
        self.list_dreams_v6.setMaximumHeight(95)
        c6l.addWidget(self.list_dreams_v6)
        lay.addWidget(g_c6)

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

        g_tr = QGroupBox("8 Traços Evolutivos de Personalidade")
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

    def _refresh_brain_tab(self):
        if not hasattr(self, "lbl_brain_v3"):
            return
        cs = self.app.cognitive.summary(self.app.brain)
        bs = cs.get("brain_stats", {})
        n_fmt = f"{bs.get('neurons', 6044):,}".replace(",", ".")
        s_fmt = f"{bs.get('synapses', 0):,}".replace(",", ".")
        mc = cs.get("media_counts", {})
        self.lbl_brain_v3.setText(
            f"QI: {cs['iq']}/360 ({cs['stage']}) · DNA: {cs.get('dna', '')} · Traço: {cs['dominant_trait']} · Hábito: {cs.get('dominant_habit', '')}\n"
            f"Super Cérebro LIF v6 ({str(bs.get('scale_profile', 'pc')).upper()}): {n_fmt} neurônios · {bs.get('pools', 130)} núcleos · "
            f"{s_fmt} sinapses · {bs.get('plastic_pathways', 1200)} vias plásticas (STDP 10-fatores · CSR {bs.get('csr_ram_mb', 0):.1f} MB)\n"
            f"10 Neuromoduladores: DA {bs.get('dopamine_hz', 0):.1f} · 5HT {bs.get('serotonin_hz', 0):.1f} · NE {bs.get('noradren_hz', 0):.1f} · "
            f"ACh {bs.get('acetylcholine_hz', 0):.1f} · OXY {bs.get('oxytocin_hz', 0):.1f} · END {bs.get('endorphin_hz', 0):.1f} · "
            f"CORT {bs.get('cortisol_hz', 0):.1f} · MEL {bs.get('melatonin_hz', 0):.1f} · GABA {bs.get('gaba_hz', 0):.1f} · GLU {bs.get('glutamate_hz', 0):.1f} Hz"
        )
        self.lbl_routine_v3.setText(
            f"Rotina: {cs['routine_summary']} · Ciclos: {cs.get('evolution_cycles', 0)} · "
            f"Idade: {cs.get('age_minutes', 0):.0f} min · Sono: {cs['sleep_consolidations']} · Sonhos: {cs.get('dreams_count', 0)} · "
            f"Mídias: {mc.get('music', 0)} músicas / {mc.get('videos', 0)} vídeos / {mc.get('whatsapp', 0)} WA / {mc.get('telegram', 0)} TG"
        )
        if hasattr(self, "lbl_intel_v5"):
            concepts = cs.get("top_concepts") or []
            c_txt = ", ".join(concepts[:6]) if concepts else "aprendendo seus interesses..."
            mk = cs.get("markov_next") or "observando"
            mk_c = int(round(float(cs.get("markov_conf", 0.0)) * 100))
            att = int(round(float(cs.get("attention_now", 0.65)) * 100))
            self.lbl_intel_v5.setText(
                f"Inteligência v6: Próxima atividade provável: {mk} ({mk_c}%) · Receptividade agora: {att}% · "
                f"Enquetes respondidas: {cs.get('poll_count', 0)} · Metas concluídas: {cs.get('goals_completed', 0)}\n"
                f"Grafo de Interesses ({cs.get('concepts_count', 0)} nós): {c_txt}"
            )
        if hasattr(self, "lbl_metacog_v6"):
            meta = cs.get("metacognition") or {}
            om = cs.get("owner_model") or {}
            self.lbl_metacog_v6.setText(
                f"💭 Pensamento interno: {meta.get('inner_thought', 'Observando você.')}\n"
                f"🧭 Teoria da Mente (você): {om.get('label', 'Relaxado')} ({int(round(float(om.get('confidence', 0.5)) * 100))}%) · "
                f"Clareza {int(round(float(meta.get('clarity', 0.7)) * 100))}% · "
                f"Confiança {int(round(float(meta.get('confidence', 0.7)) * 100))}% · "
                f"Carga {int(round(float(meta.get('cognitive_load', 0.2)) * 100))}%"
            )
        if hasattr(self, "lbl_goals_v6"):
            goals = cs.get("active_goals") or []
            if goals:
                g_txt = "  |  ".join(f"{g['title']} ({g['progress']:.0f}/{g['target']:.0f})" for g in goals[:3])
            else:
                g_txt = "Definindo novas metas autônomas..."
            self.lbl_goals_v6.setText(f"🎯 Pilha de Metas Ativas: {g_txt}")
        if hasattr(self, "lbl_wm_domains_v6"):
            wm = cs.get("working_memory") or []
            wm_txt = ", ".join(x.get("summary", "")[:38] for x in wm[:3]) if wm else "livre"
            doms = cs.get("top_domains") or []
            d_txt = ", ".join(f"{d['label']} ({d['score']:.1f})" for d in doms[:4]) if doms else "mapeando"
            self.lbl_wm_domains_v6.setText(f"🧠 Memória de Trabalho: {wm_txt}\n🌐 Domínios Semânticos: {d_txt}")
        if hasattr(self, "list_dreams_v6"):
            self.list_dreams_v6.clear()
            dreams = cs.get("dream_journal") or []
            if dreams:
                for d in reversed(dreams[-6:]):
                    self.list_dreams_v6.addItem(f"🌙 {d.get('title', 'Sonho')}: {d.get('story', '')}")
            else:
                self.list_dreams_v6.addItem("Nenhum sonho registrado ainda — clique em 'Sonhar & Consolidar Agora'!")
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
        for key, info in cs["tricks"].items():
            it = QListWidgetItem(f"'{key}' → [{info['action']}] {info['response']} (usos: {info['uses']})")
            it.setData(Qt.UserRole, key)
            self.list_tricks.addItem(it)
        facts = cs.get("owner_facts") or {}
        self.lbl_facts.setText(
            " • ".join(f"{k}: {v}" for k, v in facts.items())
            if facts
            else "Nenhum fato salvo ainda (diga 'meu nome é ...' no Chat ou adicione acima)."
        )

    def _consolidate_now(self):
        res = self.app.consolidate_brain_now()
        dream = res.get("dream") or {}
        d_txt = f"\n\n🌙 Sonho gerado: {dream.get('title', '')}\n{dream.get('story', '')}" if dream.get("story") else ""
        QMessageBox.information(
            self,
            "Sonho & Consolidação Sináptica v6",
            f"Sono #{res['consolidations']} concluído!\nQI atual: {res['iq']}/360 ({res['stage']}).{d_txt}",
        )
        self.refresh_header()
        self._refresh_brain_tab()

    def _evolve_now(self):
        res = self.app.periodic_evolve()
        if res:
            QMessageBox.information(
                self,
                "Evolução Neural v6",
                f"Ciclo #{res['evolution_cycles']} concluído e salvo com backup!\n"
                f"QI: {res['iq']}/360 ({res['stage']}) · DNA: {res['dna']}",
            )
        self.refresh_header()
        self._refresh_brain_tab()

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
        self.refresh_header()
        self._refresh_brain_tab()

    def _run_selected_trick(self):
        item = self.list_tricks.currentItem()
        if not item:
            return
        key = item.data(Qt.UserRole)
        info = self.app.cognitive.tricks.get(key)
        if info:
            self.app.execute_trick_action(info["action"], info["response"])
            self.refresh_header()
            self._refresh_brain_tab()

    def _delete_selected_trick(self):
        item = self.list_tricks.currentItem()
        if not item:
            return
        self.app.cognitive.remove_trick(item.data(Qt.UserRole))
        self._refresh_brain_tab()

    def _save_fact(self):
        if self.app.cognitive.remember_fact(self.txt_fact_key.text(), self.txt_fact_val.text()):
            self.txt_fact_key.clear()
            self.txt_fact_val.clear()
            self._refresh_brain_tab()
