"""SQLite persistence — schema + small typed helpers. Uses the stdlib sqlite3
module (no ORM). Embeddings are stored as raw float32 BLOBs.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

import numpy as np

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS kb_articles (
    id        TEXT PRIMARY KEY,
    title     TEXT NOT NULL,
    category  TEXT NOT NULL,
    body      TEXT NOT NULL,
    embedding BLOB
);
CREATE TABLE IF NOT EXISTS tickets (
    id            TEXT PRIMARY KEY,
    subject       TEXT NOT NULL,
    body          TEXT NOT NULL,
    customer_tier TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resolutions (
    ticket_id       TEXT PRIMARY KEY,
    category        TEXT NOT NULL,
    sentiment       TEXT NOT NULL,
    priority        TEXT NOT NULL,
    intent          TEXT NOT NULL,
    action          TEXT NOT NULL,
    decision_reason TEXT NOT NULL,
    confidence      REAL NOT NULL,
    reply           TEXT NOT NULL,
    routing_note    TEXT,
    backend         TEXT NOT NULL,
    sources_json    TEXT NOT NULL,
    trace_json      TEXT NOT NULL,
    latency_ms      INTEGER NOT NULL,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
);
"""


def connect(db_path: Optional[str] = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


# --- KB ---------------------------------------------------------------------

def upsert_kb_article(conn: sqlite3.Connection, article: dict[str, str]) -> None:
    conn.execute(
        "INSERT INTO kb_articles (id, title, category, body) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET title=excluded.title, category=excluded.category, body=excluded.body",
        (article["id"], article["title"], article["category"], article["body"]),
    )
    conn.commit()


def set_kb_embedding(conn: sqlite3.Connection, article_id: str, vec: np.ndarray) -> None:
    conn.execute(
        "UPDATE kb_articles SET embedding = ? WHERE id = ?",
        (vec.astype(np.float32).tobytes(), article_id),
    )
    conn.commit()


def kb_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM kb_articles").fetchone()[0]


def get_kb_article(conn: sqlite3.Connection, article_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT id, title, category, body FROM kb_articles WHERE id = ?", (article_id,)
    ).fetchone()
    return dict(row) if row else None


def delete_kb_article(conn: sqlite3.Connection, article_id: str) -> bool:
    cur = conn.execute("DELETE FROM kb_articles WHERE id = ?", (article_id,))
    conn.commit()
    return cur.rowcount > 0


def list_kb(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT id, title, category, body FROM kb_articles ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def kb_with_embeddings(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT id, title, category, body, embedding FROM kb_articles ORDER BY id").fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        emb = np.frombuffer(r["embedding"], dtype=np.float32) if r["embedding"] is not None else None
        out.append({"id": r["id"], "title": r["title"], "category": r["category"], "body": r["body"], "embedding": emb})
    return out


# --- Tickets / resolutions --------------------------------------------------

def insert_ticket(conn: sqlite3.Connection, t: dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO tickets (id, subject, body, customer_tier, created_at) VALUES (?, ?, ?, ?, ?)",
        (t["id"], t["subject"], t["body"], t["customer_tier"], t["created_at"]),
    )
    conn.commit()


def insert_resolution(conn: sqlite3.Connection, r: dict[str, Any]) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO resolutions
           (ticket_id, category, sentiment, priority, intent, action, decision_reason, confidence,
            reply, routing_note, backend, sources_json, trace_json, latency_ms, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            r["ticket_id"], r["category"], r["sentiment"], r["priority"], r["intent"], r["action"],
            r["decision_reason"], r["confidence"], r["reply"], r["routing_note"], r["backend"],
            json.dumps(r["sources"]), json.dumps(r["trace"]), r["latency_ms"], r["created_at"],
        ),
    )
    conn.commit()


def get_ticket(conn: sqlite3.Connection, ticket_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return dict(row) if row else None


def get_resolution(conn: sqlite3.Connection, ticket_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute("SELECT * FROM resolutions WHERE ticket_id = ?", (ticket_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["sources"] = json.loads(d.pop("sources_json"))
    d["trace"] = json.loads(d.pop("trace_json"))
    return d


def list_tickets(conn: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT t.id, t.subject, t.customer_tier, t.created_at,
                  r.category, r.action, r.priority, r.confidence, r.backend
           FROM tickets t LEFT JOIN resolutions r ON r.ticket_id = t.id
           ORDER BY t.created_at DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
