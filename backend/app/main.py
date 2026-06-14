"""Resolvr backend entrypoint. `uvicorn app.main:app --reload` from backend/.

Startup builds the KB index (loads kb.json → SQLite → embeddings) and seeds a
few demo tickets on a fresh DB so the inbox isn't empty. If Ollama is
unreachable for embeddings, the app still boots in a degraded state (health
reports it) rather than crashing.
"""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .agent.resolve import resolve_ticket
from .agent.types import Ticket
from .api.routes import _resolution_row, router
from .core import config, db
from .data import loader

log = logging.getLogger("resolvr")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s  %(message)s")


async def _seed_if_empty(conn, index, client) -> None:
    if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] > 0:
        return
    for payload in loader.seed_tickets(conn):
        ticket_id = str(uuid.uuid4())
        ticket = Ticket(subject=payload["subject"], body=payload["body"], customer_tier=payload.get("customer_tier", "pro"))
        db.insert_ticket(conn, {
            "id": ticket_id, "subject": ticket.subject, "body": ticket.body,
            "customer_tier": ticket.customer_tier, "created_at": datetime.now(timezone.utc).isoformat(),
        })
        res = await resolve_ticket(ticket, ticket_id, index, client)
        db.insert_resolution(conn, _resolution_row(res))
    log.info("seeded demo tickets")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.client = httpx.AsyncClient()
    conn = db.connect()
    try:
        db.init_db(conn)
        n = loader.load_kb(conn)
        log.info("loaded %d KB articles", n)
        try:
            embedded = await loader.ensure_embeddings(conn, app.state.client)
            app.state.index = loader.build_index(conn)
            log.info("KB index ready (%d articles, %d newly embedded)", len(app.state.index), embedded)
            if config.SEED:
                await _seed_if_empty(conn, app.state.index, app.state.client)
        except Exception as e:  # noqa: BLE001 — degrade gracefully if Ollama is down
            app.state.index = None
            log.warning("could not build KB index (Ollama embeddings unavailable?): %s", e)
    finally:
        conn.close()
    yield
    await app.state.client.aclose()


app = FastAPI(title="Resolvr", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/")
async def root():
    return {"name": "Resolvr", "docs": "/docs", "health": "/api/health"}
