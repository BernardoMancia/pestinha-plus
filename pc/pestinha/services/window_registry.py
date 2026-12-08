from __future__ import annotations

import time

from ..plataforma.monitors import physical_to_logical_rect


class WindowRegistryService:
    def __init__(self, app_ref, senses_mod):
        self.app = app_ref
        self._senses = senses_mod
        self.last_scan = 0.0

    def exclude_hwnds(self) -> set[int]:
        app = self.app
        exclude = {int(app.pet.winId())} | {int(t.winId()) for t in app.mischief.things}
        exclude |= app.floats.visible_handles()
        exclude |= {int(w.winId()) for w in app.revolucao.janelas()}
        exclude |= {int(w.winId()) for w in app.protest_ctl.sign_windows()}
        exclude |= {int(w.winId()) for w in app.sad_ctl.sign_windows()}
        if app.mesa.caderno.isVisible():
            exclude.add(int(app.mesa.caderno.winId()))
        if app.castigo.plaquinha is not None and app.castigo.plaquinha.isVisible():
            exclude.add(int(app.castigo.plaquinha.winId()))
        if app.speech_bubble.isVisible():
            exclude.add(int(app.speech_bubble.winId()))
        icard = getattr(app, "interactive_card", None)
        if icard is not None and icard.isVisible():
            exclude.add(int(icard.winId()))
        if app.ball.isVisible():
            exclude.add(int(app.ball.winId()))
        if app.duo.active and app.duo.window is not None:
            exclude.add(int(app.duo.window.winId()))
            if app.duo.bubble.isVisible():
                exclude.add(int(app.duo.bubble.winId()))
        for attr in (
            "plus_hub",
            "emotion_debug_dialog",
            "settings",
            "laser_toy",
            "music_box_toy",
            "treat_toy",
            "pet_os_dialog",
            "brick_game",
            "slingshot_game",
            "bughunt_game",
            "standby_window",
        ):
            w = getattr(app, attr, None)
            if w is not None and w.isVisible():
                exclude.add(int(w.winId()))
        return exclude

    def overlay_hwnds(self) -> list[int]:
        app = self.app
        handles: list[int] = []
        widgets = []
        if app.ball.isVisible():
            widgets.append(app.ball)
        if app.castigo.plaquinha is not None and app.castigo.plaquinha.isVisible():
            widgets.append(app.castigo.plaquinha)
        widgets.extend(t for t in app.mischief.things if t.isVisible())
        widgets.extend(w for w in app.revolucao.janelas() if w.isVisible())
        widgets.extend(w for w in app.protest_ctl.sign_windows() if w.isVisible())
        widgets.extend(w for w in app.sad_ctl.sign_windows() if w.isVisible())
        for attr in ("laser_toy", "music_box_toy", "treat_toy"):
            w = getattr(app, attr, None)
            if w is not None and w.isVisible():
                widgets.append(w)
        if app.duo.active and app.duo.window is not None and app.duo.window.isVisible():
            widgets.append(app.duo.window)
            if app.duo.bubble.isVisible():
                widgets.append(app.duo.bubble)
        if app.mesa.caderno.isVisible() and not app.mesa.sentado:
            widgets.append(app.mesa.caderno)
        if app.pet.isVisible() and not app.hide_ctl.hidden:
            widgets.append(app.pet)
        if app.mesa.caderno.isVisible() and app.mesa.sentado:
            widgets.append(app.mesa.caderno)
        if app.speech_bubble.isVisible():
            widgets.append(app.speech_bubble)
        icard = getattr(app, "interactive_card", None)
        if icard is not None and icard.isVisible():
            widgets.append(icard)
        seen: set[int] = set()
        for w in widgets:
            try:
                h = int(w.winId())
                if h and h not in seen:
                    seen.add(h)
                    handles.append(h)
            except Exception:
                continue
        return handles

    def scan_windows(self):
        app = self.app
        if not app.perms["pousar_janelas"] or not app.pet.isVisible():
            app.platforms = []
            return
        now_s = time.monotonic()
        min_gap = 1.0 if (app.asleep or app.idle_seconds > 15.0) else 0.45
        if self.last_scan and (now_s - self.last_scan) < min_gap:
            return
        self.last_scan = now_s
        infos = app.monitor_infos()
        dpr = infos[0]["dpr"]
        allowed_geoms = [i["geom"] for i in (infos if app.perms.get("multi_monitor", True) else infos[:1])]
        exclude = self.exclude_hwnds()
        above = []
        platforms = []
        for hwnd, raw_rect, maximized in self._senses.list_windows(exclude, dpr):
            l, t, r, b = physical_to_logical_rect(raw_rect, infos)
            mid = (l + r) / 2
            covered = any(al <= mid <= ar and at <= t + 2 <= ab for al, at, ar, ab in above)
            above.append((l, t, r, b))
            if maximized or covered:
                continue
            if not any(sg[0] <= mid <= sg[2] and sg[1] + 40 <= t <= sg[3] - 100 for sg in allowed_geoms):
                continue
            platforms.append((hwnd, l + 10, r - 10, t))
        app.platforms = platforms
