"""Load the KB into SQLite and compute embeddings, and seed demo tickets.
Idempotent: safe to call on every startup.
"""

from __future__ import annotations

import json
import os
import sqlite3

import httpx

from ..agent.retrieve import KBIndex, embed
from ..core import config, db

_DATA_DIR = os.path.dirname(__file__)


def _load_json(name: str):
    with open(os.path.join(_DATA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def load_kb(conn: sqlite3.Connection) -> int:
    """Upsert KB articles from kb.json. Returns the number of articles."""
    articles = _load_json("kb.json")
    for a in articles:
        db.upsert_kb_article(conn, a)
    return len(articles)


async def ensure_embeddings(conn: sqlite3.Connection, client: httpx.AsyncClient) -> int:
    """Embed any KB article missing a vector. Returns how many were embedded."""
    embedded = 0
    for row in db.kb_with_embeddings(conn):
        if row["embedding"] is None:
            vec = await embed(f"{row['title']}. {row['body']}", client)
            db.set_kb_embedding(conn, row["id"], vec)
            embedded += 1
    return embedded


def build_index(conn: sqlite3.Connection) -> KBIndex:
    rows = [r for r in db.kb_with_embeddings(conn) if r["embedding"] is not None]
    if not rows:
        raise RuntimeError("KB has no embeddings — run ensure_embeddings first")
    return KBIndex(rows)


def seed_tickets(conn: sqlite3.Connection) -> list[dict]:
    """Return the demo ticket payloads (resolved + persisted by the caller)."""
    return _load_json("seed_tickets.json")
