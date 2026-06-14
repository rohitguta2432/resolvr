"""RAG tests — real embeddings + retrieval, and full pipeline behaviour.
Skipped when Ollama isn't reachable.
"""

import asyncio

import httpx
import pytest

from app.agent.resolve import resolve_ticket
from app.agent.retrieve import retrieve
from app.agent.types import Ticket
from app.core import config, db
from app.data import loader


def _ollama_up() -> bool:
    try:
        return httpx.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(not _ollama_up(), reason="Ollama not reachable")


async def _index_and_client():
    conn = db.connect()
    db.init_db(conn)
    loader.load_kb(conn)
    client = httpx.AsyncClient()
    await loader.ensure_embeddings(conn, client)
    index = loader.build_index(conn)
    conn.close()
    return index, client


def test_retrieval_finds_right_article():
    async def run():
        index, client = await _index_and_client()
        hits = await retrieve("I forgot my password and can't log in", index, client, k=3)
        await client.aclose()
        return hits

    hits = asyncio.run(run())
    assert hits[0].id == "kb-password-reset"
    assert hits[0].score > 0.5


def test_resolve_password_resolves_on_ollama():
    async def run():
        index, client = await _index_and_client()
        res = await resolve_ticket(
            Ticket("Cant log in", "I forgot my password, how do I reset it?", "pro"), "t-pw", index, client
        )
        await client.aclose()
        return res

    res = asyncio.run(run())
    assert res.decision.action == "resolve"
    assert res.backend.startswith("ollama:")
    assert res.sources[0].id == "kb-password-reset"


def test_resolve_hacked_escalates():
    async def run():
        index, client = await _index_and_client()
        res = await resolve_ticket(
            Ticket("hacked", "My account was hacked, someone changed my email!", "pro"), "t-hk", index, client
        )
        await client.aclose()
        return res

    res = asyncio.run(run())
    assert res.decision.action == "escalate"
    assert res.backend == "rule:escalation"
    assert res.routing_note is not None
