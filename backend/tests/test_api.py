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
