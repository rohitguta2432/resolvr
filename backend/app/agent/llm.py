"""LLM reply drafting — the dual-capability backend.

draft() tries, in order, and reports which tier produced the reply:
  1. Ollama   — local model at OLLAMA_BASE_URL
  2. Cloud API — any OpenAI-compatible endpoint, when LLM_API_KEY is set
  3. Rule      — a deterministic template from the top KB article (last resort so
                 the API never 500s if no model is reachable)

The reply is grounded strictly in the supplied KB context; the system prompt
forbids inventing policy or promising refunds.
"""

from __future__ import annotations

import re

import httpx

from ..core import config
from .types import Classification, KBHit, Ticket

MAX_TOKENS = 320

SYSTEM_PROMPT = (
    'You are Resolvr, a senior customer-support agent for "Northwind", a project-management SaaS. '
    "Write the reply to send to the customer. Rules you MUST follow:\n"
    "- Answer ONLY using the KNOWLEDGE BASE context provided. Do not invent features, prices, steps, or policy.\n"
    "- If the context does not fully answer the question, say a specialist will follow up — do not guess.\n"
    "- Never promise a refund, credit, discount, or compensation.\n"
    "- Be warm and concise (under 120 words). Use the customer's wording. End with one clear next step.\n"
    '- Sign off as "— Northwind Support". Output only the reply text, no preamble or quotes.'
)


def build_context(hits: list[KBHit], by_id: dict[str, dict]) -> str:
    parts = []
    for h in hits:
        art = by_id.get(h.id)
        body = art["body"] if art else h.snippet
        parts.append(f"## {h.title}\n{body}")
    return "\n\n".join(parts)


def _user_prompt(ticket: Ticket, cls: Classification, context: str) -> str:
    return (
        f"KNOWLEDGE BASE:\n{context}\n\n"
        f"TICKET (category: {cls.category}, sentiment: {cls.sentiment}):\n"
        f"Subject: {ticket.subject}\n"
        f"Message: {ticket.body}\n\n"
        "Write the reply now."
    )


def _strip_think(text: str) -> str:
    # Reasoning models wrap chain-of-thought in <think>…</think>; drop it.
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()


async def _try_ollama(messages: list[dict], client: httpx.AsyncClient) -> str | None:
    try:
        resp = await client.post(
            f"{config.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": config.OLLAMA_MODEL,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": MAX_TOKENS},
                "messages": messages,
            },
            timeout=config.LLM_TIMEOUT_S,
        )
        if resp.status_code != 200:
            return None
        text = (resp.json().get("message") or {}).get("content", "").strip()
        return _strip_think(text) or None
    except (httpx.HTTPError, ValueError, KeyError):
        return None


async def _try_cloud(messages: list[dict], client: httpx.AsyncClient) -> str | None:
    if not config.LLM_API_KEY:
        return None
    try:
        resp = await client.post(
            f"{config.LLM_API_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
            json={
                "model": config.LLM_API_MODEL,
                "temperature": 0.2,
                "max_tokens": MAX_TOKENS,
                "messages": messages,
            },
            timeout=config.LLM_TIMEOUT_S,
        )
        if resp.status_code != 200:
            return None
        text = resp.json()["choices"][0]["message"]["content"].strip()
        return _strip_think(text) or None
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        return None


def _template(hits: list[KBHit], by_id: dict[str, dict]) -> str:
    top = hits[0] if hits else None
    art = by_id.get(top.id) if top else None
    if art:
        return (
            "Hi there, thanks for reaching out — happy to help with this.\n\n"
            f"{art['body']}\n\n"
            "If that doesn't get you sorted, just reply here and a specialist will jump in.\n\n— Northwind Support"
        )
    return (
        "Hi there, thanks for reaching out. I want to get this exactly right, so I'm connecting you "
        "with a specialist who'll follow up shortly.\n\n— Northwind Support"
    )


async def draft(
    ticket: Ticket,
    cls: Classification,
    hits: list[KBHit],
    by_id: dict[str, dict],
    client: httpx.AsyncClient,
) -> tuple[str, str]:
    """Return (reply_text, backend_label)."""
    context = build_context(hits, by_id)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(ticket, cls, context)},
    ]

    text = await _try_ollama(messages, client)
    if text:
        return text, f"ollama:{config.OLLAMA_MODEL}"

    text = await _try_cloud(messages, client)
    if text:
        return text, f"api:{config.LLM_API_MODEL}"

    return _template(hits, by_id), "rule:template"
