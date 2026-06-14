"""HTTP API. All endpoints are async and use a per-request SQLite connection.
The KB index and shared httpx client live on app.state (built at startup).
"""

from __future__ import annotations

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


@router.post("/kb/reindex")
async def kb_reindex(request: Request):
    from ..data import loader

    client: httpx.AsyncClient = request.app.state.client
    conn = db.connect()
    try:
        # Clear existing vectors so every article is re-embedded.
        conn.execute("UPDATE kb_articles SET embedding = NULL")
        conn.commit()
        loader.load_kb(conn)
        embedded = await loader.ensure_embeddings(conn, client)
        request.app.state.index = loader.build_index(conn)
    finally:
        conn.close()
    return {"reindexed": embedded, "kb_indexed": len(request.app.state.index)}
