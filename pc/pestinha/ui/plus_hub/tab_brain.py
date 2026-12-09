from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import threading

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.cognitive_brain import TRAIT_NAMES, TRICK_ACTIONS
from ...core.cognitive_v7_layers import SKILL_TRACKS


class BrainV3TabMixin:
    def _build_brain_v3_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_info = QGroupBox("Super Cérebro Neural LIF v7 (14 Neuromoduladores · 152 Núcleos · QI até 600)")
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
        b_dbg = QPushButton("Modo Debug (18 Emoções & Motivos)")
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

        g_cuda = QGroupBox("Acelerador GPU CUDA Extreme & Game Mode Guard (RTX)")
        cl_cuda = QVBoxLayout(g_cuda)
        self.lbl_cuda_status = QLabel("Consultando telemetria GPU...")
        self.lbl_cuda_status.setWordWrap(True)
        cl_cuda.addWidget(self.lbl_cuda_status)
        row_cuda = QHBoxLayout()
        self.chk_cuda_extreme = QCheckBox("Ativar Modo CUDA Extreme (250M+ sinapses na VRAM)")
        self.chk_cuda_extreme.setChecked(bool(self.app.plus_prefs.get("cuda_extreme_enabled", True)))
        self.chk_cuda_extreme.toggled.connect(self._on_cuda_extreme_toggle)
        row_cuda.addWidget(self.chk_cuda_extreme)
        self.chk_game_guard = QCheckBox("Game Mode Guard (libera 100% VRAM em jogos)")
        self.chk_game_guard.setChecked(bool(self.app.plus_prefs.get("game_mode_guard", True)))
        self.chk_game_guard.toggled.connect(self._on_game_guard_toggle)
        row_cuda.addWidget(self.chk_game_guard)
        cl_cuda.addLayout(row_cuda)
        row_cuda_btn = QHBoxLayout()
        b_install_cuda = QPushButton("Instalar Acelerador CUDA + Voz Piper + Whisper")
        b_install_cuda.setProperty("primary", True)
        b_install_cuda.clicked.connect(self._on_install_cuda_accelerator)
        row_cuda_btn.addWidget(b_install_cuda)
        b_refresh_gpu = QPushButton("Atualizar Telemetria GPU")
        b_refresh_gpu.clicked.connect(self._on_refresh_gpu_telemetry)
        row_cuda_btn.addWidget(b_refresh_gpu)
        cl_cuda.addLayout(row_cuda_btn)
        lay.addWidget(g_cuda)

        g_id = QGroupBox("Identidade Própria (Gostos, Aversões) & Iniciativa Criativa Livre")
        idl = QVBoxLayout(g_id)
        row_init = QHBoxLayout()
        row_init.addWidget(QLabel("Iniciativa Criativa Livre:"))
        self.cmb_creative_init = QComboBox()
        for k, lbl in (
            ("calmo", "Calmo"),
            ("equilibrado", "Equilibrado (Recomendado)"),
            ("tagarela", "Tagarela & Criativo"),
            ("caotico", "Caótico / 100% Livre"),
        ):
            self.cmb_creative_init.addItem(lbl, k)
        cur_ci = str(self.app.plus_prefs.get("creative_initiative", "equilibrado"))
        idx_ci = self.cmb_creative_init.findData(cur_ci)
        if idx_ci >= 0:
            self.cmb_creative_init.setCurrentIndex(idx_ci)
        self.cmb_creative_init.currentIndexChanged.connect(self._on_creative_init_changed)
        row_init.addWidget(self.cmb_creative_init, 1)
        b_free_now = QPushButton("Expressão 100% Livre Agora!")
        b_free_now.setProperty("primary", True)
        b_free_now.clicked.connect(self._on_brain_free_expr)
        row_init.addWidget(b_free_now)
        idl.addLayout(row_init)
        self.lbl_self_identity = QLabel()
        self.lbl_self_identity.setWordWrap(True)
        idl.addWidget(self.lbl_self_identity)
        lay.addWidget(g_id)

        g_rag = QGroupBox("Memória Semântica Vetorial (RAG) & Especializações (6 Trilhas)")
        rl = QVBoxLayout(g_rag)
        self.lbl_skills_bio = QLabel()
        self.lbl_skills_bio.setWordWrap(True)
        rl.addWidget(self.lbl_skills_bio)
        row_rag = QHBoxLayout()
        self.txt_rag_query = QLineEdit()
        self.txt_rag_query.setPlaceholderText("Pesquisar memórias vetoriais (ex: música, jogos, café)...")
        self.txt_rag_query.returnPressed.connect(self._on_search_rag)
        row_rag.addWidget(self.txt_rag_query, 1)
        b_rag = QPushButton("Buscar RAG")
        b_rag.clicked.connect(self._on_search_rag)
        row_rag.addWidget(b_rag)
        rl.addLayout(row_rag)
        self.list_rag_results = QListWidget()
        self.list_rag_results.setMaximumHeight(95)
        rl.addWidget(self.list_rag_results)
        lay.addWidget(g_rag)

        g_forge = QGroupBox("SelfModuleForge — Módulos de Aprendizado Escritos pelo Próprio Pet (Sandbox AST)")
        fl_mod = QVBoxLayout(g_forge)
        self.lbl_forge_summary = QLabel()
        self.lbl_forge_summary.setWordWrap(True)
        fl_mod.addWidget(self.lbl_forge_summary)
        row_fg = QHBoxLayout()
        self.txt_forge_hint = QLineEdit()
        self.txt_forge_hint.setPlaceholderText("Tema opcional para novo módulo (ex: ritmo musical, humor, rotina)...")
        row_fg.addWidget(self.txt_forge_hint, 1)
        b_forge_now = QPushButton("Forjar Novo Módulo Agora")
        b_forge_now.setProperty("primary", True)
        b_forge_now.clicked.connect(self._on_forge_module_now)
        row_fg.addWidget(b_forge_now)
        fl_mod.addLayout(row_fg)
        self.list_forged_modules = QListWidget()
        self.list_forged_modules.setMaximumHeight(110)
        fl_mod.addWidget(self.list_forged_modules)
        row_fbtn = QHBoxLayout()
        b_view_src = QPushButton("Ver Código")
        b_view_src.clicked.connect(self._on_view_forged_source)
        b_toggle_mod = QPushButton("Ativar / Pausar")
        b_toggle_mod.clicked.connect(self._on_toggle_forged_module)
        b_del_mod = QPushButton("Excluir Módulo")
        b_del_mod.clicked.connect(self._on_delete_forged_module)
        row_fbtn.addWidget(b_view_src)
        row_fbtn.addWidget(b_toggle_mod)
        row_fbtn.addWidget(b_del_mod)
        fl_mod.addLayout(row_fbtn)
        lay.addWidget(g_forge)

        g_c6 = QGroupBox("10 Camadas Cognitivas v7 (Metacognição, Teoria da Mente, Metas, Memória & Sonhos)")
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

        g_mem = QGroupBox("Personalidade Única: Músicas Favoritas, Gírias & Autobiografia")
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

        g_tr = QGroupBox("10 Traços Evolutivos de Personalidade")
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
        n_fmt = f"{bs.get('neurons', 7000):,}".replace(",", ".")
        s_fmt = f"{bs.get('synapses', 0):,}".replace(",", ".")
        mc = cs.get("media_counts", {})
        iq_max = int(cs.get("iq_max", 600))
        self.lbl_brain_v3.setText(
            f"QI: {cs['iq']}/{iq_max} ({cs['stage']}) · DNA: {cs.get('dna', '')} · Traço: {cs['dominant_trait']} · Hábito: {cs.get('dominant_habit', '')}\n"
            f"Super Cérebro LIF v7 ({str(bs.get('scale_profile', 'pc')).upper()}): {n_fmt} neurônios · {bs.get('pools', 152)} núcleos · "
            f"{s_fmt} sinapses CPU · {bs.get('plastic_pathways', 1848)} vias plásticas (STDP 14-fatores · CSR {bs.get('csr_ram_mb', 0):.1f} MB)\n"
            f"14 Neuromoduladores: DA {bs.get('dopamine_hz', 0):.1f} · 5HT {bs.get('serotonin_hz', 0):.1f} · NE {bs.get('noradren_hz', 0):.1f} · "
            f"ACh {bs.get('acetylcholine_hz', 0):.1f} · OXY {bs.get('oxytocin_hz', 0):.1f} · END {bs.get('endorphin_hz', 0):.1f} · "
            f"CORT {bs.get('cortisol_hz', 0):.1f} · MEL {bs.get('melatonin_hz', 0):.1f} · GABA {bs.get('gaba_hz', 0):.1f} · GLU {bs.get('glutamate_hz', 0):.1f} · "
            f"ANA {bs.get('anandamide_hz', 0):.1f} · ADO {bs.get('adenosine_hz', 0):.1f} · HIS {bs.get('histamine_hz', 0):.1f} · VAS {bs.get('vasopressin_hz', 0):.1f} Hz"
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
            hp = cs.get("homeostasis_plasticity") or {}
            ng_pct = int(round(float(hp.get("neurogenesis_factor", 0.6)) * 100))
            self.lbl_intel_v5.setText(
                f"Inteligência v7: Próxima atividade: {mk} ({mk_c}%) · Receptividade: {att}% · "
                f"Neurogênese: {ng_pct}% · Enquetes: {cs.get('poll_count', 0)} · Metas concluídas: {cs.get('goals_completed', 0)}\n"
                f"Grafo de Interesses ({cs.get('concepts_count', 0)} nós): {c_txt}"
            )
        if hasattr(self, "lbl_cuda_status") and hasattr(self.app, "vram_orchestrator"):
            snap = self.app.vram_orchestrator.snapshot()
            tel = snap.get("telemetry") or {}
            gpu_active = bool(snap.get("gpu_active", False))
            gpu_backend = str(snap.get("gpu_backend") or "cpu")
            gpu_name = tel.get("name") or "Sem GPU NVIDIA detectada"
            vram_txt = (
                f"{tel.get('used_mb', 0):.0f}/{tel.get('total_mb', 0):.0f} MB VRAM ({tel.get('free_mb', 0):.0f} MB livres · GPU {tel.get('gpu_util_pct', 0):.0f}%)"
                if tel.get("available")
                else "Telemetria NVML indisponível (rodando 100% em CPU)"
            )
            gpu_syn = f"{int(snap.get('gpu_synapses', 0)):,}".replace(",", ".") if gpu_active else "0 (CPU)"
            self.lbl_cuda_status.setText(
                f"Estado VRAMOrchestrator: {snap.get('mode', 'CPU_FALLBACK')} · {snap.get('reason', '')}\n"
                f"GPU: {gpu_name} · {vram_txt}\n"
                f"Córtex GPU Ativo: {'SIM (' + gpu_syn + ' sinapses int8 CSR · ' + gpu_backend + ')' if gpu_active else 'Inativo (CPU 2.24M sinapses)'}"
            )
        if hasattr(self, "lbl_self_identity") and hasattr(self.app, "self_identity"):
            si = self.app.self_identity.snapshot()
            favs = ", ".join(f"{x['item']} ({x['score']:+.2f})" for x in (si.get("favorites") or [])[:5]) or "descobrindo..."
            dis = ", ".join(f"{x['item']} ({x['score']:+.2f})" for x in (si.get("dislikes") or [])[:5]) or "nenhuma aversão fixa ainda"
            vals = ", ".join(si.get("values") or [])
            self.lbl_self_identity.setText(
                f"Lema pessoal: \"{si.get('motto', '')}\" · Valores: {vals}\n"
                f"❤️ Ama / Gosta de: {favs}\n"
                f"🙅 Não curte / Detesta: {dis}"
            )
        if hasattr(self, "lbl_skills_bio"):
            st = cs.get("skill_tree") or {}
            lvls = st.get("levels") or {}
            tr_txt = (
                "  ·  ".join(f"{SKILL_TRACKS[k]['nome']} Nv.{lvl}" for k, lvl in lvls.items() if k in SKILL_TRACKS)
                if lvls
                else "evoluindo..."
            )
            vm_cnt = int(self.app.vector_memory.stats().get("count", 0)) if hasattr(self.app, "vector_memory") else 0
            bio_cnt = int(cs.get("autobiography_count", 0))
            self.lbl_skills_bio.setText(
                f"Especializações: {tr_txt}\n"
                f"Memórias Vetoriais (RAG): {vm_cnt} registros · Marcos Autobiográficos: {bio_cnt}"
            )
        if hasattr(self, "list_forged_modules") and hasattr(self.app, "module_forge"):
            mods = self.app.module_forge.list_modules()
            self.lbl_forge_summary.setText(
                f"{len(mods)} módulo(s) forjado(s) pelo pet · {self.app.module_forge.active_count()} ativo(s) na Sandbox AST (< 25 ms/tick)"
            )
            self.list_forged_modules.clear()
            if mods:
                for m in mods:
                    st_lbl = "ATIVO" if m.get("active") else "PAUSADO"
                    it = QListWidgetItem(
                        f"[{st_lbl}] {m.get('title', m['slug'])} ({m.get('origin', 'auto')}) · {m.get('runs', 0)} execuções · {m.get('description', '')}"
                    )
                    it.setData(Qt.UserRole, m["slug"])
                    self.list_forged_modules.addItem(it)
            else:
                self.list_forged_modules.addItem("Nenhum módulo forjado ainda — clique em 'Forjar Novo Módulo Agora'!")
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
            for b in reversed(cs.get("autobiography") or []):
                self.list_life_memories.addItem(f"⭐ [marco] {b.get('title', '')}: {b.get('detail', '')}")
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

    def _on_cuda_extreme_toggle(self, checked: bool):
        self.app.plus_prefs["cuda_extreme_enabled"] = bool(checked)
        if hasattr(self.app, "vram_orchestrator"):
            self.app.vram_orchestrator.enabled = bool(checked)
            self.app.vram_orchestrator.evaluate(fullscreen=self.app.fullscreen, activity=self.app.activity)
        self.app.save_plus_state()
        self._refresh_brain_tab()

    def _on_game_guard_toggle(self, checked: bool):
        self.app.plus_prefs["game_mode_guard"] = bool(checked)
        if hasattr(self.app, "vram_orchestrator"):
            self.app.vram_orchestrator.game_mode_guard_enabled = bool(checked)
        self.app.save_plus_state()
        self._refresh_brain_tab()

    def _on_refresh_gpu_telemetry(self):
        if hasattr(self.app, "vram_orchestrator"):
            self.app.vram_orchestrator.evaluate(fullscreen=self.app.fullscreen, activity=self.app.activity)
        self._refresh_brain_tab()

    def _on_install_cuda_accelerator(self):
        script = Path(__file__).resolve().parents[4] / "tools" / "install_cuda_accelerator.ps1"
        if not script.is_file():
            QMessageBox.information(
                self,
                "Acelerador CUDA",
                "Script tools/install_cuda_accelerator.ps1 não encontrado na pasta de instalação.\n"
                "Execute o instalador pela pasta do projeto para habilitar CuPy CUDA, Piper TTS e faster-whisper.",
            )
            return
        if sys.platform == "win32":
            subprocess.Popen(
                ["powershell", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
            QMessageBox.information(
                self,
                "Instalador Aberto",
                "O instalador modular foi aberto em uma janela PowerShell.\n"
                "Ao finalizar, clique em 'Atualizar Telemetria GPU'!",
            )

    def _on_creative_init_changed(self):
        val = str(self.cmb_creative_init.currentData() or "equilibrado")
        self.app.plus_prefs["creative_initiative"] = val
        self.app.save_plus_state()

    def _on_brain_free_expr(self):
        self.app.trigger_free_expression_now(user_request="Surpreenda o humano agora com algo totalmente livre e original!")
        self.refresh_header()

    def _on_search_rag(self):
        q = self.txt_rag_query.text().strip()
        if not q or not hasattr(self.app, "hybrid_cortex"):
            return
        hits = self.app.hybrid_cortex.retrieve_semantic(q, top_k=6)
        self.list_rag_results.clear()
        if hits:
            for h in hits:
                self.list_rag_results.addItem(f"[{h.get('score', 0):.2f} · {h.get('kind', '')}] {h.get('text', '')}")
        else:
            self.list_rag_results.addItem("Nenhuma memória vetorial compatível encontrada ainda.")

    def _on_forge_module_now(self):
        hint = self.txt_forge_hint.text().strip()
        self.txt_forge_hint.clear()

        def _job():
            self.app.forge_module_now(goal_hint=hint, allow_llm=True)

        threading.Thread(target=_job, daemon=True).start()
        QMessageBox.information(
            self,
            "SelfModuleForge",
            "O pet começou a escrever, validar na Sandbox AST e testar seu novo módulo de aprendizado!\n"
            "Em instantes ele aparecerá na lista abaixo.",
        )

    def _on_view_forged_source(self):
        it = self.list_forged_modules.currentItem()
        if not it:
            return
        slug = it.data(Qt.UserRole)
        if not slug:
            return
        src = self.app.module_forge.read_module_source(str(slug))
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Código do Módulo: {slug}")
        dlg.resize(620, 440)
        v = QVBoxLayout(dlg)
        ed = QPlainTextEdit(src or "(arquivo vazio)")
        ed.setReadOnly(True)
        v.addWidget(ed)
        b_ok = QPushButton("Fechar")
        b_ok.clicked.connect(dlg.accept)
        v.addWidget(b_ok)
        dlg.exec()

    def _on_toggle_forged_module(self):
        it = self.list_forged_modules.currentItem()
        if not it:
            return
        slug = it.data(Qt.UserRole)
        if not slug or slug not in self.app.module_forge.modules:
            return
        cur = bool(self.app.module_forge.modules[slug].get("active", False))
        self.app.module_forge.toggle_module(str(slug), not cur)
        self._refresh_brain_tab()

    def _on_delete_forged_module(self):
        it = self.list_forged_modules.currentItem()
        if not it:
            return
        slug = it.data(Qt.UserRole)
        if not slug:
            return
        self.app.module_forge.delete_module(str(slug))
        self.app.cognitive.forged_modules_count = len(self.app.module_forge.modules)
        self._refresh_brain_tab()

    def _consolidate_now(self):
        res = self.app.consolidate_brain_now()
        dream = res.get("dream") or {}
        d_txt = f"\n\n🌙 Sonho gerado: {dream.get('title', '')}\n{dream.get('story', '')}" if dream.get("story") else ""
        QMessageBox.information(
            self,
            "Sonho & Consolidação Sináptica v7",
            f"Sono #{res['consolidations']} concluído!\nQI atual: {res['iq']}/600 ({res['stage']}).{d_txt}",
        )
        self.refresh_header()
        self._refresh_brain_tab()

    def _evolve_now(self):
        res = self.app.periodic_evolve()
        if res:
            QMessageBox.information(
                self,
                "Evolução Neural v7",
                f"Ciclo #{res['evolution_cycles']} concluído e salvo com backup!\n"
                f"QI: {res['iq']}/600 ({res['stage']}) · DNA: {res['dna']}",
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
