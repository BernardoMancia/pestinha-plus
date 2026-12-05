import math
import time

from .. import plataforma
from ..mathutil import clamp

ACTIVITY_APPS = {
    "PROGRAMMING": {"code", "visual studio code", "devenv", "pycharm64", "pycharm", "xcode",
                    "claude", "codex"},
    "DESIGNING": {"fusion360", "fusion"},
    "GAMING": {"valorant", "cs2", "csgo"},
    "BROWSING": {"chrome", "google chrome", "chromium", "firefox", "msedge", "microsoft edge", "opera",
                 "brave", "brave browser", "safari"},
    "SOCIAL": {"discord", "teams", "microsoft teams", "whatsapp"},
    "MUSIC": {"spotify"},
}

ACTIVITY_CHANNEL = {
    "PROGRAMMING": "WORK",
    "DESIGNING": "WORK",
    "GAMING": "PLAY",
    "MUSIC": "SOUND",
    "SOCIAL": "SOCIAL",
    "BROWSING": "WEB",
}


def get_idle_seconds():
    return plataforma.ocioso_segundos()


def get_active_app():
    return plataforma.processo_ativo()


def detect_activity(app, idle_seconds, away_after):
    if idle_seconds >= away_after:
        return "AWAY"
    nome = app.lower()
    if nome.endswith(".exe"):
        nome = nome[:-4]
    for activity, apps in ACTIVITY_APPS.items():
        if nome in apps:
            return activity
    return "IDLE"


def is_fullscreen():
    return plataforma.tela_cheia()


def list_windows(exclude, escala=1.0):
    return plataforma.janelas_visiveis(exclude, escala)


def foreground_rect(escala=1.0):
    return plataforma.retangulo_ativo(escala)


class ActivityTracker:

    def __init__(self):
        self.app = None
        self.activity = "IDLE"
        self.session_start = time.monotonic()

    def observe(self, app, activity):
        events = []
        if self.app is not None:
            if activity != self.activity:
                if activity == "AWAY":
                    events.append("USER_LEFT")
                elif self.activity == "AWAY":
                    events.append("USER_RETURNED")
                    self.session_start = time.monotonic()
                else:
                    events.append("ACTIVITY_CHANGED")
            if app != self.app and activity != "AWAY":
                events.append("APP_CHANGED")
        self.app = app
        self.activity = activity
        return events

    @property
    def session_seconds(self):
        return time.monotonic() - self.session_start


class ComputerSenses:

    PULSE_TAU = {"MOTION": 2.0, "NOVELTY": 3.0, "POKE": 1.5, "DISMISS": 6.0, "THROW": 2.0, "IMPACT": 4.0,
                 "TOY_TAKEN": 4.0}

    def __init__(self):
        self.pulse = {name: 0.0 for name in self.PULSE_TAU}
        self.level = {"WORK": 0.0, "PLAY": 0.0, "SOUND": 0.0, "SOCIAL": 0.0, "WEB": 0.0}
        self.typing = 0.0
        self.drag = 0.0
        self.dragging = False
        self.caress = 0.0
        self.last = time.monotonic()

    def kick(self, channel, amount):
        self.pulse[channel] = min(1.0, self.pulse[channel] + amount)

    def on_events(self, events):
        for e in events:
            if e == "APP_CHANGED":
                self.kick("MOTION", 0.75)
            elif e in ("ACTIVITY_CHANGED", "USER_RETURNED"):
                self.kick("NOVELTY", 1.0)

    def poke(self):
        self.kick("POKE", 0.8)

    def set_dragging(self, dragging):
        self.dragging = dragging

    def dismissed(self):
        self.kick("DISMISS", 0.7)

    def thrown(self, strength):
        self.kick("THROW", 0.4 + 0.5 * strength)

    def impact(self, strength):
        self.kick("IMPACT", 0.5 * strength)

    def update(self, activity, idle_seconds, drives, caressing=False, mouse_moving=False,
               audio_level=0.0, audio_beat=0.0):
        now = time.monotonic()
        dt = clamp(now - self.last, 0.0, 1.0)
        self.last = now

        for name, tau in self.PULSE_TAU.items():
            self.pulse[name] *= math.exp(-dt / tau)

        active = ACTIVITY_CHANNEL.get(activity)
        aud = clamp(float(audio_level or 0.0))
        beat = clamp(float(audio_beat or 0.0))
        for name in self.level:
            if name == "SOUND":
                target = max(1.0 if active == "SOUND" else 0.0, aud)
                tau = 0.45 if target >= self.level[name] else 1.8
            else:
                target = 1.0 if name == active else 0.0
                tau = 3.0
            self.level[name] += (target - self.level[name]) * (1.0 - math.exp(-dt / tau))

        if beat > 0.35:
            self.pulse["NOVELTY"] = min(1.0, max(self.pulse["NOVELTY"], beat * 0.35))

        typing_now = 1.0 if idle_seconds < 0.3 and not mouse_moving and not caressing else 0.0
        self.typing += (typing_now - self.typing) * (1.0 - math.exp(-dt / 2.0))

        drag_now = 1.0 if self.dragging else 0.0
        self.drag += (drag_now - self.drag) * (1.0 - math.exp(-dt / 0.7))

        caress_now = 1.0 if caressing else 0.0
        self.caress += (caress_now - self.caress) * (1.0 - math.exp(-dt / 0.8))

        intensities = dict(self.level)
        intensities.update(self.pulse)
        intensities["TYPING"] = self.typing
        intensities["DRAG"] = self.drag
        intensities["CARESS"] = self.caress
        intensities["SILENCE"] = clamp((idle_seconds - 5.0) / 60.0)
        intensities.update(drives)
        return intensities
