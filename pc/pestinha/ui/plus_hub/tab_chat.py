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
        self.cmb_local_profile.addItem("Selecionar perfil local leve recomendado...", "")
        for prof in LOCAL_MODEL_PROFILES:
            self.cmb_local_profile.addItem(prof["label"], prof["id"])
        self.cmb_local_profile.currentIndexChanged.connect(self._on_local_profile_selected)

        row_loc = QHBoxLayout()
        btn_discover = QPushButton("Detectar modelos locais")
        btn_discover.clicked.connect(self._discover_local_models)
        btn_bench = QPushButton("Testar latência (ms)")
        btn_bench.clicked.connect(self._benchmark_local_model)
        btn_save_ai = QPushButton("Salvar Configuração de IA")
        btn_save_ai.setProperty("primary", True)
        btn_save_ai.clicked.connect(self._save_ai_config)
        row_loc.addWidget(btn_discover)
        row_loc.addWidget(btn_bench)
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
        lay.addLayout(row_send)
        return w

    def _on_local_profile_selected(self, idx: int):
        mid = self.cmb_local_profile.itemData(idx)
        if not mid:
            return
        self.txt_ollama_model.setText(str(mid))
        idx_mode = self.cmb_ai_mode.findData("ollama")
        if idx_mode >= 0:
            self.cmb_ai_mode.setCurrentIndex(idx_mode)

    def _discover_local_models(self):
        url = self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL
        self.lbl_local_status.setText(f"Procurando modelos locais em {url}...")

        def _work():
            self.local_models_found.emit(discover_local_models(url))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_models_found(self, res: dict):
        if res.get("ok"):
            mods = res.get("models") or []
            if mods:
                self.txt_ollama_model.setText(mods[0])
                self.lbl_local_status.setText(
                    f"Conectado ({res['latency_ms']} ms) · {len(mods)} modelo(s): {', '.join(mods[:6])}"
                )
            else:
                self.lbl_local_status.setText(f"Servidor respondeu ({res['latency_ms']} ms), mas nenhum modelo está instalado ainda.")
        else:
            self.lbl_local_status.setText(f"Servidor local indisponível em {res.get('url', '')} ({res.get('error', '')}).")

    def _benchmark_local_model(self):
        cfg = {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }
        self.lbl_local_status.setText("Medindo latência do modelo...")

        def _work():
            self.local_bench_done.emit(benchmark_local_model(cfg))

        threading.Thread(target=_work, daemon=True).start()

    def _on_local_bench_done(self, res: dict):
        if res.get("ok"):
            self.lbl_local_status.setText(f"Benchmark OK: {res['latency_ms']} ms · Resposta: {res['reply']}")
        else:
            self.lbl_local_status.setText(f"Benchmark falhou: {res.get('error', '')}")

    def _save_ai_config(self):
        cfg = {
            "mode": self.cmb_ai_mode.currentData(),
            "gemini_api_key": self.txt_gemini_key.text().strip(),
            "gemini_model": self.txt_gemini_model.text().strip() or DEFAULT_GEMINI_MODEL,
            "ollama_url": self.txt_ollama_url.text().strip() or DEFAULT_OLLAMA_URL,
            "ollama_model": self.txt_ollama_model.text().strip() or DEFAULT_OLLAMA_MODEL,
        }
        self.chat_session.update_config(cfg)
        write_json(self.app.paths.ai_config, protect_ai_config(cfg))
        QMessageBox.information(self, "Chat IA", "Configuração salva com chave protegida localmente (DPAPI).")

    def _send_chat(self):
        msg = self.txt_chat_msg.text().strip()
        if not msg:
            return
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

        def worker():
            try:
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
                )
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
        self.app.sound.play("caress")
        self.refresh_header()
