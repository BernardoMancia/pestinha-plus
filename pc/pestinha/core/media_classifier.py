from __future__ import annotations

import random
import re

from .vision_context import is_sensitive_window

MUSIC_PROCESSES = {
    "spotify.exe", "music.ui.exe", "applemusic.exe", "tidal.exe", "deezer.exe",
    "foobar2000.exe", "aimp.exe", "winamp.exe", "musicbee.exe", "vlc.exe", "itunes.exe",
}
BROWSER_PROCESSES = {
    "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "opera_gx.exe",
    "brave.exe", "vivaldi.exe", "chromium.exe", "waterfox.exe", "zen.exe",
}
WHATSAPP_PROCESSES = {"whatsapp.exe", "whatsapp.root.exe"}
TELEGRAM_PROCESSES = {"telegram.exe", "unigram.exe", "kotatogram.exe"}
CALL_PROCESSES = {"discord.exe", "teams.exe", "ms-teams.exe", "zoom.exe", "skype.exe"}

_MUSIC_HINTS = (
    "official video", "official music video", "official audio", "lyric", "lyrics",
    "clipe oficial", "áudio oficial", "audio oficial", "acústico", "acustico",
    "remix", "live session", "ao vivo", "feat.", "ft.", "vevo", "topic",
    "lo-fi", "lofi", "beats to", "playlist", "full album", "soundtrack", "ost",
    "spotify", "youtube music", "deezer", "soundcloud", "music", "música",
)
_TITLE_CLEAN_SUFFIX = re.compile(
    r"\s*[-–—|]\s*(?:youtube|youtube music|spotify|mozilla firefox|google chrome|microsoft edge|opera|brave|vlc media player).*$",
    re.I,
)
_NOTIFICATION_PREFIX = re.compile(r"^\(\d+\+?\)\s*")


def _clean_title(raw: str) -> str:
    txt = _NOTIFICATION_PREFIX.sub("", str(raw or "").strip())
    txt = _TITLE_CLEAN_SUFFIX.sub("", txt).strip()
    return txt[:120]


def _looks_like_music(title: str, artist: str, app_id: str, process: str, window_title: str = "") -> bool:
    low_t = (title or "").lower()
    low_a = (artist or "").lower()
    low_app = (app_id or "").lower()
    low_p = (process or "").lower()
    low_w = (window_title or "").lower()
    if low_p in MUSIC_PROCESSES:
        return True
    if any(k in low_app for k in ("spotify", "music", "deezer", "tidal", "applemusic", "soundcloud")):
        return True
    if any(k in low_t or k in low_w for k in ("youtube music", "spotify", "deezer", "soundcloud")):
        return True
    if any(h in low_t or h in low_a for h in _MUSIC_HINTS):
        return True
    video_hints = (
        "aula", "tutorial", "como ", "podcast", "cortes", "gameplay", "review",
        "unboxing", "live ", "notícias", "noticias", "react", "vlog", "episódio",
        "episodio", "ep.", "entrevista", "documentário", "documentario", "curso",
    )
    if any(w in low_t for w in video_hints):
        return False
    if " - " in title:
        parts = [p.strip() for p in title.split(" - ", 1)]
        if len(parts) == 2 and 2 <= len(parts[0]) <= 40 and 2 <= len(parts[1]) <= 60:
            return True
    is_youtube_tab = "youtube" in low_w or "youtube" in low_app
    if not is_youtube_tab and artist and len(artist.strip()) >= 2:
        if "youtube" not in low_a and "whatsapp" not in low_a and "telegram" not in low_a:
            return True
    return False


def _split_artist_title(title: str, artist: str) -> tuple[str, str]:
    clean_t = _clean_title(title)
    clean_a = str(artist or "").strip()[:80]
    if clean_a and clean_a.lower() in ("youtube", "firefox", "chrome", "edge", "whatsapp", "telegram"):
        clean_a = ""
    if not clean_a and " - " in clean_t:
        left, right = [x.strip() for x in clean_t.split(" - ", 1)]
        if 2 <= len(left) <= 42 and 2 <= len(right) <= 75:
            clean_a, clean_t = left, right
    return clean_t, clean_a


def classify_media(audio_sessions: list[dict] | None, gsmtc: dict | None) -> dict:
    sessions = [s for s in (audio_sessions or []) if float(s.get("peak", 0.0) or 0.0) >= 0.015]
    sessions.sort(key=lambda s: -float(s.get("peak", 0.0) or 0.0))

    g = gsmtc if isinstance(gsmtc, dict) else {}
    g_playing = str(g.get("status", "")).lower() == "playing"
    g_title = str(g.get("title", "") or "").strip()
    g_artist = str(g.get("artist", "") or "").strip()
    g_app = str(g.get("app_id", "") or "").strip()
    if is_sensitive_window(g_app, f"{g_title} {g_artist}"):
        g_playing = False
        g_title = ""
        g_artist = ""

    filtered_sessions = []
    for s in sessions:
        proc = str(s.get("process", "") or "").lower()
        raw_titles = [str(t or "") for t in (s.get("titles") or [])]
        if is_sensitive_window(proc, ""):
            continue
        if raw_titles and any(is_sensitive_window(proc, t) for t in raw_titles):
            continue
        filtered_sessions.append(dict(s, titles=raw_titles))
    sessions = filtered_sessions

    for s in sessions:
        proc = str(s.get("process", "") or "").lower()
        titles = [str(t or "") for t in (s.get("titles") or [])]
        joined = " | ".join(titles).lower()
        if proc in WHATSAPP_PROCESSES or (proc in BROWSER_PROCESSES and "whatsapp" in joined):
            return {
                "kind": "whatsapp_audio",
                "title": "Áudio do WhatsApp",
                "artist": "",
                "source": "WhatsApp",
                "process": proc,
                "peak": float(s.get("peak", 0.0)),
            }
        if proc in TELEGRAM_PROCESSES or (proc in BROWSER_PROCESSES and "telegram" in joined):
            return {
                "kind": "telegram_audio",
                "title": "Áudio do Telegram",
                "artist": "",
                "source": "Telegram",
                "process": proc,
                "peak": float(s.get("peak", 0.0)),
            }

    if g_playing and (g_title or g_artist):
        g_app_low = g_app.lower()
        if "whatsapp" in g_app_low:
            return {"kind": "whatsapp_audio", "title": "Áudio do WhatsApp", "artist": "", "source": "WhatsApp", "process": g_app, "peak": 0.5}
        if "telegram" in g_app_low:
            return {"kind": "telegram_audio", "title": "Áudio do Telegram", "artist": "", "source": "Telegram", "process": g_app, "peak": 0.5}

    top_proc = str(sessions[0].get("process", "")).lower() if sessions else ""
    top_titles = [str(t or "") for t in (sessions[0].get("titles") or [])] if sessions else []
    top_peak = float(sessions[0].get("peak", 0.0)) if sessions else (0.4 if g_playing else 0.0)
    top_title = top_titles[0] if top_titles else ""

    for s in sessions:
        proc = str(s.get("process", "") or "").lower()
        if proc in CALL_PROCESSES:
            return {
                "kind": "voice_call",
                "title": "Chamada de voz",
                "artist": "",
                "source": proc.replace(".exe", "").capitalize(),
                "process": proc,
                "peak": float(s.get("peak", 0.0)),
            }

    if g_playing and (g_title or g_artist):
        if _looks_like_music(g_title, g_artist, g_app, top_proc, window_title=top_title):
            t_clean, a_clean = _split_artist_title(g_title, g_artist)
            src = "Spotify" if "spotify" in g_app.lower() or top_proc == "spotify.exe" else (
                "YouTube Music" if "music" in top_title.lower() else "Música"
            )
            return {
                "kind": "music",
                "title": t_clean or g_title,
                "artist": a_clean,
                "source": src,
                "process": top_proc or g_app,
                "peak": top_peak,
            }
        if "youtube" in top_title.lower() or "youtube" in g_app.lower() or top_proc in BROWSER_PROCESSES:
            return {
                "kind": "youtube_video",
                "title": _clean_title(g_title or top_title),
                "artist": g_artist,
                "source": "YouTube",
                "process": top_proc or g_app,
                "peak": top_peak,
            }

    if sessions:
        if top_proc in MUSIC_PROCESSES:
            t_clean, a_clean = _split_artist_title(top_title, "")
            return {
                "kind": "music",
                "title": t_clean or "Faixa tocando",
                "artist": a_clean,
                "source": top_proc.replace(".exe", "").capitalize(),
                "process": top_proc,
                "peak": top_peak,
            }
        if top_proc in BROWSER_PROCESSES:
            low_t = top_title.lower()
            if "youtube" in low_t:
                cleaned = _clean_title(top_title)
                if _looks_like_music(cleaned, "", "", top_proc):
                    t_clean, a_clean = _split_artist_title(cleaned, "")
                    return {
                        "kind": "music",
                        "title": t_clean,
                        "artist": a_clean,
                        "source": "YouTube Music" if "youtube music" in low_t else "YouTube",
                        "process": top_proc,
                        "peak": top_peak,
                    }
                return {
                    "kind": "youtube_video",
                    "title": cleaned or "Vídeo no YouTube",
                    "artist": "",
                    "source": "YouTube",
                    "process": top_proc,
                    "peak": top_peak,
                }
            if any(k in low_t for k in ("spotify", "deezer", "soundcloud", "music")):
                t_clean, a_clean = _split_artist_title(top_title, "")
                return {
                    "kind": "music",
                    "title": t_clean or "Música no navegador",
                    "artist": a_clean,
                    "source": "Navegador",
                    "process": top_proc,
                    "peak": top_peak,
                }
        return {
            "kind": "other",
            "title": _clean_title(top_title) or top_proc.replace(".exe", ""),
            "artist": "",
            "source": top_proc.replace(".exe", ""),
            "process": top_proc,
            "peak": top_peak,
        }

    return {"kind": "none", "title": "", "artist": "", "source": "", "process": "", "peak": 0.0}


class MediaTracker:
    def __init__(self, comment_cooldown_s: float = 20.0):
        self.comment_cooldown_s = max(2.0, float(comment_cooldown_s))
        self.current: dict = {"kind": "none", "title": "", "artist": "", "source": "", "process": "", "peak": 0.0, "duration_s": 0.0}
        self._last_key = ""
        self._started_at = 0.0
        self._silent_since = 0.0
        self._last_comment_t = -1e9
        self._voice_milestone_done: set[int] = set()

    def update(self, audio_sessions: list[dict] | None, gsmtc: dict | None, now: float) -> dict | None:
        info = classify_media(audio_sessions, gsmtc)
        kind = info["kind"]
        if kind == "none":
            if self._silent_since <= 0.0:
                self._silent_since = now
            if (now - self._silent_since) >= 3.5:
                self._last_key = ""
                self._started_at = 0.0
                self._voice_milestone_done.clear()
                self.current = dict(info, duration_s=0.0)
            return None

        self._silent_since = 0.0
        key = f"{kind}:{info['artist'].lower()}:{info['title'].lower()}"
        if key != self._last_key:
            self._last_key = key
            self._started_at = now
            self._voice_milestone_done.clear()
            self.current = dict(info, duration_s=0.0)
            if kind in ("music", "youtube_video", "whatsapp_audio", "telegram_audio", "voice_call"):
                if (now - self._last_comment_t) >= self.comment_cooldown_s or kind in ("whatsapp_audio", "telegram_audio"):
                    self._last_comment_t = now
                    return dict(self.current, trigger="started", bucket="short")
            return None

        dur = max(0.0, now - self._started_at)
        self.current = dict(info, duration_s=dur)
        if kind in ("whatsapp_audio", "telegram_audio"):
            for milestone, bucket in ((15, "medium"), (45, "long"), (120, "podcast")):
                if dur >= milestone and milestone not in self._voice_milestone_done:
                    self._voice_milestone_done.add(milestone)
                    self._last_comment_t = now
                    return dict(self.current, trigger="milestone", bucket=bucket)
        return None


def comment_for_media(event: dict, pet_id: str, pet_name: str, plays: int = 1, cognitive=None) -> str:
    kind = str(event.get("kind", "other"))
    title = str(event.get("title", "") or "").strip()
    artist = str(event.get("artist", "") or "").strip()
    bucket = str(event.get("bucket", "short"))
    dur = int(round(float(event.get("duration_s", 0.0))))
    owner = cognitive.get_owner_name() if cognitive is not None else ""
    tag = f", {owner}" if owner else ""

    prefix = ""
    if pet_id == "mimir":
        prefix = "Hmpf. "
    elif pet_id == "lula":
        prefix = "Companheiro, veja bem: "
    elif pet_id == "jorge":
        prefix = "Mindset sonoro! "
    elif pet_id == "palacio":
        prefix = "Opa, trilha sonora aprovada! "
    elif pet_id == "lupy":
        prefix = "Mixagem de respeito! "
    elif pet_id == "dokkie":
        prefix = "Au-au! "
    elif pet_id == "delphy":
        prefix = "Som ótimo pro ateliê: "
    elif pet_id == "luke":
        prefix = "Ebaaa! "

    if kind == "music":
        song_txt = f"'{title}' ({artist})" if artist else f"'{title}'"
        if plays >= 4:
            opts = [
                f"{prefix}De novo {song_txt}?! Já é a {plays}ª vez juntos — virou nosso hino oficial{tag}!",
                f"{prefix}{song_txt} pela {plays}ª vez! Já decorei até a batida no meu hipocampo!",
            ]
        elif plays >= 2:
            opts = [
                f"{prefix}Opa, reconheci! {song_txt} — já ouvimos isso {plays} vezes e eu curto demais!",
                f"{prefix}Solta o som! {song_txt} de volta na playlist{tag}!",
            ]
        else:
            opts = [
                f"{prefix}Uau, som novo! Tocando {song_txt} — já vou dançar no ritmo!",
                f"{prefix}Bela escolha{tag}: {song_txt}! Minhas sinapses musicais adoraram.",
                f"{prefix}Aumenta aí! {song_txt} tá fazendo meu núcleo de dopamina pulsar!",
            ]
        return random.choice(opts)

    if kind == "youtube_video":
        short_t = title[:64] + ("..." if len(title) > 64 else "")
        opts = [
            f"{prefix}Modo YouTube ligado: '{short_t}'. Vou assistir do cantinho!",
            f"{prefix}Opa, '{short_t}' no YouTube! Posso pegar pipoca virtual{tag}?",
            f"{prefix}Assistindo '{short_t}' — se for bom, vou guardar na minha memória!",
        ]
        return random.choice(opts)

    if kind == "whatsapp_audio":
        if bucket == "podcast":
            return f"{prefix}Áudio de {dur}s no WhatsApp?! Isso aí já é um podcast completo, coloca no 2x{tag}!"
        if bucket == "long":
            return f"{prefix}Eita, já passou de {dur}s esse áudio do WhatsApp! Já peguei a pipoca pra fofoca!"
        if bucket == "medium":
            return f"{prefix}Áudio no Zap continua rolando ({dur}s)... tô curioso, mas fingindo que não tô ouvindo!"
        return random.choice([
            f"{prefix}Opa, áudio chegando no WhatsApp! Será que é fofoca boa ou textão falado?",
            f"{prefix}Escutei um áudio do Zap! Se passar de 1 minuto eu já peço velocidade 2x{tag}!",
        ])

    if kind == "telegram_audio":
        if bucket in ("long", "podcast"):
            return f"{prefix}Áudio de {dur}s no Telegram! Quase um episódio inteiro de rádio{tag}!"
        if bucket == "medium":
            return f"{prefix}Telegram falando sem parar ({dur}s)... esse assunto parece sério!"
        return random.choice([
            f"{prefix}Mensagem de áudio no Telegram detectada! Orelhas digitais em alerta!",
            f"{prefix}Opa, áudio no Telegram! Adoro acompanhar as novidades contigo{tag}.",
        ])

    if kind == "voice_call":
        src = event.get("source") or "call"
        return f"{prefix}Detectei call no {src}! Vou ficar comportadinho aqui do lado."

    return f"{prefix}Ouvindo som vindo de {event.get('source') or 'suas saídas de áudio'}!"
