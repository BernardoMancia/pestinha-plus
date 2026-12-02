from ..log import log
import json
import math
import random
import time
from datetime import datetime

from ..store import append_line, read_json, read_lines, write_json, write_lines

ACTIONS = ["meme", "foto", "bilhete", "atravessar", "nada"]
CORNER_ACTIONS = ["meme_canto", "bilhete_canto", "nada"]

PRIOR = 0.1
PRIOR_WEIGHT = 2.0
GLOBAL_WEIGHT = 3.0
RECENCY_HALF_LIFE = 150
MAX_COUNT = 40
KEEP_EPISODES = 500
CASTIGO_VALENCIA = -0.8


def _sem_nan(valor):
    raise ValueError(f"constante não permitida: {valor}")


def _episodio_valido(ep):
    if not isinstance(ep, dict) or not isinstance(ep.get("contexto"), str) or not ep.get("acao"):
        return False
    if not isinstance(ep.get("acao"), str):
        return False
    v = ep.get("valencia")
    return type(v) in (int, float) and math.isfinite(v) and -1.0 <= v <= 1.0


def _estatistica_valida(par):
    n, media = par
    if type(n) not in (int, float) or type(media) not in (int, float):
        raise ValueError("estatística com tipo errado")
    n, media = float(n), float(media)
    if not (math.isfinite(n) and math.isfinite(media)) or n < 0 or not -1.0 <= media <= 1.0:
        raise ValueError("estatística inválida")
    return [n, media]


def _tabela_valida(bruta, por_contexto):
    if not isinstance(bruta, dict):
        return {}
    out = {}
    try:
        if por_contexto:
            for ctx, acoes in bruta.items():
                if isinstance(ctx, str) and isinstance(acoes, dict):
                    out[ctx] = {a: _estatistica_valida(v) for a, v in acoes.items() if isinstance(a, str)}
        else:
            out = {a: _estatistica_valida(v) for a, v in bruta.items() if isinstance(a, str)}
    except (TypeError, ValueError):
        return {}
    return out


def dismiss_valence(elapsed, patience=30.0):
    return -0.8 + 0.6 * min(elapsed / patience, 1.0)


class EpisodicMemory:
    def __init__(self, episodes_path, prefs_path):
        self.episodes_path = episodes_path
        self.prefs_path = prefs_path
        self.open = []
        self.recent = []
        self.table = {}
        self.totals = {}
        self.last_choice = None
        self.ultima_acao = None
        self._contador = 0


    @staticmethod
    def context(activity, emotion):
        return f"{activity}|{emotion}"

    def estimate(self, ctx, action):
        n, mean = self.table.get(ctx, {}).get(action, [0, 0.0])
        gn, gmean = self.totals.get(action, [0, 0.0])
        base = (PRIOR * PRIOR_WEIGHT + gmean * min(gn, GLOBAL_WEIGHT)) / (PRIOR_WEIGHT + min(gn, GLOBAL_WEIGHT))
        return (n * mean + GLOBAL_WEIGHT * base) / (n + GLOBAL_WEIGHT)

    def choose(self, ctx, allowed, epsilon):
        if not allowed:
            return None
        if random.random() < epsilon:
            action = random.choice(allowed)
            self.last_choice = (ctx, action, "explorando")
            return action
        scored = sorted(((self.estimate(ctx, a), a) for a in allowed), reverse=True)
        best = scored[0][0]
        ties = [a for score, a in scored if score >= best - 1e-9]
        action = random.choice(ties)
        self.last_choice = (ctx, action, f"melhor estimativa {best:+.2f}")
        return action


    def start(self, ctx, action, thing=None):
        self._contador += 1
        episode = {
            "id": f"{time.time_ns()}-{self._contador}",
            "quando": datetime.now().isoformat(timespec="seconds"),
            "contexto": ctx,
            "acao": action,
            "inicio": time.monotonic(),
            "thing": thing,
            "carinho": False,
        }
        self.open.append(episode)
        self.ultima_acao = episode
        return episode

    def punir(self, now, janela):
        ep = self.ultima_acao
        if ep is None or now - ep["inicio"] > janela or ep["acao"] == "nada":
            return None
        self.ultima_acao = None
        if any(aberto is ep for aberto in self.open):
            self._resolve(ep, "castigo logo depois", CASTIGO_VALENCIA)
        else:
            self._revisar(ep["id"], "castigo logo depois", CASTIGO_VALENCIA)
        return ep["acao"]

    def _revisar(self, ep_id, result, valence):
        record = next((r for r in self.recent if r.get("id") == ep_id), None)
        if record is None:
            return
        antigo = record["valencia"]
        record["resultado"], record["valencia"] = result, round(valence, 3)
        for stats in (self.table.setdefault(record["contexto"], {}).setdefault(record["acao"], [1, antigo]),
                      self.totals.setdefault(record["acao"], [1, antigo])):
            stats[1] += (valence - antigo) / max(stats[0], 1)
        if self.episodes_path.exists():
            linhas = []
            for line in read_lines(self.episodes_path):
                try:
                    r = json.loads(line, parse_constant=_sem_nan)
                except ValueError:
                    linhas.append(line)
                    continue
                if isinstance(r, dict) and r.get("id") == ep_id:
                    r["resultado"], r["valencia"] = result, round(valence, 3)
                    line = json.dumps(r, ensure_ascii=False)
                linhas.append(line)
            try:
                write_lines(self.episodes_path, linhas)
            except OSError as error:
                log(f"[memória] não revisou o episódio: {error}")
        log(f"[memória] {record['contexto']} -> {record['acao']}: revisado, {result} ({valence:+.2f})")

    def on_dismiss(self, thing, elapsed, patience):
        for ep in list(self.open):
            if ep["thing"] is thing:
                valence = dismiss_valence(elapsed, patience)
                self._resolve(ep, f"dispensado em {elapsed:.1f} s", valence)

    def on_interaction(self):
        for ep in self.open:
            ep["carinho"] = True

    def tick(self, now, keep_ok, window):
        for ep in list(self.open):
            age = now - ep["inicio"]
            bonus = 0.3 if ep["carinho"] else 0.0
            if ep["thing"] is not None:
                if age >= keep_ok:
                    self._resolve(ep, f"ficou na tela {age:.0f} s", 0.3 + bonus)
            elif age >= window:
                result = "você deu atenção depois" if ep["carinho"] else "nada aconteceu"
                self._resolve(ep, result, 0.5 if ep["carinho"] else 0.0)

    def deslocar(self, segundos):
        for ep in self.open:
            ep["inicio"] += segundos
        if self.ultima_acao is not None and not any(ep is self.ultima_acao for ep in self.open):
            self.ultima_acao["inicio"] += segundos

    def drop_open_things(self):
        for ep in list(self.open):
            if ep["thing"] is not None:
                self._resolve(ep, "limpo pela bandeja", -0.1)

    def _resolve(self, ep, result, valence):
        self.open.remove(ep)
        record = {
            "id": ep.get("id"),
            "quando": ep["quando"],
            "contexto": ep["contexto"],
            "acao": ep["acao"],
            "resultado": result,
            "valencia": round(valence, 3),
        }
        self.recent.append(record)
        self.recent = self.recent[-KEEP_EPISODES:]
        self._learn(record["contexto"], record["acao"], valence)
        try:
            append_line(self.episodes_path, json.dumps(record, ensure_ascii=False))
        except OSError as error:
            log(f"[memória] não gravou o episódio: {error}")
        log(f"[memória] {record['contexto']} -> {record['acao']}: {result} ({valence:+.2f})")

    def _learn(self, ctx, action, valence):
        for stats in (self.table.setdefault(ctx, {}).setdefault(action, [0, 0.0]),
                      self.totals.setdefault(action, [0, 0.0])):
            stats[0] = min(stats[0] + 1, MAX_COUNT)
            stats[1] += (valence - stats[1]) / stats[0]


    def consolidate(self):
        episodes = self._read_episodes()
        if not episodes:
            return []
        table, totals = {}, {}
        newest = len(episodes)
        for i, ep in enumerate(episodes):
            w = 0.5 ** ((newest - 1 - i) / RECENCY_HALF_LIFE)
            for stats in (table.setdefault(ep["contexto"], {}).setdefault(ep["acao"], [0.0, 0.0]),
                          totals.setdefault(ep["acao"], [0.0, 0.0])):
                stats[0] += w
                stats[1] += w * ep["valencia"]
        self.table = {c: {a: [min(n, MAX_COUNT), s / n] for a, (n, s) in acts.items()} for c, acts in table.items()}
        self.totals = {a: [min(n, MAX_COUNT), s / n] for a, (n, s) in totals.items()}
        self._trim_file(episodes)
        self.save()
        return self.preferences()

    def preferences(self, top=6):
        rows = [(c, a, mean, n) for c, acts in self.table.items() for a, (n, mean) in acts.items() if n >= 1]
        return sorted(rows, key=lambda r: -abs(r[2]) * min(r[3], 5))[:top]

    def _read_episodes(self):
        if not self.episodes_path.exists():
            return list(self.recent)
        out = []
        for line in read_lines(self.episodes_path):
            try:
                registro = json.loads(line, parse_constant=_sem_nan)
            except ValueError:
                continue
            if _episodio_valido(registro):
                out.append(registro)
        return out

    def _trim_file(self, episodes):
        if len(episodes) <= KEEP_EPISODES:
            return
        write_lines(self.episodes_path, [json.dumps(ep, ensure_ascii=False) for ep in episodes[-KEEP_EPISODES:]])


    def save(self):
        data = {"tabela": self.table, "geral": self.totals, "saved_at": time.time()}
        try:
            write_json(self.prefs_path, data, indent=1)
        except OSError as error:
            log(f"[memória] não salvou as preferências: {error}")

    def load(self):
        data = read_json(self.prefs_path, default=None)
        if isinstance(data, dict):
            self.table = _tabela_valida(data.get("tabela"), por_contexto=True)
            self.totals = _tabela_valida(data.get("geral"), por_contexto=False)
        self.recent = self._read_episodes()[-KEEP_EPISODES:]
