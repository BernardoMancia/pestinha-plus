from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class FunComedyTabMixin:
    def _build_fun_comedy_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        lay = QVBoxLayout(w)

        g_com = QGroupBox("Motor de Comédia & Shows ao Vivo")
        cl = QVBoxLayout(g_com)
        self.lbl_comedy_out = QLabel("Toque em Piada, Horóscopo, Conselho ou Roleta da Zueira!")
        self.lbl_comedy_out.setWordWrap(True)
        cl.addWidget(self.lbl_comedy_out)
        r1 = QHBoxLayout()
        for label, fn in [
            ("Piada do Pet", self._on_joke),
            ("👍 Ri muito!", lambda: self._on_joke_vote(True)),
            ("👎 Sem graça", lambda: self._on_joke_vote(False)),
            ("Horóscopo Furado", self._on_horoscope),
            ("Conselho Absurdo", self._on_advice),
        ]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            r1.addWidget(b)
        cl.addLayout(r1)
        r2 = QHBoxLayout()
        btn_wheel = QPushButton("Girar Roleta da Zueira")
        btn_wheel.setProperty("primary", True)
        btn_wheel.clicked.connect(self._on_roulette)
        r2.addWidget(btn_wheel)
        for label, fn in [
            ("Show de Dança", self.app.trigger_dance),
            ("Modo Ninja", self.app.trigger_ninja),
            ("Drama de Novela", self.app.trigger_drama),
            ("Perseguir Cursor", self.app.trigger_cursor_chase),
        ]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            r2.addWidget(b)
        cl.addLayout(r2)
        lay.addWidget(g_com)

        g_free = QGroupBox("Expressão 100% Livre, Memes, GIFs & Desenhos ao Vivo")
        frl = QVBoxLayout(g_free)
        self.lbl_free_expr = QLabel("O pet pode criar memes, desenhos pixel-art, cartazes, histórias ou combos livres na hora!")
        self.lbl_free_expr.setWordWrap(True)
        frl.addWidget(self.lbl_free_expr)
        r_fr = QHBoxLayout()
        b_surp = QPushButton("Surpreenda-me (Ação Livre!) ✨")
        b_surp.setProperty("primary", True)
        b_surp.clicked.connect(self._on_surprise_free_action)
        b_meme = QPushButton("Mandar Meme Agora 🎨")
        b_meme.clicked.connect(self._on_send_meme_now)
        b_art = QPushButton("Desenhar Arte Agora 🖌️")
        b_art.clicked.connect(self._on_draw_art_now)
        b_gal = QPushButton("Pasta de Memes/GIFs 📁")
        b_gal.clicked.connect(self._on_pick_meme_gallery)
        r_fr.addWidget(b_surp)
        r_fr.addWidget(b_meme)
        r_fr.addWidget(b_art)
        r_fr.addWidget(b_gal)
        frl.addLayout(r_fr)
        lay.addWidget(g_free)

        g_games = QGroupBox("Mini-Games Rápidos & Transparentes")
        gl = QVBoxLayout(g_games)
        r_bug = QHBoxLayout()
        b_bug = QPushButton("Jogar Caça-Bugs Transparente na Tela")
        b_bug.setProperty("primary", True)
        b_bug.clicked.connect(self.app.open_bughunt)
        r_bug.addWidget(b_bug)
        b_sling = QPushButton("Jogar Estilingue Transparente HD")
        b_sling.clicked.connect(self.app.open_slingshot)
        r_bug.addWidget(b_sling)
        gl.addLayout(r_bug)

        self.lbl_jokenpo = QLabel("Jokenpô Trapaceiro: escolha sua jogada! (Fique de olho se o pet tentar roubar!)")
        self.lbl_jokenpo.setWordWrap(True)
        gl.addWidget(self.lbl_jokenpo)
        r_jk = QHBoxLayout()
        for mv in ("pedra", "papel", "tesoura"):
            b = QPushButton(mv.capitalize())
            b.clicked.connect(lambda _=False, m=mv: self._play_jokenpo(m))
            r_jk.addWidget(b)
        b_catch = QPushButton("Peguei no flagra!")
        b_catch.clicked.connect(self._catch_jokenpo_cheat)
        r_jk.addWidget(b_catch)
        gl.addLayout(r_jk)

        self.lbl_quiz = QLabel("Quiz & Reflexo: clique em 'Nova Pergunta' ou teste seu reflexo!")
        self.lbl_quiz.setWordWrap(True)
        gl.addWidget(self.lbl_quiz)
        r_qz_top = QHBoxLayout()
        b_qnext = QPushButton("Nova Pergunta do Quiz")
        b_qnext.clicked.connect(self._quiz_next)
        r_qz_top.addWidget(b_qnext)
        self.btn_reflex = QPushButton("Iniciar Desafio de Reflexo")
        self.btn_reflex.clicked.connect(self._reflex_click)
        r_qz_top.addWidget(self.btn_reflex)
        gl.addLayout(r_qz_top)
        self._quiz_btns: list[QPushButton] = []
        r_qopts = QHBoxLayout()
        for idx in range(4):
            b = QPushButton(f"Opção {idx + 1}")
            b.setEnabled(False)
            b.clicked.connect(lambda _=False, i=idx: self._quiz_answer(i))
            self._quiz_btns.append(b)
            r_qopts.addWidget(b)
        gl.addLayout(r_qopts)
        lay.addWidget(g_games)

        g_mis = QGroupBox("Missões Diárias Divertidas")
        ml = QVBoxLayout(g_mis)
        self.list_missions = QListWidget()
        self.list_missions.setMaximumHeight(110)
        ml.addWidget(self.list_missions)
        lay.addWidget(g_mis)

        self._reflex_armed = False
        scroll.setWidget(w)
        return scroll

    def _refresh_fun_tab(self):
        prog = self.app.progression
        if hasattr(self, "list_missions"):
            self.list_missions.clear()
            for m in prog.ensure_daily_missions():
                st = "✓" if m["done"] else f"{m['progress']}/{m['target']}"
                self.list_missions.addItem(f"[{st}] {m['titulo']} (+{m['xp']} XP) — {m['descricao']}")

    def _on_joke(self):
        res = self.app.trigger_joke()
        self.lbl_comedy_out.setText(f"[{res['estilo']}] {res['texto']}")
        self.refresh_header()
        self._refresh_fun_tab()

    def _on_joke_vote(self, liked: bool):
        self.app.give_joke_feedback(liked)
        self.lbl_comedy_out.setText(
            "Feedback registrado! Sinapses e Bandit UCB1 atualizados para o seu estilo de humor."
        )
        self.refresh_header()

    def _on_horoscope(self):
        self.lbl_comedy_out.setText(self.app.get_horoscope_text())

    def _on_advice(self):
        self.lbl_comedy_out.setText(self.app.get_advice_text())

    def _on_roulette(self):
        res = self.app.trigger_roulette()
        self.lbl_comedy_out.setText(f"ROLETA: {res['title']} — {res['message']}")
        self.refresh_header()
        self._refresh_fun_tab()

    def _play_jokenpo(self, move: str):
        res = self.app.jokenpo.play(move)
        self.app.record_plus_event("jokenpo", detail=f"Jokenpô ({res['outcome']})")
        self.app.cognitive.observe_interaction("jokenpo", reward=0.6 if res["outcome"] == "vitoria" else 0.2)
        if res["cheated"]:
            self.app.sound.play("cheat")
        elif res["outcome"] == "vitoria":
            self.app.sound.play("win")
        else:
            self.app.sound.play("poke")
        sc = res["score"]
        self.lbl_jokenpo.setText(
            f"Você: {res['player']} × Pet: {res['pet']} → {res['message']} "
            f"(Placar: {sc['wins']}V / {sc['losses']}D / {sc['draws']}E)"
        )
        self.refresh_header()
        self._refresh_fun_tab()

    def _catch_jokenpo_cheat(self):
        res = self.app.jokenpo.catch_cheat()
        if res["ok"]:
            self.app.record_plus_event("cheat_caught", detail="Pegou trapaça no Jokenpô")
            self.app.sound.play("achievement")
        self.lbl_jokenpo.setText(res["message"])
        self.refresh_header()
        self._refresh_fun_tab()

    def _quiz_next(self):
        q = self.app.quiz.next_question()
        self.lbl_quiz.setText(f"[{q['tag'].upper()}] {q['question']}")
        for idx, opt in enumerate(q["options"][:4]):
            self._quiz_btns[idx].setText(opt)
            self._quiz_btns[idx].setEnabled(True)

    def _quiz_answer(self, idx: int):
        res = self.app.quiz.answer(idx)
        for b in self._quiz_btns:
            b.setEnabled(False)
        if res.get("correct"):
            self.app.record_plus_event("quiz_ok", detail="Acertou Quiz")
            self.app.cognitive.observe_interaction("quiz", reward=0.8)
            self.app.sound.play("quiz_ok")
        self.lbl_quiz.setText(res["message"])
        self.refresh_header()
        self._refresh_fun_tab()

    def _reflex_click(self):
        if not self._reflex_armed:
            wait = self.app.quiz.arm_reflex()
            self._reflex_armed = True
            self.btn_reflex.setText("AGUARDE...")
            self.lbl_quiz.setText("Espere o botão ficar PRONTO e clique o mais rápido possível!")
            QTimer.singleShot(int(wait * 1000), self._reflex_ready)
        else:
            res = self.app.quiz.tap_reflex()
            self._reflex_armed = False
            self.btn_reflex.setText("Iniciar Desafio de Reflexo")
            if res.get("ok"):
                self.app.record_plus_event("reflex_ok", detail=f"Reflexo {res['ms']}ms")
                self.app.sound.play("quiz_ok")
            self.lbl_quiz.setText(res["message"])
            self.refresh_header()
            self._refresh_fun_tab()

    def _reflex_ready(self):
        if self._reflex_armed:
            self.btn_reflex.setText("CLIQUE AGORA! (VERDE)")

    def _on_surprise_free_action(self):
        self.app.trigger_free_expression_now(user_request="Faça algo totalmente livre, inesperado e criativo agora!")
        self.lbl_free_expr.setText("Córtex Híbrido criando uma ação 100% livre na hora...")

    def _on_send_meme_now(self):
        spec = self.app.meme_engine.generate_contextual_meme(
            emotion=self.app.pet_state.emotion,
            activity=self.app.activity,
            pet_name=self.app.nome,
            owner_name=self.app.owner_name(),
        )
        self.app.present_meme(spec)
        self.lbl_free_expr.setText(f"Meme enviado: {spec.get('title', 'Meme')} ({spec.get('template', '')})")

    def _on_draw_art_now(self):
        spec = self.app.meme_engine.generate_contextual_meme(
            emotion="inspirado",
            activity=self.app.activity,
            pet_name=self.app.nome,
            owner_name=self.app.owner_name(),
            template="pixel_art_canvas",
        )
        self.app.present_meme(spec)
        self.lbl_free_expr.setText(f"Desenho ao vivo exibido: {spec.get('title', 'Arte')}")

    def _on_pick_meme_gallery(self):
        folder = QFileDialog.getExistingDirectory(self, "Escolher Pasta de Memes / GIFs / Imagens")
        if folder:
            self.app.meme_engine.set_gallery_folder(folder)
            self.app.plus_prefs["meme_gallery_folder"] = folder
            self.app.save_plus_state()
            self.lbl_free_expr.setText(f"Galeria de memes configurada: {folder}")
