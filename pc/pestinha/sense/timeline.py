from ..log import log
import csv
import time
from collections import Counter
from datetime import datetime, timedelta

COLUMNS = [
    "inicio", "dia_semana", "minuto_do_dia", "atividade", "ausente", "ocioso",
    "digitando", "trocas_app", "sessao_min", "interacoes", "emocao",
]

MIN_SECONDS = 30.0
MAX_RETENTION_DAYS = 90
PRUNE_TRIGGER_ROWS = 25_000


class TimelineRecorder:
    def __init__(self, path, coletando=lambda: True):
        self.path = path
        self.coletando = coletando
        self._pruned_once = False
        self._start_minute()

    def _prune_old_rows(self):
        self._pruned_once = True
        try:
            if not self.path.is_file():
                return
            with open(self.path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
            if len(lines) <= PRUNE_TRIGGER_ROWS:
                return
            cutoff = (datetime.now() - timedelta(days=MAX_RETENTION_DAYS)).isoformat(timespec="minutes")
            header = lines[0] if lines else ",".join(COLUMNS)
            kept = [header] + [ln for ln in lines[1:] if ln.split(",", 1)[0] >= cutoff]
            tmp = self.path.with_name(self.path.name + ".prune.tmp")
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write("\n".join(kept) + "\n")
            tmp.replace(self.path)
        except OSError:
            pass

    def discard(self):
        self._start_minute()
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass

    def _start_minute(self):
        now = datetime.now()
        self.minute = now.replace(second=0, microsecond=0)
        self.activity = Counter()
        self.emotion = Counter()
        self.seconds = 0.0
        self.away = self.idle = self.typing = 0.0
        self.switches = 0
        self.interactions = 0.0
        self.session_seconds = 0.0
        self.last = time.monotonic()


    def observe(self, activity, idle_seconds, events, session_seconds, typing):
        now = time.monotonic()
        dt = min(5.0, max(0.0, now - self.last))
        self.last = now

        if datetime.now().replace(second=0, microsecond=0) != self.minute:
            self.flush()
            self._start_minute()
            return

        self.seconds += dt
        self.activity[activity] += dt
        if activity == "AWAY":
            self.away += dt
        if idle_seconds > 5.0:
            self.idle += dt
        if typing:
            self.typing += dt
        self.switches += events.count("APP_CHANGED")
        self.session_seconds = session_seconds

    def note_emotion(self, emotion, dt):
        if self.coletando():
            self.emotion[emotion] += dt

    def note_interaction(self, amount=1.0):
        if self.coletando():
            self.interactions += amount


    def flush(self):
        if self.seconds < MIN_SECONDS or not self.activity:
            return
        s = self.seconds
        row = [
            self.minute.isoformat(timespec="minutes"),
            self.minute.weekday(),
            self.minute.hour * 60 + self.minute.minute,
            self.activity.most_common(1)[0][0],
            round(self.away / s, 3),
            round(self.idle / s, 3),
            round(self.typing / s, 3),
            self.switches,
            round(self.session_seconds / 60.0, 1),
            round(self.interactions, 1),
            self.emotion.most_common(1)[0][0] if self.emotion else "",
        ]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if not self._pruned_once:
                self._prune_old_rows()
            new = not self.path.exists()
            with open(self.path, "a", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                if new:
                    writer.writerow(COLUMNS)
                writer.writerow(row)
        except OSError as error:
            log(f"[timeline] não gravou: {error}")

    def close(self):
        self.flush()
        self._start_minute()


def count_rows(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return max(0, sum(1 for _ in f) - 1)
    except OSError:
        return 0
