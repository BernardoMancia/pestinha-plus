from __future__ import annotations

import gzip
import html
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from ..store import read_json, write_json

MAX_FEED_BYTES = 1024 * 1024
MAX_CUSTOM_FEEDS = 6
MAX_ACTIVE_FEEDS = 12
MAX_ARTICLES = 80
MAX_SEEN_KEYS = 150

PT_BR_FEEDS: list[dict] = [
    {
        "id": "g1_ultimas",
        "name": "g1 — últimas",
        "category": "Brasil",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/",
        "publisher": "https://g1.globo.com/",
    },
    {
        "id": "agencia_brasil_ultimas",
        "name": "Agência Brasil — últimas",
        "category": "Brasil",
        "language": "pt-BR",
        "url": "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml",
        "publisher": "https://agenciabrasil.ebc.com.br/",
    },
    {
        "id": "bbc_brasil",
        "name": "BBC News Brasil",
        "category": "Mundo",
        "language": "pt-BR",
        "url": "https://feeds.bbci.co.uk/portuguese/rss.xml",
        "publisher": "https://www.bbc.com/portuguese",
    },
    {
        "id": "g1_mundo",
        "name": "g1 — mundo",
        "category": "Mundo",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/mundo/",
        "publisher": "https://g1.globo.com/mundo/",
    },
    {
        "id": "g1_economia",
        "name": "g1 — economia",
        "category": "Economia",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/economia/",
        "publisher": "https://g1.globo.com/economia/",
    },
    {
        "id": "agencia_brasil_economia",
        "name": "Agência Brasil — economia",
        "category": "Economia",
        "language": "pt-BR",
        "url": "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml",
        "publisher": "https://agenciabrasil.ebc.com.br/economia",
    },
    {
        "id": "infomoney",
        "name": "InfoMoney",
        "category": "Bolsa e Mercados",
        "language": "pt-BR",
        "url": "https://www.infomoney.com.br/feed/",
        "publisher": "https://www.infomoney.com.br/",
    },
    {
        "id": "money_times",
        "name": "Money Times",
        "category": "Bolsa e Mercados",
        "language": "pt-BR",
        "url": "https://www.moneytimes.com.br/feed/",
        "publisher": "https://www.moneytimes.com.br/",
    },
    {
        "id": "livecoins",
        "name": "Livecoins",
        "category": "Criptomoedas",
        "language": "pt-BR",
        "url": "https://livecoins.com.br/feed/",
        "publisher": "https://livecoins.com.br/",
    },
    {
        "id": "tecnoblog",
        "name": "Tecnoblog",
        "category": "Tecnologia",
        "language": "pt-BR",
        "url": "https://tecnoblog.net/feed/",
        "publisher": "https://tecnoblog.net/",
    },
    {
        "id": "canaltech",
        "name": "Canaltech",
        "category": "Tecnologia",
        "language": "pt-BR",
        "url": "https://canaltech.com.br/rss/",
        "publisher": "https://canaltech.com.br/",
    },
    {
        "id": "g1_tecnologia",
        "name": "g1 — tecnologia",
        "category": "Tecnologia",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/tecnologia/",
        "publisher": "https://g1.globo.com/tecnologia/",
    },
    {
        "id": "g1_games",
        "name": "g1 — games",
        "category": "Games",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/pop-arte/games/",
        "publisher": "https://g1.globo.com/pop-arte/games/",
    },
    {
        "id": "ign_brasil",
        "name": "IGN Brasil",
        "category": "Games",
        "language": "pt-BR",
        "url": "https://br.ign.com/feed.xml",
        "publisher": "https://br.ign.com/",
    },
    {
        "id": "g1_ciencia",
        "name": "g1 — ciência e saúde",
        "category": "Ciência",
        "language": "pt-BR",
        "url": "https://g1.globo.com/rss/g1/ciencia-e-saude/",
        "publisher": "https://g1.globo.com/ciencia/",
    },
    {
        "id": "ge_esportes",
        "name": "ge — esportes",
        "category": "Esportes",
        "language": "pt-BR",
        "url": "https://ge.globo.com/rss/ge/",
        "publisher": "https://ge.globo.com/",
    },
]

PT_BR_CATEGORIES: tuple[str, ...] = (
    "Brasil",
    "Mundo",
    "Economia",
    "Bolsa e Mercados",
    "Criptomoedas",
    "Tecnologia",
    "Games",
    "Ciência",
    "Esportes",
)

DEFAULT_CATEGORIES: tuple[str, ...] = ("Brasil", "Tecnologia", "Games", "Economia")

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def safe_https_url(raw: str) -> str:
    txt = str(raw or "").strip()
    parsed = urllib.parse.urlsplit(txt)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("Use uma URL HTTPS válida.")
    if parsed.username or parsed.password:
        raise ValueError("URLs com usuário ou senha não são permitidas.")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
        raise ValueError("Endereços locais não são permitidos em feeds RSS.")
    return urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path, parsed.query, ""))


def strip_html(raw: str, max_len: int = 420) -> str:
    if not raw:
        return ""
    cleaned = _TAG_RE.sub(" ", str(raw))
    cleaned = html.unescape(cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    return tag.lower()


def parse_feed_xml(raw_bytes: bytes, source_url: str, *, publisher: str = "", category: str = "Brasil", limit: int = 20) -> list[dict]:
    base = safe_https_url(source_url)
    payload = raw_bytes
    if payload[:2] == b"\x1f\x8b":
        payload = gzip.decompress(payload)
    if len(payload) > MAX_FEED_BYTES * 2:
        raise ValueError("Feed excede o limite de tamanho permitido.")
    head = payload[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        raise ValueError("Feeds com DTD/ENTITY não são permitidos.")
    root = ET.fromstring(payload)
    items: list[dict] = []
    for elem in root.iter():
        lname = _local_name(elem.tag)
        if lname not in ("item", "entry"):
            continue
        title = ""
        link = ""
        snippet = ""
        date = ""
        for child in elem:
            cname = _local_name(child.tag)
            ctext = (child.text or "").strip()
            if cname == "title" and not title:
                title = strip_html(ctext, max_len=240)
            elif cname in ("description", "summary", "content", "encoded") and not snippet:
                snippet = strip_html(ctext, max_len=420)
            elif cname in ("pubdate", "published", "updated") and not date:
                date = ctext[:64]
            elif cname == "link" and not link:
                href = child.attrib.get("href", "").strip()
                rel = child.attrib.get("rel", "").strip().lower()
                cand = href if href and rel in ("", "alternate") else ctext
                if cand:
                    link = cand
        if not title:
            continue
        try:
            final_link = safe_https_url(urllib.parse.urljoin(base, link)) if link else base
        except ValueError:
            final_link = base
        items.append({
            "title": title,
            "link": final_link,
            "snippet": snippet,
            "date": date,
            "source": base,
            "publisher": publisher or urllib.parse.urlsplit(base).hostname or "RSS",
            "category": category,
            "language": "pt-BR",
        })
        if len(items) >= limit:
            break
    return items


def fetch_feed(url: str, *, publisher: str = "", category: str = "Brasil", timeout: float = 8.0, limit: int = 16) -> list[dict]:
    clean_url = safe_https_url(url)
    req = urllib.request.Request(
        clean_url,
        headers={
            "User-Agent": "PestinhaPlus/3.3 (+https://github.com/BernardoMancia/pestinha-plus)",
            "Accept-Encoding": "gzip",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_FEED_BYTES + 1)
        if len(data) > MAX_FEED_BYTES:
            raise ValueError("Feed maior que 1 MB.")
        if resp.headers.get("Content-Encoding", "").lower() == "gzip" and data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
    return parse_feed_xml(data, clean_url, publisher=publisher, category=category, limit=limit)


def comment_headline(article: dict, pet_id: str = "bryan", pet_name: str = "Bryan") -> str:
    source = str(article.get("publisher") or "Notícias").strip()
    title = str(article.get("title") or "").strip()
    if len(title) > 145:
        title = title[:142].rstrip() + "…"
    prefixes = {
        "bryan": f"Olha o que saiu em {source}: ",
        "jorge": f"Atenção pro radar de alta performance ({source}): ",
        "mimir": f"Hmpf. Notícia de {source}: ",
        "luna": f"Descobri uma novidade em {source}: ",
        "lula": f"Companheiro, manchete de {source}: ",
    }
    prefix = prefixes.get(pet_id, f"{pet_name} leu em {source}: ")
    return f"{prefix}{title}"


class NewsRadarState:
    def __init__(self, path: Path | None = None, raw: dict | None = None):
        self.path = Path(path) if path is not None else None
        self.categories: list[str] = list(DEFAULT_CATEGORIES)
        self.custom_feeds: list[str] = []
        self.interval_min: int = 20
        self.auto_announce: bool = True
        self.articles: list[dict] = []
        self.seen_keys: list[str] = []
        self.last_fetch_at: float = 0.0
        self.last_announced_at: float = 0.0
        self.last_error: str = ""
        self.total_read: int = 0
        self.dirty: bool = False
        if raw is not None:
            self._load_dict(raw)
        elif self.path is not None:
            self.load()

    def _load_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        cats = data.get("categories")
        if isinstance(cats, list):
            valid = [c for c in cats if c in PT_BR_CATEGORIES]
            if valid:
                self.categories = valid
        custom = data.get("custom_feeds")
        if isinstance(custom, list):
            out = []
            for u in custom[:MAX_CUSTOM_FEEDS]:
                try:
                    cu = safe_https_url(str(u))
                    if cu not in out:
                        out.append(cu)
                except ValueError:
                    continue
            self.custom_feeds = out
        self.interval_min = max(10, min(120, int(data.get("interval_min", 20) or 20)))
        self.auto_announce = bool(data.get("auto_announce", True))
        arts = data.get("articles")
        if isinstance(arts, list):
            self.articles = [dict(a) for a in arts[:MAX_ARTICLES] if isinstance(a, dict) and a.get("title")]
        seen = data.get("seen_keys")
        if isinstance(seen, list):
            self.seen_keys = [str(x) for x in seen[-MAX_SEEN_KEYS:]]
        self.last_fetch_at = float(data.get("last_fetch_at", 0.0) or 0.0)
        self.last_announced_at = float(data.get("last_announced_at", 0.0) or 0.0)
        self.last_error = str(data.get("last_error", "") or "")
        self.total_read = max(0, int(data.get("total_read", 0) or 0))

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
        return {
            "version": 1,
            "categories": list(self.categories),
            "custom_feeds": list(self.custom_feeds),
            "interval_min": self.interval_min,
            "auto_announce": self.auto_announce,
            "articles": list(self.articles[:MAX_ARTICLES]),
            "seen_keys": list(self.seen_keys[-MAX_SEEN_KEYS:]),
            "last_fetch_at": self.last_fetch_at,
            "last_announced_at": self.last_announced_at,
            "last_error": self.last_error,
            "total_read": self.total_read,
        }

    def set_categories(self, categories: list[str]):
        valid = [c for c in categories if c in PT_BR_CATEGORIES]
        self.categories = valid or list(DEFAULT_CATEGORIES)
        self.dirty = True

    def add_custom_feed(self, url: str) -> str:
        clean = safe_https_url(url)
        if clean not in self.custom_feeds:
            if len(self.custom_feeds) >= MAX_CUSTOM_FEEDS:
                raise ValueError(f"Limite de {MAX_CUSTOM_FEEDS} feeds personalizados atingido.")
            self.custom_feeds.append(clean)
            self.dirty = True
        return clean

    def remove_custom_feed(self, url: str) -> bool:
        if url in self.custom_feeds:
            self.custom_feeds.remove(url)
            self.dirty = True
            return True
        return False

    def active_feed_specs(self) -> list[dict]:
        chosen: list[dict] = []
        seen_urls: set[str] = set()
        for cat in self.categories:
            for feed in PT_BR_FEEDS:
                if feed["category"] == cat and feed["url"] not in seen_urls:
                    seen_urls.add(feed["url"])
                    chosen.append(dict(feed))
                    break
        if len(chosen) < 6:
            for cat in self.categories:
                for feed in PT_BR_FEEDS:
                    if feed["category"] == cat and feed["url"] not in seen_urls and len(chosen) < 6:
                        seen_urls.add(feed["url"])
                        chosen.append(dict(feed))
        for u in self.custom_feeds:
            if u not in seen_urls and len(chosen) < MAX_ACTIVE_FEEDS:
                seen_urls.add(u)
                chosen.append({
                    "id": f"custom_{len(chosen)}",
                    "name": urllib.parse.urlsplit(u).hostname or "Seu feed PT-BR",
                    "category": "Personalizado",
                    "language": "pt-BR",
                    "url": u,
                })
        return chosen[:MAX_ACTIVE_FEEDS]

    @staticmethod
    def article_key(article: dict) -> str:
        return f"{article.get('link', '')}|{article.get('title', '')}"

    def refresh(self, fetcher=None) -> dict:
        fn = fetcher or fetch_feed
        specs = self.active_feed_specs()
        groups: list[list[dict]] = []
        errors: list[str] = []
        for spec in specs:
            try:
                rows = fn(spec["url"], publisher=spec["name"], category=spec["category"])
                if rows:
                    groups.append(rows)
            except Exception as err:
                errors.append(f"{spec['name']}: {err}")
        merged: list[dict] = []
        unique: set[str] = set()
        for idx in range(25):
            for grp in groups:
                if idx < len(grp) and len(merged) < MAX_ARTICLES:
                    art = grp[idx]
                    k = self.article_key(art)
                    if k not in unique:
                        unique.add(k)
                        merged.append(art)
        if merged:
            self.articles = merged
            self.last_fetch_at = round(time.time(), 2)
        self.last_error = " | ".join(errors[:3])
        self.dirty = True
        return {
            "ok": bool(merged),
            "count": len(self.articles),
            "sources_ok": len(groups),
            "error": self.last_error,
        }

    def next_unread(self, now_wall: float | None = None, force: bool = False) -> dict | None:
        now = time.time() if now_wall is None else float(now_wall)
        if not force:
            if not self.auto_announce or not self.articles:
                return None
            if now - self.last_announced_at < self.interval_min * 60.0:
                return None
        seen = set(self.seen_keys)
        for art in self.articles:
            if self.article_key(art) not in seen:
                return dict(art)
        return dict(self.articles[0]) if (force and self.articles) else None

    def mark_shown(self, article: dict, now_wall: float | None = None):
        now = time.time() if now_wall is None else float(now_wall)
        k = self.article_key(article)
        if k in self.seen_keys:
            self.seen_keys.remove(k)
        self.seen_keys.append(k)
        self.seen_keys = self.seen_keys[-MAX_SEEN_KEYS:]
        self.last_announced_at = round(now, 2)
        self.total_read += 1
        self.dirty = True
