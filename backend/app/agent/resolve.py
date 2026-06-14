"""Orchestrator — the transparent tool-calling loop:
   classify_ticket → search_kb → decide_action → draft_resolution
Deterministic stages set the safety decision; the LLM only writes the reply when
the decision is "resolve". Escalations use a deterministic holding reply.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

import httpx

from .classify import classify
from .decide import decide
from .llm import draft
from .retrieve import KBIndex, retrieve
from .types import Category, Resolution, Ticket


def _routing_team(category: Category) -> str:
    return {
        "security": "Trust & Safety",
        "legal": "Legal & Compliance",
        "abuse": "Customer Success (de-escalation)",
        "refund": "Billing",
    }.get(category, "Tier-2 Support")


def _escalation_reply(category: Category) -> str:
    sign = "— Northwind Support"
    msgs = {
        "security": (
            "Thanks for flagging this — account security is something we take seriously. I've escalated "
            "your message to our Trust & Safety team, who will verify your identity and secure the account. "
            "As a precaution, please don't share any passwords or codes by email. Someone will reach out shortly."
        ),
        "legal": (
            "Thank you for your message. Because this raises a legal matter, I'm routing it to the right team "
            "rather than answering directly. They'll follow up with you on the appropriate next steps."
        ),
        "abuse": (
            "I'm sorry this has been frustrating — that's genuinely not the experience we want for you. I've "
            "asked a specialist to pick this up personally so we can make it right. They'll be in touch shortly."
        ),
        "refund": (
            "Thanks for reaching out about a refund. Refunds are reviewed individually under our 14-day policy, "
            "so I've passed this to a billing specialist who can look at your account and the charge. They'll "
            "follow up with the outcome shortly."
        ),
    }
    body = msgs.get(
        category,
        "Thanks for the details — I want to get this exactly right, so I've routed it to a specialist who'll follow up shortly with the next step.",
    )
    return f"{body}\n\n{sign}"


async def resolve_ticket(
    ticket: Ticket, ticket_id: str, index: KBIndex, client: httpx.AsyncClient
) -> Resolution:
    t0 = time.monotonic()
    trace: list[str] = []

    cls = classify(ticket)
    trace.append(f"classify_ticket → {cls.category} · {cls.priority} priority · {cls.sentiment}")

    query = f"{ticket.subject} {ticket.body}".strip()
    hits = await retrieve(query, index, client, k=3)
    trace.append(
        "search_kb → " + (", ".join(f"{h.id} ({h.score})" for h in hits) if hits else "no matches")
    )

    top_score = hits[0].score if hits else 0.0
    decision = decide(cls.category, top_score)
    trace.append(f"decide_action → {decision.action.upper()} · confidence {decision.confidence}")

    routing_note: str | None = None
    if decision.action == "resolve":
        reply, backend = await draft(ticket, cls, hits, index.by_id, client)
        trace.append(f"draft_resolution → {backend}")
    else:
        team = _routing_team(cls.category)
        reply = _escalation_reply(cls.category)
        routing_note = f"Routed to {team}. {decision.reason}"
        backend = "rule:escalation"
        trace.append(f"draft_resolution → escalation holding reply · routed to {team}")

    return Resolution(
        ticket_id=ticket_id,
        classification=cls,
        sources=hits,
        decision=decision,
        reply=reply,
        routing_note=routing_note,
        backend=backend,
        trace=trace,
        latency_ms=int((time.monotonic() - t0) * 1000),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
