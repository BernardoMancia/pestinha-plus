import math
import random
import time

from PySide6.QtCore import QObject, Signal

from .. import config
from ..core.screens import clamp_point_to_screen, screen_for_point
from .objetos import ImageThing, NoteThing
from ..ajustes import TAMANHO_MEME as MEME_MAX, TAMANHO_MEME_CANTO as CORNER_MAX

CORNER_MARGIN = 18
SCREEN_EDGE_MARGIN = 14.0


class MischiefEngine(QObject):

    dismissed = Signal(object, float)

    def __init__(self, conteudo):
        super().__init__()
        self.things = []
        self.paths = conteudo
        self.notes = config.Notes(conteudo.notes)
        self.notes_sad = config.Notes(conteudo.notes_sad)


    def allowed(self, perms, prof, fullscreen):
        if not perms["ativo"] or not perms["travessuras"]:
            return False
        if fullscreen and not perms["tela_cheia"]:
            return False
        if not (perms["memes"] or perms["fotos"] or perms["bilhetes"]):
            return False
        return len(self.things) < prof["max_objects"]

    def available(self, emotion, perms, working=False):
        if emotion == "dormindo":
            return []
        if emotion == "triste":
            return ["bilhete_triste", "nada"] if perms["bilhetes"] and self.notes_sad.has_lines() else []
        if working:
            trabalho = perms["memes"] and bool(config.list_images(self.paths.memes_trabalho))
            return ["meme_trabalho", "nada"] if trabalho else []
        memes = perms["memes"] and config.meme_for(self.paths.memes, emotion) is not None
        notes = perms["bilhetes"] and bool(self.notes.lines or self.notes.pick())
        if emotion == "bravo":
            options = ((["meme_canto", "meme"] if memes else []) + (["bilhete_canto"] if notes else []))
            return options + ["nada"] if options else []
        photos = perms["fotos"] and config.random_photo(self.paths.fotos) is not None
        options = (["meme"] if memes else []) + (["foto"] if photos else []) + (["bilhete"] if notes else [])
        return options + ["atravessar", "nada"] if options else []

    def plan(self, action, emotion):
        if action in ("meme_canto", "bilhete_canto"):
            thing = self._make(action.split("_")[0], emotion, small=True)
            return ("corner", thing) if thing else None
        if action in ("meme", "meme_trabalho", "foto", "bilhete", "bilhete_triste"):
            thing = self._make(action, emotion, small=False)
            return ("deliver", thing) if thing else None
        if action == "atravessar":
            return ("cross", None)
        return None

    def _make(self, kind, emotion, small):
        if kind == "meme":
            path = config.meme_for(self.paths.memes, emotion)
            thing = ImageThing(path, CORNER_MAX if small else MEME_MAX) if path else None
        elif kind == "meme_trabalho":
            options = config.list_images(self.paths.memes_trabalho)
            thing = ImageThing(random.choice(options), MEME_MAX) if options else None
        elif kind == "foto":
            path = config.random_photo(self.paths.fotos)
            thing = ImageThing(path, MEME_MAX) if path else None
        else:
            notes = self.notes_sad if kind == "bilhete_triste" else self.notes
            text = notes.pick()
            thing = NoteThing(text, small=small) if text else None
        if thing is not None and not getattr(thing, "valida", True):
            thing.deleteLater()
            return None
        if thing is not None:
            thing.clicked.connect(self._on_click)
        return thing


    def show_in_corner(self, thing, bounds, cursor):
        left, top, right, bottom = bounds
        hw, hh = thing.width() / 2, thing.height() / 2
        corners = [
            clamp_point_to_screen(left + hw + CORNER_MARGIN, top + hh + CORNER_MARGIN, hw + CORNER_MARGIN, hh + CORNER_MARGIN, bounds),
            clamp_point_to_screen(right - hw - CORNER_MARGIN, top + hh + CORNER_MARGIN, hw + CORNER_MARGIN, hh + CORNER_MARGIN, bounds),
            clamp_point_to_screen(left + hw + CORNER_MARGIN, bottom - hh - CORNER_MARGIN, hw + CORNER_MARGIN, hh + CORNER_MARGIN, bounds),
            clamp_point_to_screen(right - hw - CORNER_MARGIN, bottom - hh - CORNER_MARGIN, hw + CORNER_MARGIN, hh + CORNER_MARGIN, bounds),
        ]
        free = [
            c for c in corners
            if all(math.hypot(c[0] - t.x, c[1] - t.y) > 80 for t in self.things)
            and math.hypot(c[0] - cursor[0], c[1] - cursor[1]) > 250
        ]
        if not free:
            thing.deleteLater()
            return False
        thing.place(*random.choice(free))
        self._add(thing)
        return True

    def clamp_to_screen(self, thing, bounds=None, screens=None, margin=SCREEN_EDGE_MARGIN):
        rect = None
        if bounds is not None:
            rect = bounds
        elif screens:
            rect = screen_for_point(thing.x, thing.y, screens)
        if rect is None:
            return
        hw = thing.width() / 2.0 + float(margin)
        hh = thing.height() / 2.0 + float(margin)
        nx, ny = clamp_point_to_screen(thing.x, thing.y, hw, hh, rect)
        if abs(nx - thing.x) > 0.5 or abs(ny - thing.y) > 0.5:
            thing.place(nx, ny)

    def attach(self, thing, x, y, bounds=None, screens=None):
        thing.carried = True
        thing.resting = False
        thing.place(x, y)
        if bounds is not None or screens:
            self.clamp_to_screen(thing, bounds=bounds, screens=screens, margin=8.0)
        self._add(thing)

    def release(self, thing, bounds=None, screens=None):
        thing.carried = False
        thing.vy = 0.0
        thing.resting = isinstance(thing, NoteThing)
        if bounds is not None or screens:
            target = bounds if bounds is not None else screen_for_point(thing.x, thing.y, screens)
            self.clamp_to_screen(thing, bounds=target, margin=SCREEN_EDGE_MARGIN)

    def follow(self, thing, anchor_x, anchor_y, dt, bounds=None, screens=None):
        k = 1.0 - math.exp(-dt / 0.12)
        nx = thing.x + (anchor_x - thing.x) * k
        ny = thing.y + (anchor_y - thing.y) * k
        rect = screen_for_point(nx, ny, screens) if (screens and len(screens) > 1) else bounds
        if rect is not None:
            hh = thing.height() / 2.0 + 6.0
            lo_y = rect[1] + hh
            hi_y = rect[3] - hh
            ny = (rect[1] + rect[3]) / 2.0 if lo_y > hi_y else min(hi_y, max(lo_y, ny))
        thing.place(nx, ny)

    def _add(self, thing):
        self.things.append(thing)
        thing.show()

    def spawn_custom(self, thing, x, y, bounds=None, screens=None):
        if thing is None:
            return False
        if hasattr(thing, "clicked"):
            try:
                thing.clicked.connect(self._on_click)
            except Exception:
                pass
        if hasattr(thing, "place"):
            thing.place(float(x), float(y))
        else:
            thing.move(int(x), int(y))
        if hasattr(thing, "carried"):
            thing.carried = False
        if hasattr(thing, "resting"):
            thing.resting = True
        if bounds is not None or screens:
            self.clamp_to_screen(thing, bounds=bounds, screens=screens, margin=SCREEN_EDGE_MARGIN)
        self._add(thing)
        return True


    def tick(self, dt, floor, screens=None, bounds=None):
        multi = bool(screens and len(screens) > 1)
        for thing in self.things:
            if thing.carried:
                continue
            rect = screen_for_point(thing.x, thing.y, screens) if multi else (screens[0] if screens else bounds)
            thing_floor = (rect[3] - SCREEN_EDGE_MARGIN) if rect is not None else floor
            thing.fall(dt, thing_floor)
            if rect is not None:
                self.clamp_to_screen(thing, bounds=rect, margin=SCREEN_EDGE_MARGIN)

    def set_visible(self, visible):
        for thing in self.things:
            thing.setVisible(visible)

    def _on_click(self, thing):
        elapsed = time.monotonic() - thing.born
        self._remove(thing)
        self.dismissed.emit(thing, elapsed)

    def _remove(self, thing):
        if thing in self.things:
            self.things.remove(thing)
        thing.close()
        thing.deleteLater()

    def clear(self):
        for thing in list(self.things):
            self._remove(thing)
