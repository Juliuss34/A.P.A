from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set

BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
STATE_DIR = BASE_DIR / ".apa_state"
DB_PATH = STATE_DIR / "rag_index.sqlite"
SCAN_DIRS = ("notes", "reports", ".apa_state")
EXTS = {".md", ".txt", ".json", ".jsonl"}
SKIP_NAMES = {"rag_index.sqlite", "rag_index.sqlite-wal", "rag_index.sqlite-shm", "rag_index.sqlite-journal"}
SKIP_PARTS = {"logs", "backups", ".code_backups", "_bak_archive", "__pycache__"}
REINDEX_TTL_SEC = float(os.environ.get("APA_RAG_REINDEX_TTL", "15"))

_LAST_INDEX_TS = 0.0


def _connect() -> sqlite3.Connection:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS docs (
            path TEXT PRIMARY KEY,
            mtime REAL NOT NULL,
            size INTEGER NOT NULL,
            sha256 TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(docs)").fetchall()}
    if "sha256" not in cols:
        conn.execute("ALTER TABLE docs ADD COLUMN sha256 TEXT NOT NULL DEFAULT ''")
    return conn


def _has_fts5(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(path UNINDEXED, content, tokenize='unicode61 remove_diacritics 2')"
        )
        return True
    except Exception:
        try:
            conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(path UNINDEXED, content)")
            return True
        except Exception:
            return False


def _should_skip(path: Path) -> bool:
    if path.name in SKIP_NAMES or path.suffix.lower() not in EXTS:
        return True
    parts = {part.lower() for part in path.parts}
    return bool(parts & SKIP_PARTS)


def _extract_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".jsonl":
        lines: List[str] = []
        for ln in raw.splitlines()[-250:]:
            try:
                obj = json.loads(ln)
                if isinstance(obj, dict):
                    txt = str(obj.get("content") or "").strip()
                    if txt:
                        lines.append(f"[{obj.get('role', 'msg')}] {txt[:600]}")
            except Exception:
                continue
        return "\n".join(lines)
    if len(raw) <= 60000:
        return raw
    return raw[:45000] + "\n...\n" + raw[-12000:]


def _tokenize_query(query: str) -> List[str]:
    cleaned = re.sub(r"[^\w-]+", " ", query.lower(), flags=re.UNICODE)
    tokens = [t for t in cleaned.split() if len(t) >= 2]
    seen: List[str] = []
    for tok in tokens:
        if tok not in seen:
            seen.append(tok)
    return seen[:8]


def index_workspace(force: bool = False) -> Dict[str, Any]:
    global _LAST_INDEX_TS
    now = time.monotonic()
    if not force and _LAST_INDEX_TS > 0 and (now - _LAST_INDEX_TS) < REINDEX_TTL_SEC and DB_PATH.exists():
        conn = _connect()
        total = conn.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
        fts_ok = _has_fts5(conn)
        conn.close()
        return {"ok": True, "indexed": 0, "skipped": total, "removed": 0, "total_docs": total, "fts5": fts_ok, "cached": True}

    conn = _connect()
    fts_ok = _has_fts5(conn)
    now_iso = datetime.now(timezone.utc).isoformat()
    indexed = 0
    skipped = 0
    seen_keys: Set[str] = set()

    for rel in SCAN_DIRS:
        root = BASE_DIR / rel
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file() or _should_skip(p):
                continue
            st = p.stat()
            key = str(p)
            seen_keys.add(key)

            row = conn.execute("SELECT mtime, size, sha256 FROM docs WHERE path = ?", (key,)).fetchone()
            content_bytes = p.read_bytes()
            digest = hashlib.sha256(content_bytes).hexdigest()

            if row and float(row[0]) == float(st.st_mtime) and int(row[1]) == int(st.st_size) and row[2] == digest:
                skipped += 1
                continue

            content = _extract_text(p)
            conn.execute(
                """
                INSERT INTO docs(path, mtime, size, sha256, content, updated_at)
                VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    mtime = excluded.mtime,
                    size = excluded.size,
                    sha256 = excluded.sha256,
                    content = excluded.content,
                    updated_at = excluded.updated_at
                """,
                (key, float(st.st_mtime), int(st.st_size), digest, content, now_iso),
            )
            if fts_ok:
                conn.execute("DELETE FROM docs_fts WHERE path = ?", (key,))
                conn.execute("INSERT INTO docs_fts(path, content) VALUES(?, ?)", (key, content))
            indexed += 1

    existing_keys = [r[0] for r in conn.execute("SELECT path FROM docs").fetchall()]
    removed = 0
    for key in existing_keys:
        if key not in seen_keys:
            conn.execute("DELETE FROM docs WHERE path = ?", (key,))
            if fts_ok:
                conn.execute("DELETE FROM docs_fts WHERE path = ?", (key,))
            removed += 1

    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    conn.close()
    _LAST_INDEX_TS = time.monotonic()
    return {"ok": True, "indexed": indexed, "skipped": skipped, "removed": removed, "total_docs": total, "fts5": fts_ok}


def search_local_rag(query: str, limit: int = 5, force_reindex: bool = False) -> Dict[str, Any]:
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "Requete vide", "hits": []}
    index_workspace(force=force_reindex)
    conn = _connect()
    fts_ok = _has_fts5(conn)
    k = max(1, min(int(limit), 20))
    hits: List[Dict[str, Any]] = []

    if fts_ok:
        tokens = _tokenize_query(q)
        if tokens:
            expr = " OR ".join(f'"{t.replace(chr(34), "")}"' for t in tokens)
            try:
                rows = conn.execute(
                    """
                    SELECT path, snippet(docs_fts, 1, '[', ']', '...', 24), bm25(docs_fts)
                    FROM docs_fts
                    WHERE docs_fts MATCH ?
                    ORDER BY bm25(docs_fts)
                    LIMIT ?
                    """,
                    (expr, k),
                ).fetchall()
                for path, snip, score in rows:
                    hits.append({"path": path, "excerpt": snip, "score": round(float(score), 4), "engine": "fts5"})
            except Exception:
                hits = []

    if not hits:
        pat = f"%{q.lower()}%"
        rows = conn.execute(
            "SELECT path, content FROM docs WHERE lower(content) LIKE ? LIMIT ?",
            (pat, k),
        ).fetchall()
        for path, content in rows:
            idx = content.lower().find(q.lower())
            start = max(0, idx - 120) if idx >= 0 else 0
            excerpt = re.sub(r"\s+", " ", content[start : start + 280]).strip()
            hits.append({"path": path, "excerpt": excerpt, "engine": "like"})

    conn.close()
    return {"ok": True, "query": q, "count": len(hits), "hits": hits}
