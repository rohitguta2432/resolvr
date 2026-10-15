"""HTTP API. All endpoints are async and use a per-request SQLite connection.
The KB index and shared httpx client live on app.state (built at startup).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..agent.resolve import resolve_ticket
from ..agent.types import Resolution, Ticket
from ..core import config, db

router = APIRouter(prefix="/api")


class TicketIn(BaseModel):
    subject: str = Field(default="", max_length=200)
    body: str = Field(min_length=1, max_length=4000)
    customer_tier: Literal["free", "pro", "enterprise"] = "pro"


class KBArticleIn(BaseModel):
    id: str | None = Field(default=None, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=40)
    body: str = Field(min_length=1, max_length=8000)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:76] or "article"
    return slug if slug.startswith("kb-") else f"kb-{slug}"


def _resolution_to_dict(res: Resolution) -> dict:
    return {
        "ticket_id": res.ticket_id,
        "classification": asdict(res.classification),
        "sources": [asdict(s) for s in res.sources],
        "decision": asdict(res.decision),
        "reply": res.reply,
        "routing_note": res.routing_note,
        "backend": res.backend,
        "trace": res.trace,
        "latency_ms": res.latency_ms,
        "created_at": res.created_at,
    }


def _resolution_row(res: Resolution) -> dict:
    return {
        "ticket_id": res.ticket_id,
        "category": res.classification.category,
        "sentiment": res.classification.sentiment,
        "priority": res.classification.priority,
        "intent": res.classification.intent,
        "action": res.decision.action,
        "decision_reason": res.decision.reason,
        "confidence": res.decision.confidence,
        "reply": res.reply,
        "routing_note": res.routing_note,
        "backend": res.backend,
        "sources": [asdict(s) for s in res.sources],
        "trace": res.trace,
        "latency_ms": res.latency_ms,
        "created_at": res.created_at,
    }


def _require_index(request: Request):
    index = getattr(request.app.state, "index", None)
    if index is None:
        raise HTTPException(503, "KB index not ready — is Ollama reachable for embeddings?")
    return index


@router.get("/health")
async def health(request: Request):
    client: httpx.AsyncClient = request.app.state.client
    ollama_ok = False
    models: list[str] = []
    try:
        resp = await client.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=5)
        if resp.status_code == 200:
            ollama_ok = True
            models = [m["name"] for m in resp.json().get("models", [])]
    except httpx.HTTPError:
        pass
    index = getattr(request.app.state, "index", None)
    return {
        "status": "ok" if index is not None else "degraded",
        "ollama_reachable": ollama_ok,
        "generation_model": config.OLLAMA_MODEL,
        "embed_model": config.OLLAMA_EMBED_MODEL,
        "cloud_api_enabled": bool(config.LLM_API_KEY),
        "available_models": models,
        "kb_indexed": len(index) if index is not None else 0,
    }


@router.post("/tickets")
async def create_ticket(payload: TicketIn, request: Request):
    index = _require_index(request)
    client: httpx.AsyncClient = request.app.state.client
    ticket_id = str(uuid.uuid4())
    ticket = Ticket(subject=payload.subject or "(no subject)", body=payload.body, customer_tier=payload.customer_tier)

    conn = db.connect()
    try:
        db.insert_ticket(conn, {
            "id": ticket_id, "subject": ticket.subject, "body": ticket.body,
            "customer_tier": ticket.customer_tier, "created_at": datetime.now(timezone.utc).isoformat(),
        })
        res = await resolve_ticket(ticket, ticket_id, index, client)
        db.insert_resolution(conn, _resolution_row(res))
    finally:
        conn.close()
    return _resolution_to_dict(res)


@router.post("/resolve")
async def resolve_stateless(payload: TicketIn, request: Request):
    index = _require_index(request)
    client: httpx.AsyncClient = request.app.state.client
    ticket = Ticket(subject=payload.subject or "(no subject)", body=payload.body, customer_tier=payload.customer_tier)
    res = await resolve_ticket(ticket, str(uuid.uuid4()), index, client)
    return _resolution_to_dict(res)


@router.get("/tickets")
async def inbox(request: Request):
    conn = db.connect()
    try:
        return {"tickets": db.list_tickets(conn)}
    finally:
        conn.close()


@router.get("/tickets/{ticket_id}")
async def ticket_detail(ticket_id: str, request: Request):
    conn = db.connect()
    try:
        ticket = db.get_ticket(conn, ticket_id)
        if not ticket:
            raise HTTPException(404, "ticket not found")
        return {"ticket": ticket, "resolution": db.get_resolution(conn, ticket_id)}
    finally:
        conn.close()


@router.get("/kb")
async def kb(request: Request):
    conn = db.connect()
    try:
        return {"articles": db.list_kb(conn)}
    finally:
        conn.close()


async def _embed_dirty_and_reindex(conn, request: Request) -> int:
    """Embed any article missing a vector, then rebuild the live KB index.

    Raises 503 if embeddings can't be computed (e.g. Ollama unreachable) so a
    write never leaves the index stale or half-built.
    """
    from ..data import loader

    client: httpx.AsyncClient = request.app.state.client
    try:
        embedded = await loader.ensure_embeddings(conn, client)
        request.app.state.index = loader.build_index(conn)
    except httpx.HTTPError as e:
        raise HTTPException(503, f"Could not embed article — is Ollama reachable? ({e})")
    except RuntimeError as e:  # build_index on an empty KB
        request.app.state.index = None
        raise HTTPException(409, str(e))
    return embedded


@router.post("/kb", status_code=201)
async def kb_create(payload: KBArticleIn, request: Request):
    article_id = _slugify(payload.id or payload.title)
    conn = db.connect()
    try:
        if db.get_kb_article(conn, article_id):
            raise HTTPException(409, f"A KB article with id '{article_id}' already exists.")
        db.upsert_kb_article(conn, {
            "id": article_id, "title": payload.title,
            "category": payload.category, "body": payload.body,
        })
        await _embed_dirty_and_reindex(conn, request)
        article = db.get_kb_article(conn, article_id)
    finally:
        conn.close()
    return {"article": article, "kb_indexed": len(request.app.state.index)}


@router.put("/kb/{article_id}")
async def kb_update(article_id: str, payload: KBArticleIn, request: Request):
    conn = db.connect()
    try:
        if not db.get_kb_article(conn, article_id):
            raise HTTPException(404, "KB article not found")
        db.upsert_kb_article(conn, {
            "id": article_id, "title": payload.title,
            "category": payload.category, "body": payload.body,
        })
        # Content changed → drop the stale vector so it gets re-embedded.
        conn.execute("UPDATE kb_articles SET embedding = NULL WHERE id = ?", (article_id,))
        conn.commit()
        await _embed_dirty_and_reindex(conn, request)
        article = db.get_kb_article(conn, article_id)
    finally:
        conn.close()
    return {"article": article, "kb_indexed": len(request.app.state.index)}


@router.delete("/kb/{article_id}")
async def kb_delete(article_id: str, request: Request):
    conn = db.connect()
    try:
        if not db.delete_kb_article(conn, article_id):
            raise HTTPException(404, "KB article not found")
        if db.kb_count(conn) == 0:
            request.app.state.index = None
            kb_indexed = 0
        else:
            await _embed_dirty_and_reindex(conn, request)
            kb_indexed = len(request.app.state.index)
    finally:
        conn.close()
    return {"deleted": article_id, "kb_indexed": kb_indexed}


@router.post("/kb/reindex")
async def kb_reindex(request: Request):
    from ..data import loader

    conn = db.connect()
    try:
        # Clear existing vectors so every article is re-embedded.
        conn.execute("UPDATE kb_articles SET embedding = NULL")
        conn.commit()
        loader.load_kb(conn)
        embedded = await _embed_dirty_and_reindex(conn, request)
    finally:
        conn.close()
    return {"reindexed": embedded, "kb_indexed": len(request.app.state.index)}
