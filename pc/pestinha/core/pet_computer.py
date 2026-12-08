from __future__ import annotations

import json
import random
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from ..store import read_json, write_json

PETOS_APPS: dict[str, dict] = {
    "news": {"nome": "Jornal PT-BR", "curto": "NOTÍCIAS", "cor": "#4fc3f7", "icone": "news"},
    "health": {"nome": "Saúde do Sistema", "curto": "SAÚDE", "cor": "#63e56f", "icone": "health"},
    "weather": {"nome": "Clima & Tempo", "curto": "CLIMA", "cor": "#ffd54f", "icone": "weather"},
    "markets": {"nome": "Cotações BRL", "curto": "MERCADO", "cor": "#81c784", "icone": "markets"},
    "focus": {"nome": "Foco & Agenda", "curto": "FOCO", "cor": "#b388ff", "icone": "care"},
    "studio": {"nome": "Estúdio Criativo", "curto": "ESTÚDIO", "cor": "#ff8a65", "icone": "musicbox"},
}

WMO_PT_BR: dict[int, tuple[str, str]] = {
    0: ("Céu limpo", "clear"),
    1: ("Predominantemente limpo", "clear"),
    2: ("Parcialmente nublado", "cloudy"),
    3: ("Nublado", "cloudy"),
    45: ("Nevoeiro", "cloudy"),
    48: ("Nevoeiro com geada", "cold"),
    51: ("Garoa leve", "rain"),
    53: ("Garoa moderada", "rain"),
    55: ("Garoa intensa", "rain"),
    61: ("Chuva leve", "rain"),
    63: ("Chuva moderada", "rain"),
    65: ("Chuva forte", "rain"),
    71: ("Neve leve", "cold"),
    73: ("Neve moderada", "cold"),
    75: ("Neve forte", "cold"),
    80: ("Pancadas leves de chuva", "rain"),
    81: ("Pancadas de chuva", "rain"),
    82: ("Chuva torrencial", "storm"),
    95: ("Tempestade com raios", "storm"),
    96: ("Tempestade com granizo", "storm"),
    99: ("Tempestade forte com granizo", "storm"),
}


def weather_mood(weather_code: int, temp_c: float, is_day: bool = True) -> tuple[str, str]:
    desc, kind = WMO_PT_BR.get(int(weather_code), ("Tempo variável", "cloudy"))
    if kind in ("rain", "storm"):
        return desc, kind
    if float(temp_c) <= 14.0:
        return desc, "cold"
    if float(temp_c) >= 30.0 and is_day:
        return desc, "hot"
    if not is_day and kind == "clear":
        return "Noite limpa", "night"
    return desc, kind


def _http_get_json(url: str, timeout: float = 7.0) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "PestinhaPlus/3.3"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(256 * 1024).decode("utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Resposta JSON inesperada.")
    return data


def search_city_open_meteo(query: str, timeout: float = 7.0) -> dict | None:
    q = str(query or "").strip()
    if not q:
        return None
    enc = urllib.parse.quote(q)
    url = f"https://geocoding-api.open-meteo.com/v1/search?name={enc}&count=1&language=pt&format=json"
    data = _http_get_json(url, timeout=timeout)
    results = data.get("results") or []
    if not results or not isinstance(results[0], dict):
        return None
    row = results[0]
    admin = str(row.get("admin1") or "").strip()
    country = str(row.get("country_code") or "").strip()
    label = str(row.get("name") or q)
    if admin:
        label = f"{label}, {admin}"
    elif country:
        label = f"{label} ({country})"
    return {
        "name": label,
        "lat": float(row["latitude"]),
        "lon": float(row["longitude"]),
    }


def fetch_weather_open_meteo(lat: float, lon: float, city_name: str = "São Paulo", timeout: float = 7.0) -> dict:
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={float(lat):.4f}&longitude={float(lon):.4f}"
        "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day&timezone=auto"
    )
    data = _http_get_json(url, timeout=timeout)
    cur = data.get("current") or {}
    temp = float(cur.get("temperature_2m", 22.0))
    feels = float(cur.get("apparent_temperature", temp))
    code = int(cur.get("weather_code", 0))
    wind = float(cur.get("wind_speed_10m", 0.0))
    is_day = bool(int(cur.get("is_day", 1)))
    desc, mood = weather_mood(code, temp, is_day=is_day)
    return {
        "city": str(city_name or "Sua cidade"),
        "lat": float(lat),
        "lon": float(lon),
        "temp_c": round(temp, 1),
        "feels_c": round(feels, 1),
        "wind_kmh": round(wind, 1),
        "weather_code": code,
        "is_day": is_day,
        "description": desc,
        "mood": mood,
        "fetched_at": round(time.time(), 2),
        "summary": f"{city_name}: {temp:.1f}°C ({desc}, sensação {feels:.1f}°C, vento {wind:.0f} km/h)",
    }


def fetch_quotes_brl(timeout: float = 7.0) -> dict:
    quotes: dict[str, dict] = {}
    source = ""
    try:
        data = _http_get_json("https://economia.awesomeapi.com.br/json/last/USD-BRL,EUR-BRL,BTC-BRL", timeout=timeout)
        for key, code in (("USDBRL", "USD"), ("EURBRL", "EUR"), ("BTCBRL", "BTC")):
            row = data.get(key)
            if isinstance(row, dict) and row.get("bid"):
                quotes[code] = {
                    "price": float(row["bid"]),
                    "pct": float(row.get("pctChange", 0.0) or 0.0),
                }
        source = "AwesomeAPI"
    except Exception:
        pass
    if "USD" not in quotes or "EUR" not in quotes:
        try:
            fx_u = _http_get_json("https://api.frankfurter.app/latest?from=USD&to=BRL", timeout=timeout)
            fx_e = _http_get_json("https://api.frankfurter.app/latest?from=EUR&to=BRL", timeout=timeout)
            if "BRL" in (fx_u.get("rates") or {}):
                quotes.setdefault("USD", {"price": float(fx_u["rates"]["BRL"]), "pct": 0.0})
            if "BRL" in (fx_e.get("rates") or {}):
                quotes.setdefault("EUR", {"price": float(fx_e["rates"]["BRL"]), "pct": 0.0})
            source = source or "Frankfurter"
        except Exception:
            pass
    if "BTC" not in quotes:
        try:
            cg = _http_get_json(
                "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=brl&include_24hr_change=true",
                timeout=timeout,
            )
            btc = cg.get("bitcoin") or {}
            if "brl" in btc:
                quotes["BTC"] = {
                    "price": float(btc["brl"]),
                    "pct": float(btc.get("brl_24h_change", 0.0) or 0.0),
                }
            source = f"{source}+CoinGecko" if source else "CoinGecko"
        except Exception:
            pass
    if not quotes:
        raise ValueError("Não foi possível consultar as cotações agora.")
    parts = []
    if "USD" in quotes:
        u = quotes["USD"]
        parts.append(f"Dólar R$ {u['price']:.2f} ({u['pct']:+.2f}%)")
    if "EUR" in quotes:
        e = quotes["EUR"]
        parts.append(f"Euro R$ {e['price']:.2f} ({e['pct']:+.2f}%)")
    if "BTC" in quotes:
        b = quotes["BTC"]
        parts.append(f"Bitcoin R$ {b['price']:,.0f} ({b['pct']:+.2f}%)".replace(",", "."))
    return {
        "quotes": quotes,
        "source": source,
        "fetched_at": round(time.time(), 2),
        "summary": " · ".join(parts),
    }


def evaluate_system_health(
    *,
    cpu_pct: float | None = None,
    ram_pct: float | None = None,
    disk_pct: float | None = None,
    battery_pct: float | None = None,
    plugged: bool | None = None,
    temp_c: float | None = None,
) -> dict:
    alerts: list[str] = []
    status = "saudavel"
    if cpu_pct is not None and cpu_pct >= 90.0:
        alerts.append(f"CPU bem alta ({cpu_pct:.0f}%) — vários processos pesados rodando.")
        status = "atencao"
    if ram_pct is not None and ram_pct >= 88.0:
        alerts.append(f"Memória RAM quase cheia ({ram_pct:.0f}%).")
        status = "atencao"
    if disk_pct is not None and disk_pct >= 92.0:
        alerts.append(f"Espaço em disco baixo ({disk_pct:.0f}% usado).")
        status = "atencao"
    if battery_pct is not None and battery_pct <= 20.0 and plugged is False:
        alerts.append(f"Bateria baixa ({battery_pct:.0f}%)! Hora de plugar o carregador.")
        status = "critico"
    if temp_c is not None and temp_c >= 43.0:
        alerts.append(f"Temperatura elevada ({temp_c:.1f}°C).")
        if status != "critico":
            status = "atencao"
    parts = []
    if cpu_pct is not None:
        parts.append(f"CPU {cpu_pct:.0f}%")
    if ram_pct is not None:
        parts.append(f"RAM {ram_pct:.0f}%")
    if disk_pct is not None:
        parts.append(f"Disco {disk_pct:.0f}%")
    if battery_pct is not None:
        tag = "⚡" if plugged else "🔋"
        parts.append(f"{tag} {battery_pct:.0f}%")
    if temp_c is not None:
        parts.append(f"{temp_c:.1f}°C")
    summary = " · ".join(parts) if parts else "Sensores do sistema indisponíveis"
    return {
        "status": status,
        "alerts": alerts,
        "summary": summary,
        "cpu_pct": cpu_pct,
        "ram_pct": ram_pct,
        "disk_pct": disk_pct,
        "battery_pct": battery_pct,
        "plugged": plugged,
        "temp_c": temp_c,
        "checked_at": round(time.time(), 2),
    }


def compose_melody(seed: int | None = None, mood: str = "feliz") -> dict:
    rng = random.Random(seed if seed is not None else int(time.time() * 1000) & 0xFFFF)
    scales = {
        "feliz": [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5],
        "curioso": [440.0, 493.88, 523.25, 659.25, 783.99, 880.0],
        "triste": [329.63, 392.0, 440.0, 493.88, 523.25],
        "bravo": [293.66, 329.63, 349.23, 440.0, 466.16],
    }
    scale = scales.get(mood, scales["feliz"])
    wave = "square" if mood in ("feliz", "bravo") else "triangle" if mood == "curioso" else "sine"
    titles = [
        "Sinfonia das Sinapses",
        "Balada 8-Bit da Barra de Tarefas",
        "Marcha do Jetpack",
        "Lo-Fi do Notebook",
        "Valsa dos Pixels",
        "Bossa Nova Binária",
    ]
    notes: list[tuple[float, float, str]] = []
    for _ in range(8):
        f = rng.choice(scale)
        dur = rng.choice((0.08, 0.10, 0.12, 0.15))
        notes.append((f, dur, wave))
    notes.append((scale[-1], 0.22, wave))
    return {
        "title": rng.choice(titles),
        "mood": mood,
        "notes": notes,
    }


def build_daily_report(
    *,
    pet_name: str,
    level: int,
    xp: int,
    coins: int,
    iq: int,
    emotion: str,
    water_today: int = 0,
    tasks_done: int = 0,
    tasks_total: int = 0,
    news_read: int = 0,
    focus_sessions: int = 0,
    favorite_track: str = "",
    weather_summary: str = "",
    day_str: str | None = None,
) -> dict:
    day = day_str or date.today().isoformat()
    lines = [
        f"Cápsula Diária de {pet_name} ({day})",
        f"Nível {level} ({xp} XP) · QI {iq} · Saldo: {coins} Pesticoins · Humor: {emotion}",
        f"Rotina: {water_today} copo(s) de água · {tasks_done}/{tasks_total} tarefa(s) · {focus_sessions} sessão(ões) de foco",
        f"Informação: {news_read} manchete(s) PT-BR acompanhada(s)",
    ]
    if favorite_track:
        lines.append(f"Trilha sonora marcante: {favorite_track}")
    if weather_summary:
        lines.append(f"Clima registrado: {weather_summary}")
    return {
        "date": day,
        "created_at": round(time.time(), 2),
        "pet_name": pet_name,
        "metrics": {
            "level": level,
            "xp": xp,
            "coins": coins,
            "iq": iq,
            "water_today": water_today,
            "tasks_done": tasks_done,
            "tasks_total": tasks_total,
            "news_read": news_read,
            "focus_sessions": focus_sessions,
        },
        "text": "\n".join(lines),
    }


class DailyReportStore:
    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.reports: list[dict] = []
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _load_dict(self, data: dict):
        if isinstance(data, dict) and isinstance(data.get("reports"), list):
            self.reports = [dict(r) for r in data["reports"][-30:] if isinstance(r, dict)]

    def load(self):
        if self.path is None:
            return
        data = read_json(self.path, default=None)
        if isinstance(data, dict):
            self._load_dict(data)
        self.dirty = False

    def save(self):
        if self.path is None:
            return
        write_json(self.path, self.to_dict())
        self.dirty = False

    def to_dict(self) -> dict:
        return {"version": 1, "reports": list(self.reports[-30:])}

    def add_report(self, report: dict) -> dict:
        day = report.get("date")
        self.reports = [r for r in self.reports if r.get("date") != day]
        self.reports.append(dict(report))
        self.reports = self.reports[-30:]
        self.dirty = True
        return report


TERMINAL_HELP = (
    "Comandos PetOS:\n"
    "  /noticias           — busca e comenta manchetes PT-BR\n"
    "  /clima [cidade]     — consulta o clima atual em português\n"
    "  /dolar              — cotações Dólar, Euro e Bitcoin (BRL)\n"
    "  /saude              — monitora CPU, RAM, disco e bateria\n"
    "  /foco [minutos]     — inicia/pausa sessão Pomodoro no notebook\n"
    "  /tocar              — compõe e toca melodia chiptune\n"
    "  /relatorio          — gera a Cápsula / Relatório Diário\n"
    "  /mochila            — lista itens na tela e guardados\n"
    "  /pegar <item>       — pet pega item (bolinha, notebook, laser, musica, petisco, jetpack)\n"
    "  /guardar <item>     — pet guarda item na mochila\n"
    "  /moedas             — mostra saldo de Pesticoins"
)

ITEM_ALIASES: dict[str, str] = {
    "bolinha": "ball",
    "bola": "ball",
    "ball": "ball",
    "notebook": "notebook",
    "pc": "notebook",
    "computador": "notebook",
    "jetpack": "jetpack",
    "laser": "laser",
    "musica": "music_box",
    "caixa": "music_box",
    "music_box": "music_box",
    "petisco": "treat",
    "biscoito": "treat",
    "treat": "treat",
}


def _strip_accents(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(ch))


def parse_and_run_command(line: str, handlers: dict) -> dict:
    raw = str(line or "").strip()
    if not raw:
        return {"ok": False, "output": "Digite /ajuda para ver os comandos do PetOS."}
    parts = raw.split()
    cmd = _strip_accents(parts[0].lower())
    if not cmd.startswith("/"):
        cmd = "/" + cmd
    arg = " ".join(parts[1:]).strip()
    arg_key = _strip_accents(arg.lower())
    if cmd in ("/ajuda", "/help", "/?"):
        return {"ok": True, "app": "studio", "output": TERMINAL_HELP}
    if cmd in ("/noticias", "/noticia", "/news"):
        fn = handlers.get("news")
        return {"ok": True, "app": "news", "output": fn(arg) if fn else "Módulo de notícias indisponível."}
    if cmd in ("/clima", "/tempo", "/weather"):
        fn = handlers.get("weather")
        return {"ok": True, "app": "weather", "output": fn(arg) if fn else "Módulo de clima indisponível."}
    if cmd in ("/dolar", "/cotacao", "/cotacoes", "/mercado", "/btc"):
        fn = handlers.get("markets")
        return {"ok": True, "app": "markets", "output": fn(arg) if fn else "Módulo de cotações indisponível."}
    if cmd in ("/saude", "/pc", "/sistema", "/bateria", "/health"):
        fn = handlers.get("health")
        return {"ok": True, "app": "health", "output": fn(arg) if fn else "Monitor de saúde indisponível."}
    if cmd in ("/foco", "/pomodoro", "/focus"):
        fn = handlers.get("focus")
        return {"ok": True, "app": "focus", "output": fn(arg) if fn else "Timer de foco indisponível."}
    if cmd in ("/tocar", "/musica", "/melodia", "/studio"):
        fn = handlers.get("studio")
        return {"ok": True, "app": "studio", "output": fn(arg) if fn else "Estúdio criativo indisponível."}
    if cmd in ("/relatorio", "/resumo", "/report"):
        fn = handlers.get("report")
        return {"ok": True, "app": "studio", "output": fn(arg) if fn else "Relatório indisponível."}
    if cmd in ("/mochila", "/itens", "/inventario"):
        fn = handlers.get("backpack")
        return {"ok": True, "app": "focus", "output": fn(arg) if fn else "Mochila indisponível."}
    if cmd in ("/pegar", "/tirar"):
        item_id = ITEM_ALIASES.get(arg_key, arg_key)
        fn = handlers.get("take")
        return {"ok": True, "app": "focus", "output": fn(item_id) if fn else f"Não consegui pegar '{arg}'."}
    if cmd in ("/guardar", "/recolher"):
        item_id = ITEM_ALIASES.get(arg_key, arg_key)
        fn = handlers.get("stow")
        return {"ok": True, "app": "focus", "output": fn(item_id) if fn else f"Não consegui guardar '{arg}'."}
    if cmd in ("/moedas", "/loja", "/pesticoins"):
        fn = handlers.get("coins")
        return {"ok": True, "app": "studio", "output": fn(arg) if fn else "Loja indisponível."}
    return {"ok": False, "output": f"Comando desconhecido: {cmd}. Digite /ajuda para ver os comandos."}
