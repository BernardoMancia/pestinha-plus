from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ... import config
from ...body.desenho_rosto import (
    ACESSORIOS,
    COR_PADRAO_ACESSORIO,
    aparencia_de,
    aparencia_para_dict,
)
from ...core.music_composer import MUSIC_STYLES
from ...core.progression import UNLOCKABLE_ACCESSORIES
from .styles import ACCESSORY_LABELS
from .widgets import PetPreviewWidget


class VisualAudioTabMixin:
    def _build_visual_audio_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)

        left = QVBoxLayout()
        self.preview = PetPreviewWidget(
            self.app.pet.aparencia,
            pet_id=self.app.pet_id,
            hd_art=self.app.pet.hd_art_enabled,
            art_dir=self.app.paths.art,
        )
        left.addWidget(self.preview, alignment=Qt.AlignCenter)

        self.chk_hd_art = QCheckBox("Arte HD detalhada com olhos animados")
        self.chk_hd_art.setChecked(bool(self.app.pet.hd_art_enabled))
        self.chk_hd_art.toggled.connect(self._on_hd_art_toggle)
        left.addWidget(self.chk_hd_art)

        self._ap_dict = aparencia_para_dict(self.app.pet.aparencia)
        g_col = QGroupBox("Cores do Pet")
        cl = QVBoxLayout(g_col)
        for key, label in [("moldura", "Moldura"), ("olho", "Olhos"), ("tela", "Tela"), ("casca", "Casca")]:
            btn = QPushButton(f"Cor: {label}")
            btn.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            cl.addWidget(btn)
        btn_reset = QPushButton("Restaurar Original")
        btn_reset.clicked.connect(self._reset_appearance)
        cl.addWidget(btn_reset)
        left.addWidget(g_col)

        g_sfx = QGroupBox("Áudio Retrô & Ambiente")
        sl = QVBoxLayout(g_sfx)
        self.chk_sound = QCheckBox("Ativar efeitos sonoros retrô (chiptune)")
        self.chk_sound.setChecked(self.app.sound.enabled)
        self.chk_sound.toggled.connect(self._on_sound_toggle)
        sl.addWidget(self.chk_sound)

        self.slider_vol = QSlider(Qt.Horizontal)
        self.slider_vol.setRange(0, 100)
        self.slider_vol.setValue(int(round(self.app.sound.volume * 100)))
        self.slider_vol.valueChanged.connect(self._on_volume_change)
        sl.addWidget(self.slider_vol)

        btn_test_sfx = QPushButton("Testar Som")
        btn_test_sfx.clicked.connect(lambda: self.app.sound.play("caress"))
        sl.addWidget(btn_test_sfx)

        self.chk_daynight = QCheckBox("Ciclo visual dia/noite sutil")
        self.chk_daynight.setChecked(bool(self.app.plus_prefs.get("day_night", True)))
        self.chk_daynight.toggled.connect(self._on_daynight_toggle)
        sl.addWidget(self.chk_daynight)
        left.addWidget(g_sfx)

        g_mob = QGroupBox("Mobilidade & Jetpack Voador")
        mbl = QVBoxLayout(g_mob)
        mob_row = QHBoxLayout()
        mob_row.addWidget(QLabel("Ritmo:"))
        self.cmb_mobility = QComboBox()
        for mk, ml in (("calmo", "Calmo"), ("ativo", "Ativo (Recomendado)"), ("hiperativo", "Hiperativo")):
            self.cmb_mobility.addItem(ml, mk)
        idx_m = self.cmb_mobility.findData(self.app.behavior.mobility_mode)
        if idx_m >= 0:
            self.cmb_mobility.setCurrentIndex(idx_m)
        self.cmb_mobility.currentIndexChanged.connect(self._on_mobility_changed)
        mob_row.addWidget(self.cmb_mobility, 1)
        mbl.addLayout(mob_row)

        self.bar_jetpack_fuel = QProgressBar()
        self.bar_jetpack_fuel.setRange(0, 100)
        self.bar_jetpack_fuel.setFormat("Combustível Jetpack: %p%")
        mbl.addWidget(self.bar_jetpack_fuel)

        jp_row = QHBoxLayout()
        self.btn_jetpack_toggle = QPushButton("Equipar Jetpack")
        self.btn_jetpack_toggle.clicked.connect(self._on_jetpack_toggle)
        btn_jetpack_fly = QPushButton("Decolar Agora! 🚀")
        btn_jetpack_fly.setProperty("primary", True)
        btn_jetpack_fly.clicked.connect(self._on_jetpack_fly)
        jp_row.addWidget(self.btn_jetpack_toggle)
        jp_row.addWidget(btn_jetpack_fly)
        mbl.addLayout(jp_row)
        left.addWidget(g_mob)
        lay.addLayout(left)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_host = QWidget()
        right_col = QVBoxLayout(right_host)
        right = QGroupBox("Acessórios Combináveis em Camadas")
        rl = QVBoxLayout(right)
        self._acc_checks: dict[str, QCheckBox] = {}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        il = QVBoxLayout(inner)
        for aid in ACESSORIOS:
            cb = QCheckBox(ACCESSORY_LABELS.get(aid, aid))
            cb.toggled.connect(lambda checked, a=aid: self._toggle_accessory(a, checked))
            self._acc_checks[aid] = cb
            il.addWidget(cb)
        il.addStretch(1)
        scroll.setWidget(inner)
        rl.addWidget(scroll)
        btn_apply_ap = QPushButton("Salvar Visual do Pet")
        btn_apply_ap.setProperty("primary", True)
        btn_apply_ap.clicked.connect(self._save_appearance)
        rl.addWidget(btn_apply_ap)
        right_col.addWidget(right, 1)

        g_ear = QGroupBox("Audição do Pet (Todas as Saídas de Áudio do PC)")
        el = QVBoxLayout(g_ear)
        self.chk_listen_audio = QCheckBox("Ouvir áudio de todas as saídas do computador (sem gravar/microfone)")
        self.chk_listen_audio.setChecked(bool(self.app.perms.get("ouvir_audio", True)))
        self.chk_listen_audio.toggled.connect(self._on_listen_audio_toggle)
        el.addWidget(self.chk_listen_audio)

        self.chk_audio_dance = QCheckBox("Balançar e soltar notas musicais no ritmo do áudio")
        self.chk_audio_dance.setChecked(bool(self.app.plus_prefs.get("audio_dance_react", True)))
        self.chk_audio_dance.toggled.connect(self._on_audio_dance_toggle)
        el.addWidget(self.chk_audio_dance)

        self.chk_audio_all = QCheckBox("Monitorar TODAS as saídas ativas automaticamente (recomendado)")
        self.chk_audio_all.setChecked(self.app.audio_analyzer.enabled_ids is None)
        self.chk_audio_all.toggled.connect(self._on_audio_all_toggle)
        el.addWidget(self.chk_audio_all)

        sens_row = QHBoxLayout()
        self.lbl_audio_sens = QLabel(f"Sensibilidade: {int(round(self.app.audio_analyzer.sensitivity * 100))}%")
        sens_row.addWidget(self.lbl_audio_sens)
        self.slider_audio_sens = QSlider(Qt.Horizontal)
        self.slider_audio_sens.setRange(25, 250)
        self.slider_audio_sens.setValue(int(round(self.app.audio_analyzer.sensitivity * 100)))
        self.slider_audio_sens.valueChanged.connect(self._on_audio_sens_change)
        sens_row.addWidget(self.slider_audio_sens, 1)
        el.addLayout(sens_row)

        self.bar_audio_level = QProgressBar()
        self.bar_audio_level.setRange(0, 100)
        self.bar_audio_level.setFormat("Áudio ouvido: %p%")
        el.addWidget(self.bar_audio_level)

        self.lbl_audio_live = QLabel("Aguardando leitura das saídas de áudio...")
        self.lbl_audio_live.setWordWrap(True)
        el.addWidget(self.lbl_audio_live)

        self.list_audio_outputs = QListWidget()
        self.list_audio_outputs.setMaximumHeight(125)
        self.list_audio_outputs.itemChanged.connect(self._on_audio_output_item_changed)
        el.addWidget(self.list_audio_outputs)

        self.lbl_media_live = QLabel("Mídia identificada: aguardando música, YouTube ou áudio...")
        self.lbl_media_live.setWordWrap(True)
        el.addWidget(self.lbl_media_live)

        aud_btns = QHBoxLayout()
        btn_rescan_aud = QPushButton("Reescanear saídas")
        btn_rescan_aud.clicked.connect(self._on_rescan_audio)
        aud_btns.addWidget(btn_rescan_aud)
        btn_comment_media = QPushButton("Comentar mídia agora")
        btn_comment_media.clicked.connect(self._on_comment_media_now)
        aud_btns.addWidget(btn_comment_media)
        el.addLayout(aud_btns)

        right_col.addWidget(g_ear, 1)

        g_voice = QGroupBox("Voz Emocional PT-BR (18 Emoções · Saída Ativa · Sussurro & Grito Seguro)")
        vl = QVBoxLayout(g_voice)
        row_v1 = QHBoxLayout()
        self.chk_voice_enabled = QCheckBox("Ativar Voz Emocional do Pet")
        self.chk_voice_enabled.setChecked(bool(self.app.voice_engine.enabled))
        self.chk_voice_enabled.toggled.connect(self._on_voice_enabled_toggle)
        row_v1.addWidget(self.chk_voice_enabled)
        row_v1.addWidget(QLabel("Motor:"))
        self.cmb_voice_engine = QComboBox()
        for vk, vlbl in (
            ("auto", "Automático (Piper → SAPI5 → Sintetizador)"),
            ("piper", "Piper Neural PT-BR (Offline)"),
            ("sapi5", "Windows SAPI5 PT-BR"),
            ("edge", "Edge Neural PT-BR (Online Opcional)"),
        ):
            self.cmb_voice_engine.addItem(vlbl, vk)
        iv = self.cmb_voice_engine.findData(self.app.voice_engine.engine_preference)
        if iv >= 0:
            self.cmb_voice_engine.setCurrentIndex(iv)
        self.cmb_voice_engine.currentIndexChanged.connect(self._on_voice_engine_changed)
        row_v1.addWidget(self.cmb_voice_engine, 1)
        vl.addLayout(row_v1)

        self.lbl_voice_output = QLabel("Saída ativa de voz: detectando...")
        self.lbl_voice_output.setWordWrap(True)
        vl.addWidget(self.lbl_voice_output)

        self.chk_voice_dyn_vol = QCheckBox("Permitir sussurrar/gritar ajustando volume (sempre restaura o volume exato após a fala)")
        self.chk_voice_dyn_vol.setChecked(bool(self.app.voice_engine.allow_dynamic_volume))
        self.chk_voice_dyn_vol.toggled.connect(self._on_voice_dyn_vol_toggle)
        vl.addWidget(self.chk_voice_dyn_vol)

        cap_row = QHBoxLayout()
        cur_cap = int(round(self.app.voice_engine.volume_guard.max_shout_cap * 100))
        self.lbl_shout_cap = QLabel(f"Teto seguro para gritos: {cur_cap}%")
        cap_row.addWidget(self.lbl_shout_cap)
        self.slider_shout_cap = QSlider(Qt.Horizontal)
        self.slider_shout_cap.setRange(50, 100)
        self.slider_shout_cap.setValue(cur_cap)
        self.slider_shout_cap.valueChanged.connect(self._on_shout_cap_changed)
        cap_row.addWidget(self.slider_shout_cap, 1)
        vl.addLayout(cap_row)

        vbtn_row = QHBoxLayout()
        b_v_norm = QPushButton("Testar Voz Normal")
        b_v_norm.clicked.connect(self._on_test_voice_normal)
        b_v_whisp = QPushButton("Testar Sussurro 🤫")
        b_v_whisp.clicked.connect(self._on_test_voice_whisper)
        b_v_shout = QPushButton("Testar Grito 📢")
        b_v_shout.clicked.connect(self._on_test_voice_shout)
        vbtn_row.addWidget(b_v_norm)
        vbtn_row.addWidget(b_v_whisp)
        vbtn_row.addWidget(b_v_shout)
        vl.addLayout(vbtn_row)
        right_col.addWidget(g_voice)

        g_mic = QGroupBox("Microfone & Escuta Local (VAD + Whisper Offline · Opt-in)")
        ml_mic = QVBoxLayout(g_mic)
        row_m1 = QHBoxLayout()
        self.chk_mic_enabled = QCheckBox("Ouvir meu Microfone")
        self.chk_mic_enabled.setChecked(bool(self.app.mic_listener.enabled))
        self.chk_mic_enabled.toggled.connect(self._on_mic_enabled_toggle)
        row_m1.addWidget(self.chk_mic_enabled)
        row_m1.addWidget(QLabel("Modo:"))
        self.cmb_mic_mode = QComboBox()
        for mk, mlbl in (
            ("wake_word", "Palavra de ativação (nome do pet)"),
            ("continuous", "Escuta contínua (VAD)"),
            ("push_to_talk", "Apertar para falar"),
        ):
            self.cmb_mic_mode.addItem(mlbl, mk)
        im = self.cmb_mic_mode.findData(self.app.mic_listener.mode)
        if im >= 0:
            self.cmb_mic_mode.setCurrentIndex(im)
        self.cmb_mic_mode.currentIndexChanged.connect(self._on_mic_mode_changed)
        row_m1.addWidget(self.cmb_mic_mode, 1)
        ml_mic.addLayout(row_m1)
        self.bar_mic_level = QProgressBar()
        self.bar_mic_level.setRange(0, 100)
        self.bar_mic_level.setFormat("Microfone: %p%")
        ml_mic.addWidget(self.bar_mic_level)
        right_col.addWidget(g_mic)

        g_mus = QGroupBox("Músico Polifônico & Reprodutor de Músicas Locais")
        msl = QVBoxLayout(g_mus)
        row_ms = QHBoxLayout()
        self.cmb_music_style = QComboBox()
        for sk, sinfo in MUSIC_STYLES.items():
            self.cmb_music_style.addItem(sinfo["nome"], sk)
        row_ms.addWidget(self.cmb_music_style, 1)
        b_comp = QPushButton("Compor & Tocar 🎹")
        b_comp.setProperty("primary", True)
        b_comp.clicked.connect(self._on_compose_music_now)
        b_stop_m = QPushButton("Parar ⏹")
        b_stop_m.clicked.connect(self._on_stop_music_now)
        row_ms.addWidget(b_comp)
        row_ms.addWidget(b_stop_m)
        msl.addLayout(row_ms)
        row_mf = QHBoxLayout()
        b_pick_m = QPushButton("Pasta de Músicas")
        b_pick_m.clicked.connect(self._on_pick_music_folder)
        b_play_loc = QPushButton("Tocar Música Local 🎵")
        b_play_loc.clicked.connect(self._on_play_local_music)
        row_mf.addWidget(b_pick_m)
        row_mf.addWidget(b_play_loc)
        msl.addLayout(row_mf)
        self.lbl_music_status = QLabel("Pronto para compor ou tocar suas músicas locais.")
        self.lbl_music_status.setWordWrap(True)
        msl.addWidget(self.lbl_music_status)
        right_col.addWidget(g_mus)

        right_scroll.setWidget(right_host)
        lay.addWidget(right_scroll, 1)
        return w

    def _refresh_visual_tab(self):
        prog = self.app.progression
        self._ap_dict = aparencia_para_dict(self.app.pet.aparencia)
        self.preview.set_aparencia(
            self.app.pet.aparencia,
            pet_id=self.app.pet_id,
            hd_art=self.app.pet.hd_art_enabled,
        )
        if hasattr(self, "chk_hd_art"):
            self.chk_hd_art.blockSignals(True)
            self.chk_hd_art.setChecked(bool(self.app.pet.hd_art_enabled))
            self.chk_hd_art.blockSignals(False)
        active_accs = set(self._ap_dict.get("acessorios", {}).keys())
        for aid, cb in self._acc_checks.items():
            unlocked = prog.is_accessory_unlocked(aid)
            label = ACCESSORY_LABELS.get(aid, aid)
            cb.setText(label if unlocked else f"🔒 {label} ({UNLOCKABLE_ACCESSORIES[aid]['requisito']})")
            cb.blockSignals(True)
            cb.setChecked(aid in active_accs)
            cb.blockSignals(False)
        if hasattr(self, "cmb_mobility"):
            idx_m = self.cmb_mobility.findData(self.app.behavior.mobility_mode)
            if idx_m >= 0:
                self.cmb_mobility.blockSignals(True)
                self.cmb_mobility.setCurrentIndex(idx_m)
                self.cmb_mobility.blockSignals(False)
        if hasattr(self, "bar_jetpack_fuel"):
            self.bar_jetpack_fuel.setValue(int(round(self.app.jetpack.fuel * 100)))
            self.btn_jetpack_toggle.setText("Tirar Jetpack" if self.app.has_jetpack() else "Equipar Jetpack")
        self._refresh_audio_panel()

    def _pick_color(self, key: str):
        cur = QColor(self._ap_dict.get(key, "#63e56f"))
        chosen = QColorDialog.getColor(cur, self, f"Escolher cor ({key})")
        if chosen.isValid():
            self._ap_dict[key] = chosen.name()
            self._update_appearance_preview()

    def _toggle_accessory(self, aid: str, checked: bool):
        accs = self._ap_dict.setdefault("acessorios", {})
        if checked:
            if not self.app.progression.is_accessory_unlocked(aid):
                cb = self._acc_checks[aid]
                cb.blockSignals(True)
                cb.setChecked(False)
                cb.blockSignals(False)
                req = UNLOCKABLE_ACCESSORIES[aid]["requisito"]
                QMessageBox.information(self, "Acessório bloqueado", f"Desbloqueie '{ACCESSORY_LABELS[aid]}': {req}")
                return
            accs[aid] = accs.get(aid) or COR_PADRAO_ACESSORIO.get(aid, "#ffffff")
        else:
            accs.pop(aid, None)
        self._update_appearance_preview()

    def _update_appearance_preview(self):
        ap = aparencia_de(self._ap_dict)
        self.preview.set_aparencia(ap)

    def _save_appearance(self):
        had_jp = self.app.has_jetpack()
        self.app.apply_custom_appearance(self._ap_dict)
        now_jp = self.app.has_jetpack()
        if hasattr(self.app, "inventory"):
            self.app.inventory.set_out("jetpack", now_jp, auto=False)
        if now_jp and not had_jp and hasattr(self.app, "trigger_jetpack_flight"):
            self.app.trigger_jetpack_flight(auto_equip=False)
        if len(self._ap_dict.get("acessorios", {})) >= 2:
            self.app.record_plus_event("layered_style", detail="Combinou múltiplos acessórios")
        self.app.sound.play("care")
        self.refresh_header()
        self._refresh_visual_tab()

    def _reset_appearance(self):
        pet_def = config.load_pet(self.app.paths, self.app.pet_id)
        self._ap_dict = aparencia_para_dict(aparencia_de(pet_def.get("aparencia")))
        self.app.apply_custom_appearance(self._ap_dict)
        self._refresh_visual_tab()

    def _on_hd_art_toggle(self, on: bool):
        self.app.set_hd_art(bool(on))
        self.preview.set_aparencia(self.app.pet.aparencia, pet_id=self.app.pet_id, hd_art=bool(on))

    def _on_comment_media_now(self):
        self._media_override_until = time.monotonic() + 6.0
        res = self.app.comment_current_media(force=True)
        if res and res.get("comment"):
            self.lbl_media_live.setText(f"Comentário: {res['comment']}")
        else:
            self.lbl_media_live.setText("Nenhuma música, YouTube ou áudio de mensagem ativo detectado agora.")

    def _on_sound_toggle(self, on: bool):
        self.app.sound.enabled = on
        self.app.plus_prefs["sound_enabled"] = on
        self.app.save_plus_state()

    def _schedule_visual_save(self):
        t = getattr(self, "_visual_save_timer", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self.app.save_plus_state)
            self._visual_save_timer = t
        t.start(300)

    def _on_volume_change(self, val: int):
        self.app.sound.set_volume(val / 100.0)
        self.app.plus_prefs["sound_volume"] = round(val / 100.0, 2)
        self._schedule_visual_save()

    def _on_daynight_toggle(self, on: bool):
        self.app.plus_prefs["day_night"] = on
        self.app.pet.day_night_enabled = on
        self.app.save_plus_state()

    def _on_mobility_changed(self, idx: int):
        mode = self.cmb_mobility.itemData(idx)
        if mode:
            self.app.set_mobility_mode(str(mode))

    def _on_jetpack_toggle(self):
        self.app.toggle_jetpack(launch=True)
        self._refresh_visual_tab()

    def _on_jetpack_fly(self):
        self.app.trigger_jetpack_flight(auto_equip=True)
        self.refresh_header()
        self._refresh_visual_tab()

    def _on_listen_audio_toggle(self, on: bool):
        self.app.apply_perms({**self.app.perms, "ouvir_audio": bool(on)})
        self._refresh_audio_panel()

    def _on_audio_dance_toggle(self, on: bool):
        self.app.set_audio_prefs(dance_react=bool(on))

    def _on_audio_sens_change(self, val: int):
        self.lbl_audio_sens.setText(f"Sensibilidade: {val}%")
        self.app.audio_analyzer.sensitivity = max(0.25, min(2.5, val / 100.0))
        self.app.plus_prefs["audio_sensitivity"] = round(self.app.audio_analyzer.sensitivity, 2)
        self._schedule_visual_save()

    def _on_audio_all_toggle(self, all_on: bool):
        if all_on:
            self.app.set_audio_prefs(selected_ids=None)
        else:
            st = self.app.audio_state()
            ids = [d["id"] for d in st.get("devices", []) if d.get("id")]
            self.app.set_audio_prefs(selected_ids=ids if ids else None)
        self._refresh_audio_panel()

    def _on_audio_output_item_changed(self, _item):
        if not hasattr(self, "list_audio_outputs"):
            return
        ids = []
        total = self.list_audio_outputs.count()
        for idx in range(total):
            it = self.list_audio_outputs.item(idx)
            if it.checkState() == Qt.Checked:
                did = it.data(Qt.UserRole)
                if did:
                    ids.append(str(did))
        if ids and len(ids) < total:
            self.chk_audio_all.blockSignals(True)
            self.chk_audio_all.setChecked(False)
            self.chk_audio_all.blockSignals(False)
            self.app.set_audio_prefs(selected_ids=ids)
        else:
            self.chk_audio_all.blockSignals(True)
            self.chk_audio_all.setChecked(True)
            self.chk_audio_all.blockSignals(False)
            self.app.set_audio_prefs(selected_ids=None)

    def _on_rescan_audio(self):
        self.app.refresh_audio_outputs()
        self._refresh_audio_panel()

    def _refresh_audio_panel(self):
        if not hasattr(self, "bar_audio_level"):
            return
        st = self.app.audio_state()
        lvl = int(round(st.get("level", 0.0) * 100))
        self.bar_audio_level.setValue(max(0, min(100, lvl)))
        devs = st.get("devices") or []
        on = bool(self.app.perms.get("ouvir_audio", True))
        self.chk_listen_audio.blockSignals(True)
        self.chk_listen_audio.setChecked(on)
        self.chk_listen_audio.blockSignals(False)
        if not on:
            self.lbl_audio_live.setText("Audição desligada. Marque acima para ouvir todas as saídas do PC.")
        elif not devs:
            self.lbl_audio_live.setText("Nenhuma saída de áudio ativa detectada no momento.")
        else:
            src = st.get("active_device") or "silêncio"
            bpm = st.get("bpm", 0.0)
            bpm_txt = f" · ~{int(round(bpm))} BPM" if bpm >= 45 else ""
            groove = int(round(st.get("groove", 0.0) * 100))
            self.lbl_audio_live.setText(
                f"{len(devs)} saídas monitoradas ({st.get('active_count', 0)} tocando) · "
                f"Fonte: {src} · Ritmo: {groove}%{bpm_txt}"
            )
        keys = [d["id"] for d in devs]
        self.list_audio_outputs.blockSignals(True)
        if keys != self._audio_dev_keys:
            self._audio_dev_keys = keys
            self.list_audio_outputs.clear()
            for d in devs:
                star = "★ " if d.get("is_default") else ""
                pct = int(round(d.get("level", 0.0) * 100))
                it = QListWidgetItem(f"{star}{d['name']} — {pct}%")
                it.setData(Qt.UserRole, d["id"])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if d.get("selected", True) else Qt.Unchecked)
                self.list_audio_outputs.addItem(it)
        else:
            for idx, d in enumerate(devs):
                it = self.list_audio_outputs.item(idx)
                if it is None:
                    continue
                star = "★ " if d.get("is_default") else ""
                pct = int(round(d.get("level", 0.0) * 100))
                tag = " ♫" if d.get("active") else ""
                it.setText(f"{star}{d['name']} — {pct}%{tag}")
                it.setCheckState(Qt.Checked if d.get("selected", True) else Qt.Unchecked)
        self.list_audio_outputs.blockSignals(False)
        if hasattr(self, "lbl_media_live") and time.monotonic() >= getattr(self, "_media_override_until", 0.0):
            ms = self.app.media_state()
            kind = ms.get("kind", "none")
            if kind == "music":
                title = ms.get("title") or "Música"
                artist = ms.get("artist") or ""
                pair = f"{title} — {artist}" if artist else title
                self.lbl_media_live.setText(f"🎵 Tocando música: {pair} ({ms.get('app', '')})")
            elif kind == "youtube_video":
                self.lbl_media_live.setText(f"▶ YouTube: {ms.get('title') or 'Vídeo em reprodução'}")
            elif kind == "whatsapp_audio":
                self.lbl_media_live.setText(f"💬 Áudio no WhatsApp ({int(ms.get('duration_s', 0))}s)")
            elif kind == "telegram_audio":
                self.lbl_media_live.setText(f"✈ Áudio no Telegram ({int(ms.get('duration_s', 0))}s)")
            elif kind == "voice_call":
                self.lbl_media_live.setText(f"🎧 Chamada de voz ({ms.get('app', '')})")
            else:
                self.lbl_media_live.setText("Mídia identificada: nenhuma música/vídeo/áudio de mensagem ativo agora.")
        if hasattr(self, "bar_jetpack_fuel"):
            self.bar_jetpack_fuel.setValue(int(round(self.app.jetpack.fuel * 100)))
            self.btn_jetpack_toggle.setText("Tirar Jetpack" if self.app.has_jetpack() else "Equipar Jetpack")
        if hasattr(self, "lbl_voice_output") and hasattr(self.app, "voice_engine"):
            vst = self.app.voice_engine.status()
            piper_tag = "Piper PT-BR pronto" if vst.get("piper_voice_ready") else "SAPI5/Sintetizador nativo"
            self.lbl_voice_output.setText(
                f"Saída ativa detectada: {vst.get('active_output', 'padrão')} · Motor: {vst.get('last_engine_used') or vst.get('engine_preference')} ({piper_tag})"
            )
        if hasattr(self, "bar_mic_level") and hasattr(self.app, "mic_listener"):
            ms = self.app.mic_listener.snapshot()
            self.bar_mic_level.setValue(int(round(max(0.0, min(1.0, float(ms.get("energy", 0.0)))) * 100)))
        if hasattr(self, "lbl_music_status") and hasattr(self.app, "music_player"):
            mst = self.app.music_player.status()
            if mst.get("playing"):
                self.lbl_music_status.setText(f"🎵 Tocando agora: {mst.get('title')} em {mst.get('output')}")
            else:
                cnt = int(mst.get("local_tracks_count", 0))
                fld = mst.get("music_folder") or "(nenhuma pasta escolhida)"
                self.lbl_music_status.setText(f"Pasta local: {fld} ({cnt} faixas)")

    def _on_voice_enabled_toggle(self, on: bool):
        self.app.voice_engine.enabled = bool(on)
        self.app.plus_prefs["voice_enabled"] = bool(on)
        self.app.save_plus_state()

    def _on_voice_engine_changed(self):
        eng = str(self.cmb_voice_engine.currentData() or "auto")
        self.app.voice_engine.engine_preference = eng
        self.app.plus_prefs["voice_engine"] = eng
        self.app.save_plus_state()

    def _on_voice_dyn_vol_toggle(self, on: bool):
        self.app.voice_engine.allow_dynamic_volume = bool(on)
        self.app.plus_prefs["voice_dynamic_volume"] = bool(on)
        self.app.save_plus_state()

    def _on_shout_cap_changed(self, val: int):
        self.lbl_shout_cap.setText(f"Teto seguro para gritos: {val}%")
        cap = max(0.5, min(1.0, val / 100.0))
        self.app.voice_engine.volume_guard.set_max_shout_cap(cap)
        self.app.plus_prefs["voice_max_shout_cap"] = round(cap, 2)
        self._schedule_visual_save()

    def _on_test_voice_normal(self):
        self.app.voice_engine.speak(
            f"Oi {self.app.owner_name() or 'amigo'}! Eu sou {self.app.nome} falando na sua saída de áudio ativa!",
            emotion=self.app.pet_state.emotion,
            delivery="normal",
            priority=True,
        )

    def _on_test_voice_whisper(self):
        self.app.voice_engine.speak(
            "Ei... psiu... estou sussurrando baixinho e já devolvo o volume ao normal!",
            emotion="envergonhado",
            delivery="whisper",
            priority=True,
        )

    def _on_test_voice_shout(self):
        self.app.voice_engine.speak(
            "UOUU!! ISSO É UM GRITO EMPOLGADO COM RESTAURAÇÃO AUTOMÁTICA DE VOLUME!",
            emotion="empolgado",
            delivery="shout",
            priority=True,
        )

    def _on_mic_enabled_toggle(self, on: bool):
        self.app.plus_prefs["mic_enabled"] = bool(on)
        if on:
            self.app.mic_listener.start()
        else:
            self.app.mic_listener.stop()
        self.app.save_plus_state()

    def _on_mic_mode_changed(self):
        mode = str(self.cmb_mic_mode.currentData() or "wake_word")
        self.app.mic_listener.set_mode(mode)
        self.app.plus_prefs["mic_mode"] = mode
        self.app.save_plus_state()

    def _on_compose_music_now(self):
        style = str(self.cmb_music_style.currentData() or "lofi")
        res = self.app.music_player.play_composed(style=style, mood=self.app.pet_state.emotion)
        self.app.record_plus_event("music_played", detail=res.get("title", style))
        self.app.pet.start_dance(min(5.0, float(res.get("duration_s", 4.0))))
        self._refresh_audio_panel()

    def _on_stop_music_now(self):
        self.app.music_player.stop()
        self._refresh_audio_panel()

    def _on_pick_music_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Escolher Pasta de Músicas")
        if folder:
            self.app.music_player.set_music_folder(folder)
            self.app.plus_prefs["music_folder"] = folder
            self.app.save_plus_state()
            self._refresh_audio_panel()

    def _on_play_local_music(self):
        res = self.app.music_player.play_local_file()
        if not res.get("ok"):
            QMessageBox.information(self, "Músicas Locais", res.get("message", "Escolha uma pasta com músicas primeiro."))
        else:
            self.app.record_plus_event("music_played", detail=res.get("title", "Música local"))
            self.app.pet.start_dance(5.0)
        self._refresh_audio_panel()
