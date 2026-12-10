from __future__ import annotations

import math
import random
import time

QUIZ_BANK: list[dict] = [
    {"q": "Quantos neurônios tem o Super Cérebro v4 do Pestinha+?", "opts": ["144", "470", "1.340", "50"], "ans": 2, "tag": "pet"},
    {"q": "Qual região do cérebro ajuda a consolidar memórias durante o sono?", "opts": ["Hipocampo", "Cotovelo", "Joystick", "Pixel"], "ans": 0, "tag": "ciencia"},
    {"q": "O que o atalho Ctrl+S faz na maioria dos editores?", "opts": ["Desliga o PC", "Salva o arquivo", "Solta fogos", "Abre café"], "ans": 1, "tag": "tech"},
    {"q": "Qual neurotransmissor está ligado à recompensa e motivação?", "opts": ["Dopamina", "Cafeína pura", "Bluetooth", "Pixalina"], "ans": 0, "tag": "ciencia"},
    {"q": "Na mitologia nórdica, quem é o sábio conselheiro da fonte do conhecimento?", "opts": ["Mimir", "Loki", "Fenrir", "Heimdall"], "ans": 0, "tag": "pet"},
    {"q": "Em Python, qual estrutura guarda pares chave → valor?", "opts": ["list", "dict", "tuple", "set"], "ans": 1, "tag": "tech"},
    {"q": "Qual planeta é conhecido como Planeta Vermelho?", "opts": ["Vênus", "Marte", "Saturno", "Mercúrio"], "ans": 1, "tag": "geral"},
    {"q": "O que significa HTTP 404?", "opts": ["Café pronto", "Não encontrado", "Tudo certo", "Servidor dormindo"], "ans": 1, "tag": "tech"},
    {"q": "Quantos bits formam 1 byte?", "opts": ["4", "8", "16", "32"], "ans": 1, "tag": "tech"},
    {"q": "Qual animal dorme em pé e consegue correr muito rápido?", "opts": ["Cavalo", "Pinguim", "Polvo", "Tartaruga"], "ans": 0, "tag": "geral"},
    {"q": "Qual é a técnica Pomodoro clássica de foco?", "opts": ["25 min foco + 5 min pausa", "4h sem piscar", "5 min foco + 50 min soneca", "1 min de cada"], "ans": 0, "tag": "rotina"},
    {"q": "Qual linguagem roda o núcleo neural compartilhado do Pestinha+?", "opts": ["Python", "COBOL", "Assembly puro", "Brainfuck"], "ans": 0, "tag": "pet"},
    {"q": "Qual é a estrela mais próxima da Terra?", "opts": ["Sirius", "Sol", "Proxima Centauri", "Polaris"], "ans": 1, "tag": "geral"},
    {"q": "O que significa a sigla RAM?", "opts": ["Random Access Memory", "Rapid Animal Mode", "Read All Memes", "Run Always Max"], "ans": 0, "tag": "tech"},
    {"q": "Qual oceano é o maior da Terra?", "opts": ["Atlântico", "Índico", "Pacífico", "Ártico"], "ans": 2, "tag": "geral"},
    {"q": "Em redes neurais biológicas, como se chama a conexão entre neurônios?", "opts": ["Sinapse", "Cabo HDMI", "Parafuso", "Wi-Fi"], "ans": 0, "tag": "ciencia"},
    {"q": "Qual atalho fecha uma aba no navegador?", "opts": ["Ctrl+W", "Ctrl+Z", "Ctrl+B", "Alt+Tab"], "ans": 0, "tag": "tech"},
    {"q": "Qual gás as plantas absorvem principalmente na fotossíntese?", "opts": ["CO2", "Hélio", "Neônio", "Argônio"], "ans": 0, "tag": "ciencia"},
    {"q": "Quantos lados tem um hexágono?", "opts": ["5", "6", "7", "8"], "ans": 1, "tag": "geral"},
    {"q": "O que significa GPL-3.0?", "opts": ["Licença de software livre", "Formato de imagem", "Tipo de bateria", "Modelo de monitor"], "ans": 0, "tag": "tech"},
    {"q": "Qual desses pets do Pestinha+ é o 'coach exagerado de mentoria fictícia'?", "opts": ["Jorge", "Presidente", "Luna", "Mimir"], "ans": 0, "tag": "pet"},
    {"q": "Qual é a capital do Japão?", "opts": ["Kyoto", "Osaka", "Tóquio", "Sapporo"], "ans": 2, "tag": "geral"},
    {"q": "Em programação, o que é um 'bug'?", "opts": ["Um erro no código", "Um acessório de chapéu", "Um arquivo de áudio", "Um monitor 4K"], "ans": 0, "tag": "tech"},
    {"q": "Quantas horas tem um dia terrestre aproximado?", "opts": ["12", "24", "36", "48"], "ans": 1, "tag": "geral"},
    {"q": "Qual instrumento mede a temperatura?", "opts": ["Termômetro", "Barômetro", "Velocímetro", "Compasso"], "ans": 0, "tag": "ciencia"},
    {"q": "O que acontece no cérebro do Pestinha+ quando ele dorme?", "opts": ["Apaga tudo", "Consolida memórias e sinapses", "Muda de cor para sempre", "Desinstala jogos"], "ans": 1, "tag": "pet"},
    {"q": "Qual número binário representa 5 em decimal?", "opts": ["101", "110", "100", "111"], "ans": 0, "tag": "tech"},
    {"q": "Qual fruta é famosa na lenda da gravidade de Newton?", "opts": ["Maçã", "Abacaxi", "Melancia", "Uva"], "ans": 0, "tag": "ciencia"},
    {"q": "Quantos corações tem um polvo?", "opts": ["1", "2", "3", "5"], "ans": 2, "tag": "ciencia"},
    {"q": "Qual país inventou o papel?", "opts": ["China", "Brasil", "Grécia", "Egito"], "ans": 0, "tag": "geral"},
    {"q": "Qual desses pets do Pestinha+ é um guaxinim que ama pizza e D&D, mas detesta pudim?", "opts": ["Palacio Corleone", "Dokkie", "Lupy", "Luke"], "ans": 0, "tag": "pet"},
    {"q": "Qual pet do Pestinha+ tem juba ciano neon e adora sintetizadores e beats?", "opts": ["Delphy", "Lupy", "Mimir", "Dokkie"], "ans": 1, "tag": "pet"},
    {"q": "Qual pet do Pestinha+ é um husky azul famoso por ser o maior Good Boy da tela?", "opts": ["Jorge", "Palacio Corleone", "Dokkie", "Presidente"], "ans": 2, "tag": "pet"},
    {"q": "Qual pet do Pestinha+ é uma raposa grafite e creme que manda bem na cozinha e na impressão 3D?", "opts": ["Luna", "Delphy", "Lupy", "Palacio Corleone"], "ans": 1, "tag": "pet"},
    {"q": "Qual pet do Pestinha+ é um Dutch Angel Dragon azul-celeste com asas plumadas que ama abraços?", "opts": ["Luke", "Mimir", "Jorge", "Dokkie"], "ans": 0, "tag": "pet"},
]

MOVES = ("pedra", "papel", "tesoura")
BEATS = {"pedra": "tesoura", "papel": "pedra", "tesoura": "papel"}
LOSES_TO = {v: k for k, v in BEATS.items()}


class BugHuntModel:
    def __init__(self, width: float = 800.0, height: float = 600.0, duration_s: float = 30.0):
        self.width = max(240.0, float(width))
        self.height = max(240.0, float(height))
        self.duration_s = max(10.0, float(duration_s))
        self.elapsed = 0.0
        self.score = 0
        self.caught = 0
        self.combo = 0
        self.max_combo = 0
        self.bugs: list[dict] = []
        self._next_id = 1
        self._spawn_cd = 0.2
        self.pet_x = self.width * 0.5
        self.pet_y = self.height * 0.5
        self.finished = False
        self._spawn_bug()
        self._spawn_bug()

    def _spawn_bug(self):
        roll = random.random()
        if roll < 0.16:
            kind, pts, radius, speed = "dourado", 30, 22.0, 210.0
        elif roll < 0.42:
            kind, pts, radius, speed = "glitch", 20, 20.0, 260.0
        else:
            kind, pts, radius, speed = "mosca", 10, 24.0, 150.0
        ang = random.uniform(0, math.tau)
        margin = 50.0
        self.bugs.append({
            "id": self._next_id,
            "kind": kind,
            "points": pts,
            "r": radius,
            "x": random.uniform(margin, self.width - margin),
            "y": random.uniform(margin, self.height - margin),
            "vx": math.cos(ang) * speed,
            "vy": math.sin(ang) * speed,
            "wobble": random.uniform(0, math.tau),
        })
        self._next_id += 1

    def step(self, dt: float):
        if self.finished:
            return
        dt = max(0.001, min(0.1, float(dt)))
        self.elapsed += dt
        if self.elapsed >= self.duration_s:
            self.finished = True
            return
        self._spawn_cd -= dt
        if self._spawn_cd <= 0.0 and len(self.bugs) < 8:
            self._spawn_bug()
            self._spawn_cd = random.uniform(0.9, 1.7)
        margin = 30.0
        for b in self.bugs:
            b["wobble"] += dt * 7.0
            b["x"] += (b["vx"] + math.sin(b["wobble"]) * 35.0) * dt
            b["y"] += (b["vy"] + math.cos(b["wobble"]) * 35.0) * dt
            if b["x"] < margin:
                b["x"] = margin
                b["vx"] = abs(b["vx"])
            elif b["x"] > self.width - margin:
                b["x"] = self.width - margin
                b["vx"] = -abs(b["vx"])
            if b["y"] < margin:
                b["y"] = margin
                b["vy"] = abs(b["vy"])
            elif b["y"] > self.height - margin:
                b["y"] = self.height - margin
                b["vy"] = -abs(b["vy"])
        if self.bugs:
            nearest = min(self.bugs, key=lambda b: math.hypot(b["x"] - self.pet_x, b["y"] - self.pet_y))
            dx = nearest["x"] - self.pet_x
            dy = nearest["y"] - self.pet_y
            dist = math.hypot(dx, dy)
            if dist > 4.0:
                step_d = min(dist, 220.0 * dt)
                self.pet_x += (dx / dist) * step_d
                self.pet_y += (dy / dist) * step_d

    def tap(self, x: float, y: float, hit_pad: float = 18.0) -> dict | None:
        if self.finished:
            return None
        for idx, b in enumerate(self.bugs):
            if math.hypot(b["x"] - x, b["y"] - y) <= b["r"] + hit_pad:
                hit = self.bugs.pop(idx)
                self.caught += 1
                self.combo += 1
                self.max_combo = max(self.max_combo, self.combo)
                pts = hit["points"] + min(25, (self.combo - 1) * 5)
                self.score += pts
                if len(self.bugs) < 3:
                    self._spawn_bug()
                return {"hit": True, "kind": hit["kind"], "points": pts, "combo": self.combo, "x": hit["x"], "y": hit["y"]}
        self.combo = 0
        return None

    def time_left(self) -> float:
        return max(0.0, self.duration_s - self.elapsed)


class JokenpoModel:
    def __init__(self, cheat_chance: float = 0.28):
        self.cheat_chance = max(0.0, min(0.85, float(cheat_chance)))
        self.wins = 0
        self.losses = 0
        self.draws = 0
        self.cheats_caught = 0
        self.last_round: dict | None = None

    def play(self, player_move: str, force_cheat: bool | None = None) -> dict:
        pm = (player_move or "").strip().lower()
        if pm not in MOVES:
            raise ValueError("Jogada inválida")
        pet_move = random.choice(MOVES)
        cheated = False
        original_pet_move = pet_move
        if BEATS[pm] == pet_move:
            should_cheat = force_cheat if force_cheat is not None else (random.random() < self.cheat_chance)
            if should_cheat:
                pet_move = LOSES_TO[pm]
                cheated = True
        if pm == pet_move:
            outcome = "empate"
            self.draws += 1
            xp = 6
            msg = f"Empate! Nós dois jogamos {pm}. Mentes sincronizadas!"
        elif BEATS[pm] == pet_move:
            outcome = "vitoria"
            self.wins += 1
            xp = 18
            msg = f"NÃÃÃO! Você ganhou com {pm} contra meu {pet_move}! Exijo revanche!"
        else:
            outcome = "derrota"
            self.losses += 1
            xp = 4
            if cheated:
                msg = f"Hehe! Eu tinha jogado {original_pet_move}... cof cof... quer dizer, {pet_move}! Ganhei!"
            else:
                msg = f"HA! Meu {pet_move} venceu seu {pm}! Respeita as 100 mil sinapses!"
        self.last_round = {
            "player": pm,
            "pet": pet_move,
            "original_pet": original_pet_move,
            "outcome": outcome,
            "cheated": cheated,
            "caught": False,
            "xp": xp,
            "message": msg,
            "score": {"wins": self.wins, "losses": self.losses, "draws": self.draws, "cheats_caught": self.cheats_caught},
        }
        return dict(self.last_round)

    def catch_cheat(self) -> dict:
        if not self.last_round:
            return {"ok": False, "xp": 0, "message": "Jogue uma rodada primeiro!"}
        if self.last_round.get("caught"):
            return {"ok": False, "xp": 0, "message": "Você já me pegou nessa rodada!"}
        if self.last_round.get("cheated"):
            self.last_round["caught"] = True
            self.cheats_caught += 1
            self.losses = max(0, self.losses - 1)
            self.wins += 1
            return {
                "ok": True,
                "xp": 35,
                "cheats_caught": self.cheats_caught,
                "message": "AI! PEGO NO FLAGRA! Tá bom, eu troquei na cara dura... toma +35 XP de indenização!",
            }
        return {
            "ok": False,
            "xp": 0,
            "message": "Ei! Dessa vez eu joguei limpo, juro pelos meus circuitos!",
        }


class QuizReflexModel:
    def __init__(self):
        self.current_question: dict | None = None
        self.correct_count = 0
        self.streak = 0
        self.best_reflex_ms: int | None = None
        self._reflex_ready_at: float | None = None
        self._used_indices: list[int] = []

    def next_question(self) -> dict:
        if len(self._used_indices) >= len(QUIZ_BANK):
            self._used_indices.clear()
        choices = [i for i in range(len(QUIZ_BANK)) if i not in self._used_indices]
        idx = random.choice(choices)
        self._used_indices.append(idx)
        item = QUIZ_BANK[idx]
        self.current_question = dict(item)
        return {"question": item["q"], "options": list(item["opts"]), "tag": item["tag"]}

    def answer(self, option_index: int) -> dict:
        if self.current_question is None:
            return {"ok": False, "correct": False, "xp": 0, "message": "Peça uma pergunta primeiro!"}
        ans = int(self.current_question["ans"])
        correct = int(option_index) == ans
        correct_text = self.current_question["opts"][ans]
        self.current_question = None
        if correct:
            self.correct_count += 1
            self.streak += 1
            xp = 15 + min(20, (self.streak - 1) * 5)
            msg = f"Na mosca! Sequência de {self.streak} acertos (+{xp} XP)!"
        else:
            self.streak = 0
            xp = 3
            msg = f"Quase! A resposta certa era '{correct_text}'. Meus neurônios anotaram essa!"
        return {
            "ok": True,
            "correct": correct,
            "correct_answer": correct_text,
            "xp": xp,
            "streak": self.streak,
            "total_correct": self.correct_count,
            "message": msg,
        }

    def arm_reflex(self, delay_s: float | None = None) -> float:
        wait = random.uniform(1.2, 3.2) if delay_s is None else max(0.0, float(delay_s))
        self._reflex_ready_at = time.monotonic() + wait
        return wait

    def tap_reflex(self, now: float | None = None) -> dict:
        if self._reflex_ready_at is None:
            return {"ok": False, "status": "idle", "message": "Inicie o desafio de reflexo primeiro."}
        t = time.monotonic() if now is None else float(now)
        delta = t - self._reflex_ready_at
        self._reflex_ready_at = None
        if delta < 0:
            return {"ok": False, "status": "early", "ms": 0, "xp": 0, "message": "Queimou a largada! Espere o sinal verde!"}
        ms = max(1, int(round(delta * 1000.0)))
        new_record = self.best_reflex_ms is None or ms < self.best_reflex_ms
        if new_record:
            self.best_reflex_ms = ms
        xp = 25 if ms < 260 else 15 if ms < 420 else 8
        tier = "Reflexo Ninja!" if ms < 260 else "Muito rápido!" if ms < 420 else "Bom reflexo!"
        return {
            "ok": True,
            "status": "hit",
            "ms": ms,
            "best_ms": self.best_reflex_ms,
            "new_record": new_record,
            "xp": xp,
            "message": f"{ms} ms — {tier} (+{xp} XP)",
        }
