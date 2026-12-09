from __future__ import annotations

from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
import sqlite3
import threading
import time

import numpy as np

_TOKEN_RX = re.compile(r"[a-zA-Z0-9À-ÿ]{2,}")


def fallback_hash_embedding(text: str, dim: int = 128) -> np.ndarray:
    vec = np.zeros(int(dim), dtype=np.float32)
    clean = str(text or "").strip().lower()
    if not clean:
        return vec
    tokens = _TOKEN_RX.findall(clean)
    features: list[str] = list(tokens)
    for tok in tokens:
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features.append(tok[i:i + 3])
    if not features:
        features = [clean[:16]]
    for feat in features[:180]:
        h = hashlib.blake2b(feat.encode("utf-8", errors="ignore"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec /= norm
    return vec


def normalize_embedding(raw) -> np.ndarray | None:
    if raw is None:
        return None
    try:
        arr = np.asarray(raw, dtype=np.float32).reshape(-1)
    except Exception:
        return None
    if arr.size < 16 or not np.isfinite(arr).all():
        return None
    norm = float(np.linalg.norm(arr))
    if norm <= 1e-8:
        return None
    return (arr / norm).astype(np.float32)


class SemanticVectorMemory:
    def __init__(self, db_path: Path | None = None, *, max_entries: int = 50000):
        self.db_path = Path(db_path) if db_path is not None else None
        self.max_entries = max(500, int(max_entries))
        self._lock = threading.RLock()
        self._mem_conn: sqlite3.Connection | None = None
        if self.db_path is None:
            self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._ensure_schema(self._mem_conn)

    @staticmethod
    def _ensure_schema(conn: sqlite3.Connection):
        conn.execute(
            "CREATE TABLE IF NOT EXISTS memories ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "ts REAL NOT NULL, "
            "kind TEXT NOT NULL, "
            "text TEXT NOT NULL, "
            "tags TEXT NOT NULL, "
            "dim INTEGER NOT NULL, "
            "model TEXT NOT NULL, "
            "vec BLOB NOT NULL)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mem_ts ON memories(ts DESC)")
        conn.commit()

    @contextmanager
    def _connect(self, *, create: bool = True):
        if self.db_path is None:
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._ensure_schema(self._mem_conn)
            yield self._mem_conn
            return
        if not create and not self.db_path.is_file():
            yield None
            return
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        try:
            self._ensure_schema(conn)
            yield conn
        finally:
            conn.close()

    def close(self):
        with self._lock:
            if self._mem_conn is not None:
                try:
                    self._mem_conn.close()
                except Exception:
                    pass
                self._mem_conn = None

    def remember(
        self,
        text: str,
        *,
        kind: str = "episodic",
        tags: str = "",
        embed_fn=None,
        model_name: str = "hash128",
    ) -> int:
        clean = " ".join(str(text or "").split())[:500]
        if not clean:
            return 0
        vec = None
        used_model = model_name
        if callable(embed_fn):
            try:
                raw_v = embed_fn(clean)
                vec = normalize_embedding(raw_v)
                if vec is not None:
                    used_model = model_name or "nomic-embed-text"
            except Exception:
                vec = None
        if vec is None:
            vec = fallback_hash_embedding(clean, dim=128)
            used_model = "hash128"

        with self._lock:
            with self._connect(create=True) as conn:
                if conn is None:
                    return 0
                cur = conn.execute(
                    "INSERT INTO memories (ts, kind, text, tags, dim, model, vec) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (round(time.time(), 2), str(kind or "episodic")[:28], clean, str(tags or "")[:120], int(vec.size), str(used_model)[:48], vec.tobytes()),
                )
                row_id = int(cur.lastrowid or 0)
                cnt = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
                if cnt > self.max_entries:
                    drop_n = cnt - self.max_entries
                    conn.execute(
                        "DELETE FROM memories WHERE id IN (SELECT id FROM memories ORDER BY ts ASC LIMIT ?)",
                        (drop_n,),
                    )
                conn.commit()
                return row_id

    def search(self, query: str, *, top_k: int = 5, embed_fn=None) -> list[dict]:
        q_clean = " ".join(str(query or "").split())[:300]
        if not q_clean:
            return []
        q_ext = None
        if callable(embed_fn):
            try:
                q_ext = normalize_embedding(embed_fn(q_clean))
            except Exception:
                q_ext = None
        q_hash = fallback_hash_embedding(q_clean, dim=128)
        q_tokens = set(_TOKEN_RX.findall(q_clean.lower()))

        with self._lock:
            with self._connect(create=False) as conn:
                if conn is None:
                    return []
                rows = conn.execute(
                    "SELECT id, ts, kind, text, tags, dim, model, vec FROM memories ORDER BY ts DESC LIMIT 6000"
                ).fetchall()

        scored: list[tuple[float, dict]] = []
        by_dim: dict[int, list[tuple[dict, bytes]]] = {}
        for rid, ts, kind, txt, tags, dim, model, blob in rows:
            meta = {"id": rid, "ts": ts, "kind": kind, "text": txt, "tags": tags, "dim": dim, "model": model}
            by_dim.setdefault(int(dim), []).append((meta, blob))

        for dim, items in by_dim.items():
            q_vec = None
            if q_ext is not None and q_ext.size == dim:
                q_vec = q_ext
            elif dim == q_hash.size:
                q_vec = q_hash

            if q_vec is not None and items:
                mat = np.frombuffer(b"".join(b for _, b in items), dtype=np.float32).reshape(len(items), dim)
                sims = mat @ q_vec
                for (meta, _), sim in zip(items, sims.tolist()):
                    lex = 0.0
                    if q_tokens:
                        t_toks = set(_TOKEN_RX.findall(meta["text"].lower()))
                        if t_toks:
                            lex = len(q_tokens & t_toks) / max(1, len(q_tokens))
                    score = float(sim) * 0.78 + lex * 0.22
                    if score > 0.08:
                        scored.append((score, {**meta, "score": round(score, 4)}))
            else:
                for meta, _ in items:
                    t_toks = set(_TOKEN_RX.findall(meta["text"].lower()))
                    if q_tokens and t_toks:
                        lex = len(q_tokens & t_toks) / max(1, len(q_tokens))
                        if lex > 0.08:
                            scored.append((lex, {**meta, "score": round(lex, 4)}))

        scored.sort(key=lambda x: -x[0])
        return [item for _, item in scored[:max(1, int(top_k))]]

    def recent(self, limit: int = 12) -> list[dict]:
        with self._lock:
            with self._connect(create=False) as conn:
                if conn is None:
                    return []
                rows = conn.execute(
                    "SELECT id, ts, kind, text, tags, dim, model FROM memories ORDER BY ts DESC LIMIT ?",
                    (max(1, int(limit)),),
                ).fetchall()
        return [
            {"id": r[0], "ts": r[1], "kind": r[2], "text": r[3], "tags": r[4], "dim": r[5], "model": r[6]}
            for r in rows
        ]

    def stats(self) -> dict:
        with self._lock:
            with self._connect(create=False) as conn:
                if conn is None:
                    return {"count": 0, "max_entries": self.max_entries, "semantic_768d": 0, "hash_fallback": 0}
                total = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
                dense = int(conn.execute("SELECT COUNT(*) FROM memories WHERE dim >= 384").fetchone()[0])
        return {
            "count": total,
            "max_entries": self.max_entries,
            "semantic_768d": dense,
            "hash_fallback": max(0, total - dense),
        }
