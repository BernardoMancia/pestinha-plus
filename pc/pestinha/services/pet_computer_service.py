from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal

from ..core.news_radar import NewsRadarState, comment_headline
from ..core.pet_computer import (
    PETOS_APPS,
    DailyReportStore,
    build_daily_report,
    compose_melody,
    evaluate_system_health,
    fetch_quotes_brl,
    fetch_weather_open_meteo,
    parse_and_run_command,
    search_city_open_meteo,
)
from ..log import log


class PetComputerService(QObject):
    news_updated = Signal(dict)
    weather_updated = Signal(dict)
    quotes_updated = Signal(dict)
    health_updated = Signal(dict)
    petos_output = Signal(str, str)

    def __init__(self, app_ref):
        super().__init__()
        self.app = app_ref
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="pestinha-petos")
        self.news_radar = NewsRadarState(app_ref.paths.news_cache)
        self.daily_reports = DailyReportStore(app_ref.pet_paths.daily_reports)
        self.active_app = ""
        self.pending_notebook_task = False
        self.weather: dict = {}
        self.quotes: dict = {}
        self.health: dict = {}
        self.last_melody: dict = {}
        self._busy_news = False
        self._busy_weather = False
        self._busy_quotes = False
        self._last_health_t = 0.0
        self._last_weather_t = 0.0
        self._last_news_poll_t = 0.0
        self._last_health_alert_t = 0.0
        self.last_announced_article: dict | None = None
        self._closed = False
        self.news_updated.connect(self._on_news_ready)
        self.weather_updated.connect(self._on_weather_ready)
        self.quotes_updated.connect(self._on_quotes_ready)
        self.health_updated.connect(self._on_health_ready)

    def _is_offscreen(self) -> bool:
        return os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen"

    def save(self):
        if self.news_radar.dirty:
            self.news_radar.save()
        if self.daily_reports.dirty:
            self.daily_reports.save()

    def reload_for_pet(self):
        self.daily_reports = DailyReportStore(self.app.pet_paths.daily_reports)

    def shutdown(self):
        self._closed = True
        try:
            self.save()
        except Exception:
            pass
        try:
            self.executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass

    def _activate_notebook(self, app_id: str):
        app = self.app
        self.active_app = app_id
        app.mesa.caderno.set_active_app(app_id)
        if not app.inventory.is_out("notebook") and not app.inventory.is_locked("notebook"):
            app.inventory_ctl.request_take("notebook", auto=True, announce=False)
        elif app.mesa.escondido:
            app.mesa.alternar_notebook()
        app.mesa.pedir(time.monotonic(), duracao=18.0, max_sit_s=16.0)
        app.inventory_ctl.note_notebook_activity()
        app.record_plus_event("petos_app", detail=f"PetOS: {PETOS_APPS.get(app_id, {}).get('nome', app_id)}")

    def refresh_news_async(self, announce: bool = False):
        if self._closed or self._busy_news or not self.app.perms.get("noticias_ptbr", True):
            return
        self._busy_news = True

        def _work():
            try:
                res = self.news_radar.refresh()
                self.news_radar.save()
                res["announce"] = announce
                if not self._closed:
                    self.news_updated.emit(res)
            except Exception as err:
                log(f"[petos] erro ao buscar notícias PT-BR: {err}")
                if not self._closed:
                    self.news_updated.emit({"ok": False, "error": str(err), "announce": announce})
            finally:
                self._busy_news = False

        try:
            self.executor.submit(_work)
        except RuntimeError:
            self._busy_news = False

    def _on_news_ready(self, res: dict):
        self.pending_notebook_task = False
        if res.get("ok") and res.get("announce"):
            self.announce_next_headline(force=True)
        if self.app.plus_hub is not None and self.app.plus_hub.isVisible():
            self.app.plus_hub._refresh_news_tab()

    def announce_next_headline(self, force: bool = False, reason: str = "") -> dict | None:
        if not self.app.perms.get("noticias_ptbr", True):
            return None
        cog = getattr(self.app, "cognitive", None)
        art = self.news_radar.next_unread(force=force, cognitive=cog)
        if art is None:
            return None
        self.news_radar.mark_shown(art)
        self.app.save_plus_state()
        self.last_announced_article = dict(art)
        owner = cog.get_owner_name() if cog is not None and hasattr(cog, "get_owner_name") else ""
        msg = comment_headline(
            art,
            pet_id=self.app.pet_id,
            pet_name=self.app.nome,
            owner_name=owner,
            autonomous_reason=reason,
        )
        self.app.sound.play("news")
        self.app.mesa.caderno.set_active_app("news")
        if hasattr(self.app.pet, "trigger_anim"):
            self.app.pet.trigger_anim("curious_tilt", 2.0)
        self.app.record_plus_event("news_read", detail=art.get("title", "")[:60])
        self.app.say(
            msg,
            icon="📰",
            duration=9.0,
            action_url=art.get("link", ""),
            action_label="Clique para abrir matéria PT-BR ↗",
        )
        return art

    def on_headline_clicked(self, url: str):
        art = self.last_announced_article
        cog = getattr(self.app, "cognitive", None)
        if art is None or cog is None:
            return
        if art.get("link") == url:
            if hasattr(cog, "learn_concepts_from_text"):
                cog.learn_concepts_from_text(f"{art.get('title', '')} {art.get('category', '')}", weight=1.4)
            if hasattr(cog, "record_contextual_feedback"):
                cog.record_contextual_feedback("news_cat", str(art.get("category", "")).lower(), 0.85)
            if hasattr(cog, "observe_attention"):
                cog.observe_attention(True, weight=1.5)
            if hasattr(self.app, "brain"):
                self.app.brain.learn(0.30, 1.0, self.app.prof["learn_rate"])

    def refresh_weather_async(self, city_query: str = "", announce: bool = False):
        if self._closed or self._busy_weather or not self.app.perms.get("clima_tempo_real", True):
            return
        self._busy_weather = True
        prefs = self.app.plus_prefs
        city = str(city_query or prefs.get("weather_city") or "São Paulo").strip()
        lat = float(prefs.get("weather_lat", -23.5505) or -23.5505)
        lon = float(prefs.get("weather_lon", -46.6333) or -46.6333)
        do_geocode = bool(city_query.strip())

        def _work():
            nonlocal city, lat, lon
            try:
                if do_geocode:
                    found = search_city_open_meteo(city)
                    if not found:
                        if not self._closed:
                            self.weather_updated.emit({"ok": False, "error": f"Cidade '{city}' não encontrada.", "announce": announce})
                        return
                    city = found["name"]
                    lat = found["lat"]
                    lon = found["lon"]
                data = fetch_weather_open_meteo(lat, lon, city_name=city)
                data["ok"] = True
                data["announce"] = announce
                if not self._closed:
                    self.weather_updated.emit(data)
            except Exception as err:
                log(f"[petos] erro ao consultar clima: {err}")
                if not self._closed:
                    self.weather_updated.emit({"ok": False, "error": str(err), "announce": announce})
            finally:
                self._busy_weather = False

        try:
            self.executor.submit(_work)
        except RuntimeError:
            self._busy_weather = False

    def _on_weather_ready(self, data: dict):
        if not data.get("ok"):
            if data.get("announce"):
                self.app.say(data.get("error", "Não consegui ver o clima agora."), icon="⛅", duration=4.5)
            return
        self.weather = dict(data)
        self.app.plus_prefs["weather_city"] = data["city"]
        self.app.plus_prefs["weather_lat"] = data["lat"]
        self.app.plus_prefs["weather_lon"] = data["lon"]
        self.app.pet.weather_fx = data.get("mood", "")
        self.app.pet.weather_fx_enabled = bool(self.app.perms.get("efeitos_climaticos", True))
        self.app.pet.has_umbrella = self.app.shop.has_item("guarda_chuva")
        self.app.pet.has_scarf = self.app.shop.has_item("cachecol")
        self.app.pet.update()
        self.app.save_plus_state()
        self.petos_output.emit("weather", data.get("summary", ""))
        if data.get("announce"):
            self.app.sound.play("weather")
            self.app.say(data.get("summary", ""), icon="⛅", duration=6.5)

    def refresh_quotes_async(self, announce: bool = False):
        if self._closed or self._busy_quotes or not self.app.perms.get("cotacoes_mercado", True):
            return
        self._busy_quotes = True

        def _work():
            try:
                data = fetch_quotes_brl()
                data["ok"] = True
                data["announce"] = announce
                if not self._closed:
                    self.quotes_updated.emit(data)
            except Exception as err:
                log(f"[petos] erro ao consultar cotações: {err}")
                if not self._closed:
                    self.quotes_updated.emit({"ok": False, "error": str(err), "announce": announce})
            finally:
                self._busy_quotes = False

        try:
            self.executor.submit(_work)
        except RuntimeError:
            self._busy_quotes = False

    def _on_quotes_ready(self, data: dict):
        if not data.get("ok"):
            if data.get("announce"):
                self.app.say(data.get("error", "Cotações indisponíveis agora."), icon="💱", duration=4.5)
            return
        self.quotes = dict(data)
        self.petos_output.emit("markets", data.get("summary", ""))
        if data.get("announce"):
            self.app.sound.play("coin")
            self.app.say(data.get("summary", ""), icon="💱", duration=6.5)

    def check_health_now(self, announce_alerts: bool = False) -> dict:
        cpu_pct = ram_pct = disk_pct = battery_pct = None
        plugged = None
        try:
            import psutil
            cpu_pct = float(psutil.cpu_percent(interval=None))
            ram_pct = float(psutil.virtual_memory().percent)
            disk_pct = float(psutil.disk_usage(os.path.abspath(os.sep)).percent)
            bat = psutil.sensors_battery()
            if bat is not None:
                battery_pct = float(bat.percent)
                plugged = bool(bat.power_plugged)
        except Exception:
            pass
        data = evaluate_system_health(
            cpu_pct=cpu_pct,
            ram_pct=ram_pct,
            disk_pct=disk_pct,
            battery_pct=battery_pct,
            plugged=plugged,
        )
        self.health = data
        self.health_updated.emit(data)
        now = time.monotonic()
        if announce_alerts and data["alerts"] and (now - self._last_health_alert_t >= 300.0):
            self._last_health_alert_t = now
            self.app.sound.play("alert")
            self.app.say(data["alerts"][0], icon="💻", duration=6.0)
        return data

    def _on_health_ready(self, data: dict):
        self.petos_output.emit("health", data.get("summary", ""))

    def compose_and_play(self) -> dict:
        mel = compose_melody(mood=self.app.pet_state.emotion)
        self.last_melody = mel
        self.app.sound.play_notes(mel["notes"])
        self.app.pet.emit_particles("notes", 8)
        self.app.pet.start_dance(3.0)
        if self.app.music_box_toy.isVisible():
            self.app.music_box_toy.mark_playing(3.0)
        return mel

    def generate_daily_report(self) -> dict:
        app = self.app
        tasks = app.routine.get("tasks", [])
        done = sum(1 for t in tasks if isinstance(t, dict) and t.get("done"))
        top_track = ""
        tracks = (app.cognitive.media_memory.get("tracks") or {})
        if tracks:
            top_track = max(tracks.items(), key=lambda kv: kv[1].get("plays", 0))[0]
        report = build_daily_report(
            pet_name=app.nome,
            level=app.progression.level,
            xp=app.progression.xp,
            coins=app.shop.coins,
            iq=app.cognitive.iq_score(),
            emotion=app.pet_state.emotion,
            water_today=int(app.routine.get("water_today", 0) or 0),
            tasks_done=done,
            tasks_total=len(tasks),
            news_read=self.news_radar.total_read,
            focus_sessions=int(app.progression.stats.get("focus_done", 0)),
            favorite_track=top_track,
            weather_summary=self.weather.get("summary", ""),
        )
        self.daily_reports.add_report(report)
        self.daily_reports.save()
        app.record_plus_event("daily_report", detail="Gerou Cápsula Diária")
        return report

    def run_app_on_notebook(self, app_id: str, arg: str = "") -> str:
        self._activate_notebook(app_id)
        if app_id == "news":
            if self.news_radar.articles:
                art = self.announce_next_headline(force=True)
                if art:
                    return f"{art['publisher']}: {art['title']}\n{art['link']}"
            if not self._is_offscreen():
                self.pending_notebook_task = True
                self.refresh_news_async(announce=True)
            return "Buscando notícias atualizadas em português no notebook..."
        if app_id == "health":
            h = self.check_health_now(announce_alerts=False)
            self.app.say(f"Saúde do PC: {h['summary']}", icon="💻", duration=5.5)
            extra = ("\nAlertas:\n• " + "\n• ".join(h["alerts"])) if h["alerts"] else "\nTudo estável!"
            return f"{h['summary']}{extra}"
        if app_id == "weather":
            if not self._is_offscreen():
                self.refresh_weather_async(city_query=arg, announce=True)
            if self.weather and not arg:
                return self.weather.get("summary", "")
            return f"Consultando clima em tempo real para '{arg or self.app.plus_prefs.get('weather_city', 'São Paulo')}'..."
        if app_id == "markets":
            if not self._is_offscreen():
                self.refresh_quotes_async(announce=True)
            if self.quotes:
                return self.quotes.get("summary", "")
            return "Consultando cotações Dólar, Euro e Bitcoin em BRL..."
        if app_id == "focus":
            mins = 25
            if arg.isdigit():
                mins = max(5, min(90, int(arg)))
            ft = self.app.focus_timer
            if ft.running:
                ft.stop()
                self.app.say("Sessão de foco pausada no notebook!", icon="⏱", duration=4.0)
                return "Sessão de foco pausada."
            ft.start(mins)
            self.app.say(f"Foco Pomodoro de {mins} min iniciado no notebook!", icon="⏱", duration=4.5)
            return f"Foco Pomodoro iniciado ({mins} min)."
        if app_id == "studio":
            mel = self.compose_and_play()
            self.app.say(f"Compus '{mel['title']}' no Estúdio PetOS!", icon="🎵", duration=4.8)
            return f"Tocando composição original: {mel['title']} ({len(mel['notes'])} notas)."
        return "App PetOS desconhecido."

    def execute_terminal_command(self, line: str) -> dict:
        app = self.app

        def _backpack_summary(_arg: str) -> str:
            rows = []
            for it in app.inventory.catalog_status():
                if not it["owned"]:
                    st = "Bloqueado (Loja)"
                else:
                    st = "Na tela" if it["out"] else "Na mochila"
                lk = " [Travado]" if it["locked"] else ""
                rows.append(f"- {it['nome']} ({it['id']}): {st}{lk}")
            return "\n".join(rows)

        def _take(item_id: str) -> str:
            _ok, msg = app.inventory_ctl.request_take(item_id, auto=False, announce=True)
            return msg

        def _stow(item_id: str) -> str:
            _ok, msg = app.inventory_ctl.request_stow(item_id, auto=False, walk_first=True, announce=True)
            return msg

        handlers = {
            "news": lambda a: self.run_app_on_notebook("news", a),
            "weather": lambda a: self.run_app_on_notebook("weather", a),
            "markets": lambda a: self.run_app_on_notebook("markets", a),
            "health": lambda a: self.run_app_on_notebook("health", a),
            "focus": lambda a: self.run_app_on_notebook("focus", a),
            "studio": lambda a: self.run_app_on_notebook("studio", a),
            "report": lambda _a: self.generate_daily_report()["text"],
            "backpack": _backpack_summary,
            "take": _take,
            "stow": _stow,
            "coins": lambda _a: f"Saldo atual: {app.shop.coins} Pesticoins (Total ganho: {app.shop.total_earned} · Petiscos: {app.shop.treats_stock})",
        }
        return parse_and_run_command(line, handlers)

    def tick_periodic(self, now: float):
        app = self.app
        if self._closed or app.asleep or app.fullscreen:
            return
        if app.perms.get("monitor_saude_pc", True) and (now - self._last_health_t >= 90.0):
            self._last_health_t = now
            self.check_health_now(announce_alerts=True)
        if self._is_offscreen():
            return
        if app.perms.get("clima_tempo_real", True) and (now - self._last_weather_t >= 1800.0):
            self._last_weather_t = now
            self.refresh_weather_async(announce=False)
        if app.perms.get("noticias_ptbr", True):
            refresh_gap = 1500.0 if self.news_radar.read_mode == "autonomous" else max(600.0, float(self.news_radar.interval_min) * 60.0)
            if now - self._last_news_poll_t >= refresh_gap or (not self.news_radar.articles and now - self._last_news_poll_t >= 180.0):
                self._last_news_poll_t = now
                self.refresh_news_async(announce=False)
            elif self.news_radar.auto_announce and self.news_radar.articles:
                autonomy_lvl = str(app.plus_prefs.get("autonomy_level", "full"))
                if autonomy_lvl == "manual" and self.news_radar.read_mode == "autonomous":
                    return
                cog = getattr(app, "cognitive", None)
                art_cand, rel = self.news_radar.pick_best_unread(cognitive=cog, force=False)
                if art_cand is not None:
                    rates = app.brain.pool_rates() if hasattr(app, "brain") else {}
                    cur_hz = float(rates.get("CURIOSITY_NET", 0.0)) + float(rates.get("CURIOUS", 0.0)) * 0.5
                    bored = float(app.drives.channels().get("BOREDOM", 0.0)) if hasattr(app, "drives") else 0.0
                    recep = cog.attention_receptivity() if cog is not None and hasattr(cog, "attention_receptivity") else 0.65
                    nerd = float(cog.traits.get("nerd", 50.0)) if cog is not None else 50.0
                    focus_on = bool(getattr(app, "focus_timer", None) and app.focus_timer.running)
                    decision = self.news_radar.evaluate_autonomous_read(
                        curiosity_hz=cur_hz,
                        boredom=bored,
                        receptivity=recep,
                        nerd_trait=nerd,
                        top_relevance=rel,
                        blocked=(app.castigo.dentro or app.fullscreen or app.asleep or focus_on),
                    )
                    if decision["should_read"]:
                        self._activate_notebook("news")
                        self.announce_next_headline(force=True, reason=decision["reason"])
