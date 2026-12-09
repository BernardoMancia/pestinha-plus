from __future__ import annotations

import threading

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core.ai_chat import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_URL,
    LOCAL_MODEL_PROFILES,
    benchmark_local_model,
    discover_local_models,
)
from ...plataforma.secret_store import protect_ai_config
from ...store import write_json


class ChatTabMixin:
    def _build_chat_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)

        g_cfg = QGroupBox("Configuração do Chat (100% Opcional — Offline por padrão)")
        cf = QFormLayout(g_cfg)
        self.cmb_ai_mode = QComboBox()
        self.cmb_ai_mode.addItem("Offline (Personalidade e emoção local — sem internet)", "off")
        self.cmb_ai_mode.addItem("Gemini API (chave própria do usuário)", "gemini")
        self.cmb_ai_mode.addItem("Ollama / Servidor Local OpenAI-compatível", "ollama")
        self.txt_gemini_key = QLineEdit()
        self.txt_gemini_key.setEchoMode(QLineEdit.Password)
        self.txt_gemini_key.setPlaceholderText("Cole sua Gemini API Key (salva só localmente em memory/)")
        self.txt_gemini_model = QLineEdit(DEFAULT_GEMINI_MODEL)
        self.txt_ollama_url = QLineEdit(DEFAULT_OLLAMA_URL)
        self.txt_ollama_model = QLineEdit(DEFAULT_OLLAMA_MODEL)

        cfg = self.chat_session.config
        idx = self.cmb_ai_mode.findData(cfg["mode"])
        if idx >= 0:
            self.cmb_ai_mode.setCurrentIndex(idx)
        self.txt_gemini_key.setText(cfg["gemini_api_key"])
        self.txt_gemini_model.setText(cfg["gemini_model"])
        self.txt_ollama_url.setText(cfg["ollama_url"])
        self.txt_ollama_model.setText(cfg["ollama_model"])

        self.cmb_local_profile = QComboBox()
        self._rebuild_local_model_combo()
        self.cmb_local_profile.currentIndexChanged.connect(self._on_local_profile_selected)

        row_loc = QHBoxLayout()
        self.btn_discover_local = QPushButton("Detectar modelos locais")
        self.btn_discover_local.clicked.connect(self._discover_local_models)
        self.btn_bench_local = QPushButton("Testar latência (ms)")
        self.btn_bench_local.clicked.connect(self._benchmark_local_model)
        btn_save_ai = QPushButton("Salvar Configuração de IA")
        btn_save_ai.setProperty("primary", True)
        btn_save_ai.clicked.connect(self._save_ai_config)
        row_loc.addWidget(self.btn_discover_local)
        row_loc.addWidget(self.btn_bench_local)
        row_loc.addWidget(btn_save_ai)

        self.lbl_local_status = QLabel("Modelos locais leves (Ollama / LM Studio) são 100% opcionais; Offline funciona sem instalar nada.")
        self.lbl_local_status.setWordWrap(True)

        cf.addRow("Provedor:", self.cmb_ai_mode)
        cf.addRow("Gemini API Key:", self.txt_gemini_key)
        cf.addRow("Modelo Gemini:", self.txt_gemini_model)
        cf.addRow("Perfis locais leves:", self.cmb_local_profile)
        cf.addRow("URL Ollama/Local:", self.txt_ollama_url)
        cf.addRow("Modelo Local:", self.txt_ollama_model)
        cf.addRow(row_loc)
        cf.addRow(self.lbl_local_status)
        lay.addWidget(g_cfg)

        self.txt_chat_log = QPlainTextEdit()
        self.txt_chat_log.setReadOnly(True)
        lay.addWidget(self.txt_chat_log, 1)

        row_send = QHBoxLayout()
        self.txt_chat_msg = QLineEdit()
        self.txt_chat_msg.setPlaceholderText(f"Converse com {self.app.nome}...")
        self.txt_chat_msg.returnPressed.connect(self._send_chat)
        row_send.addWidget(self.txt_chat_msg, 1)
        self.btn_chat_send = QPushButton("Enviar")
        self.btn_chat_send.setProperty("primary", True)
        self.btn_chat_send.clicked.connect(self._send_chat)
        row_send.addWidget(self.btn_chat_send)
        b_ch_mic = QPushButton("🎙️")
        b_ch_mic.setToolTip("Ativar / Desativar escuta do microfone")
        b_ch_mic.clicked.connect(self._chat_toggle_mic)
        b_ch_meme = QPushButton("🎨 Meme")
        b_ch_meme.clicked.connect(self._chat_send_meme)
        b_ch_free = QPushButton("✨ Livre")
        b_ch_free.clicked.connect(self._chat_trigger_free)
        row_send.addWidget(b_ch_mic)
        row_send.addWidget(b_ch_meme)
        row_send.addWidget(b_ch_free)
        lay.addLayout(row_send)
        return w

    def _rebuild_local_model_combo(self, installed_models: list[str] | None = None):
        self.cmb_local_profile.blockSignals(True)
        try:
            self.cmb_local_profile.clear()
            self.cmb_local_profile.addItem("Selecionar modelo instalado ou perfil leve...", "")
            seen = set()
            for model_name in (installed_models or []):
                clean = str(model_name or "").strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    self.cmb_local_profile.addItem(f"Instalado (Local): {clean}", clean)
            for prof in LOCAL_MODEL_PROFILES:
                self.cmb_local_profile.addItem(prof["label"], prof["id"])
        finally:
            self.cmb_local_profile.blockSignals(False)

    def _set_local_ai_buttons_enabled(self, enabled: bool):
        if hasattr(self, "btn_discover_local"):
            self.btn_discover_local.setEnabled(enabled)
        if hasattr(self, "btn_bench_local"):
            self.btn_bench_local.setEnabled(enabled)

    def _current_ai_config(self) -> dict:
        return {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }

    def _sync_chat_session_config(self) -> dict:
        cfg = self._current_ai_config()
        self.chat_session.update_config(cfg)
        if hasattr(self.app, "hybrid_cortex"):
            self.app.hybrid_cortex.configure_ai(
                enabled=cfg.get("mode") == "ollama",
                ollama_url=cfg.get("ollama_url", ""),
                chat_model=cfg.get("ollama_model", ""),
            )
        return cfg

    def _on_local_profile_selected(self, idx: int):
        mid = self.cmb_local_profile.itemData(idx)
        if not mid:
            return
        self.txt_ollama_model.setText(str(mid))
        idx_mode = self.cmb_ai_mode.findData("ollama")
        if idx_mode >= 0:
            self.cmb_ai_mode.setCurrentIndex(idx_mode)
        self._sync_chat_session_config()

    def _discover_local_models(self):
        url = self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL
        self._set_local_ai_buttons_enabled(False)
        self.lbl_local_status.setText(
            f"Procurando modelos locais em {url} (se o Ollama estiver fechado, iniciar com GPU leva ~15-25s na 1ª vez)..."
        )

        def _work():
            self.local_models_found.emit(discover_local_models(url))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_models_found(self, res: dict):
        self._set_local_ai_buttons_enabled(True)
        if res.get("ok"):
            found_url = str(res.get("url") or "").strip()
            if found_url and found_url != self.txt_ollama_url.text().strip():
                self.txt_ollama_url.setText(found_url)
            mods = res.get("chat_models") or res.get("models") or []
            embeds = res.get("embed_models") or []
            self._rebuild_local_model_combo(mods)
            prefix = "Ollama iniciado automaticamente · " if res.get("auto_started") else ""
            if mods:
                current = self.txt_ollama_model.text().strip()
                chosen = current if current in mods else mods[0]
                self.txt_ollama_model.setText(chosen)
                if self.cmb_ai_mode.currentData() == "off":
                    idx_mode = self.cmb_ai_mode.findData("ollama")
                    if idx_mode >= 0:
                        self.cmb_ai_mode.setCurrentIndex(idx_mode)
                self._sync_chat_session_config()
                embed_note = f" · {len(embeds)} de embedding ignorado(s)" if embeds else ""
                self.lbl_local_status.setText(
                    f"{prefix}Conectado ({res['latency_ms']} ms) · {len(mods)} modelo(s) de chat: {', '.join(mods[:6])}{embed_note}"
                )
            elif embeds:
                self.lbl_local_status.setText(
                    f"{prefix}Servidor ativo ({res['latency_ms']} ms), mas só há modelo(s) de embedding ({', '.join(embeds[:3])}). "
                    "Baixe um modelo de chat: ollama pull qwen2.5:1.5b"
                )
            else:
                self.lbl_local_status.setText(
                    f"{prefix}Servidor respondeu ({res['latency_ms']} ms), mas nenhum modelo está instalado ainda. "
                    "Execute: ollama pull qwen2.5:1.5b"
                )
        else:
            err = str(res.get("error") or "").strip() or f"Servidor local indisponível em {res.get('url', '')}."
            self.lbl_local_status.setText(err)

    def _benchmark_local_model(self):
        cfg = self._current_ai_config()
        mode = cfg["mode"]
        self._set_local_ai_buttons_enabled(False)
        if mode == "ollama":
            self.lbl_local_status.setText(
                "Medindo latência do modelo local (a 1ª carga na GPU/RAM pode levar ~30-60s; depois fica instantâneo)..."
            )
        elif mode == "gemini":
            self.lbl_local_status.setText("Medindo latência da Gemini API...")
        else:
            self.lbl_local_status.setText("Medindo latência do Super Cérebro Offline...")

        def _work():
            self.local_bench_done.emit(benchmark_local_model(cfg))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_bench_done(self, res: dict):
        self._set_local_ai_buttons_enabled(True)
        if res.get("ok"):
            found_url = str(res.get("resolved_url") or "").strip()
            if found_url and found_url != self.txt_ollama_url.text().strip():
                self.txt_ollama_url.setText(found_url)
            used_model = str(res.get("resolved_model") or "").strip()
            switched = ""
            if res.get("provider") == "ollama" and used_model and used_model != self.txt_ollama_model.text().strip():
                self.txt_ollama_model.setText(used_model)
                switched = f" · modelo ajustado para {used_model}"
            self._sync_chat_session_config()
            started = "Ollama iniciado · " if res.get("auto_started") else ""
            prov = str(res.get("provider") or "local")
            self.lbl_local_status.setText(
                f"{started}Benchmark OK ({prov}{switched}): {res['latency_ms']} ms · Resposta: {res['reply']}"
            )
        else:
            self.lbl_local_status.setText(f"Benchmark falhou: {res.get('error', '')}")

    def _save_ai_config(self):
        cfg = self._sync_chat_session_config()
        write_json(self.app.paths.ai_config, protect_ai_config(cfg))
        QMessageBox.information(self, "Chat IA", "Configuração salva com chave protegida localmente (DPAPI).")

    def _send_chat(self):
        msg = self.txt_chat_msg.text().strip()
        if not msg:
            return
        self._sync_chat_session_config()
        self.txt_chat_msg.clear()
        self.txt_chat_log.appendPlainText(f"Você: {msg}")
        self.btn_chat_send.setEnabled(False)
        state = {
            "emotion": self.app.pet_state.emotion,
            "energy": self.app.drives.energy,
            "hunger": self.app.care.hunger,
            "context": self.app.activity,
            "level": self.app.progression.level,
        }
        pet_id = self.app.pet_id
        pet_name = self.app.nome
        desc = self.app.pet_def.get("descricao", "")
        phrases = self.app.pet_def.get("frases")
        learned_facts = self.app.cognitive.extract_facts_from_text(msg)
        matched_trick = self.app.cognitive.match_trick(msg)
        include_mem = bool(self.app.perms.get("enviar_memorias_nuvem", False))
        cog_snap = self.app.cognitive
        self_id = getattr(self.app, "self_identity", None)
        hyb = getattr(self.app, "hybrid_cortex", None)

        def worker():
            try:
                rag_hits = hyb.retrieve_semantic(msg, top_k=4) if hyb is not None else []
                res = self.chat_session.send(
                    pet_id,
                    pet_name,
                    msg,
                    state=state,
                    description=desc,
                    custom_phrases=phrases,
                    cognitive=cog_snap,
                    include_memories=include_mem,
                    mutate_cognitive=False,
                    self_identity=self_id,
                    rag_memories=rag_hits,
                )
                if hyb is not None:
                    hyb.remember_semantic(f"Chat humano: {msg}", kind="chat", tags="conversa")
                if matched_trick is not None and not res.get("triggered_action"):
                    res["triggered_action"] = matched_trick["action"]
                if res.get("provider") == "offline":
                    if learned_facts:
                        k, v = learned_facts[0]
                        if k == "apelido":
                            res["reply"] = f"Prazer oficial, {v}! Gravei seu nome no meu hipocampo!"
                        else:
                            res["reply"] = f"Anotado no meu hipocampo: você curte '{v}'! Vou lembrar disso."
                    elif matched_trick is not None:
                        res["reply"] = matched_trick["response"]
            except Exception as exc:
                res = {
                    "reply": "Ops, tive um soluço nas sinapses agora. Tenta mandar de novo!",
                    "provider": "offline",
                    "fallback_reason": str(exc),
                    "triggered_action": matched_trick["action"] if matched_trick else None,
                }
            self.chat_reply_ready.emit(res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_chat_reply(self, res: dict):
        self.btn_chat_send.setEnabled(True)
        tag = f" [{res.get('provider', 'offline')}]"
        self.txt_chat_log.appendPlainText(f"{self.app.nome}{tag}: {res.get('reply', '')}")
        if res.get("fallback_reason"):
            self.txt_chat_log.appendPlainText(f"  ↳ {res['fallback_reason']}")
        if res.get("triggered_action"):
            self.app.execute_trick_action(res["triggered_action"])
        self.app.cognitive.observe_interaction("chat", reward=0.3)
        self.app.record_plus_event("chat", detail="Conversou no Chat")
        reply_txt = str(res.get("reply", "") or "").strip()
        if reply_txt and hasattr(self.app, "voice_engine") and self.app.voice_engine.enabled:
            self.app.voice_engine.speak(reply_txt, emotion=self.app.pet_state.emotion, delivery="normal")
        self.app.sound.play("caress")
        self.refresh_header()

    def _chat_toggle_mic(self):
        if not hasattr(self.app, "mic_listener"):
            return
        if self.app.mic_listener.enabled:
            self.app.mic_listener.stop()
            self.txt_chat_log.appendPlainText("🎙️ Microfone desligado.")
        else:
            ok = self.app.mic_listener.start()
            self.txt_chat_log.appendPlainText("🎙️ Microfone ativo!" if ok else "🎙️ Microfone indisponível neste dispositivo.")

    def _chat_send_meme(self):
        spec = self.app.meme_engine.generate_contextual_meme(
            emotion=self.app.pet_state.emotion,
            activity=self.app.activity,
            pet_name=self.app.nome,
            owner_name=self.app.owner_name(),
        )
        self.app.present_meme(spec)
        self.txt_chat_log.appendPlainText(f"🎨 {self.app.nome} enviou um meme: {spec.get('title', 'Meme')}")

    def _chat_trigger_free(self):
        self.app.trigger_free_expression_now(user_request="Invente algo livre e divertido agora para o chat!")
        self.txt_chat_log.appendPlainText(f"✨ {self.app.nome} está bolando uma expressão 100% livre...")
