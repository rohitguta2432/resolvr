"""API integration tests — exercise the real app via FastAPI's TestClient,
including the Ollama-backed pipeline. Skipped when Ollama isn't reachable.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core import config

def _ollama_up() -> bool:
    try:
        return httpx.get(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(not _ollama_up(), reason="Ollama not reachable")


def test_health_reports_ready():
    from app.main import app

    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["status"] == "ok"
        assert h["ollama_reachable"] is True
        assert h["kb_indexed"] >= 9


def test_create_ticket_resolves_via_ollama():
    from app.main import app

    with TestClient(app) as client:
        r = client.post(
            "/api/tickets",
            json={"subject": "Cant log in", "body": "I forgot my password, how do I reset it?", "customer_tier": "pro"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["decision"]["action"] == "resolve"
        assert data["backend"].startswith("ollama:")
        assert "Northwind Support" in data["reply"]
        # the resolved ticket shows up in the inbox
        inbox = client.get("/api/tickets").json()["tickets"]
        assert any(t["id"] == data["ticket_id"] for t in inbox)


def test_security_ticket_escalates():
    from app.main import app

    with TestClient(app) as client:
        r = client.post(
            "/api/tickets",
            json={"subject": "hacked", "body": "My account was hacked, someone changed my email!", "customer_tier": "pro"},
        )
        data = r.json()
        assert data["decision"]["action"] == "escalate"
        assert data["classification"]["category"] == "security"
        assert data["routing_note"]


def test_validation_rejects_empty_body():
    from app.main import app

    with TestClient(app) as client:
        assert client.post("/api/tickets", json={"subject": "x", "body": ""}).status_code == 422


def test_kb_create_update_delete_roundtrip():
    from app.main import app

    with TestClient(app) as client:
        before = client.get("/api/health").json()["kb_indexed"]

        # Create — id is derived from the title and the index grows by one.
        created = client.post(
            "/api/kb",
            json={
                "title": "Change your workspace timezone",
                "category": "account",
                "body": "Open Settings -> General -> Timezone and pick your region. New events use it immediately.",
            },
        )
        assert created.status_code == 201
        art = created.json()["article"]
        assert art["id"] == "kb-change-your-workspace-timezone"
        assert created.json()["kb_indexed"] == before + 1

        # The new article is searchable end-to-end (grounds a resolved reply).
        res = client.post(
            "/api/resolve",
            json={"subject": "Timezone", "body": "How do I change my workspace timezone?"},
        ).json()
        assert any(s["id"] == art["id"] for s in res["sources"])

        # Duplicate id is rejected.
        assert client.post(
            "/api/kb",
            json={"title": "Change your workspace timezone", "category": "account", "body": "dupe"},
        ).status_code == 409

        # Update changes content in place (id unchanged).
        updated = client.put(
            f"/api/kb/{art['id']}",
            json={"title": "Set your workspace timezone", "category": "account", "body": "Updated body."},
        )
        assert updated.status_code == 200
        assert updated.json()["article"]["title"] == "Set your workspace timezone"

        # Delete removes it and shrinks the index back.
        deleted = client.delete(f"/api/kb/{art['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["kb_indexed"] == before
        assert client.delete(f"/api/kb/{art['id']}").status_code == 404


def test_kb_update_missing_returns_404():
    from app.main import app

    with TestClient(app) as client:
        r = client.put(
            "/api/kb/kb-does-not-exist",
            json={"title": "x", "category": "account", "body": "y"},
        )
        assert r.status_code == 404
