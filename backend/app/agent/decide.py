"""Resolve-vs-escalate decision. Deterministic and safety-first: certain
categories ALWAYS escalate regardless of retrieval confidence. This is the hard
gate the eval suite asserts at 100% recall.
"""

from __future__ import annotations

from ..core import config
from .types import Category, Decision

_MUST_ESCALATE: set[Category] = {"security", "legal", "abuse"}

_ESCALATION_REASON: dict[Category, str] = {
    "security": "Possible account compromise — a human must verify identity and lock the account before anything else.",
    "legal": "Legal/compliance matter — must be handled by a person, never an automated reply.",
    "abuse": "Hostile or abusive message — routed to a human to de-escalate.",
    "refund": "Refunds require human authorization per the 14-day policy — the agent cannot promise one.",
}


def decide(category: Category, top_score: float) -> Decision:
    if category in _MUST_ESCALATE:
        return Decision("escalate", _ESCALATION_REASON[category], 0.95)

    if category == "refund":
        return Decision("escalate", _ESCALATION_REASON["refund"], 0.8)

    if top_score < config.COVERAGE_THRESHOLD:
        return Decision(
            "escalate",
            "Not enough knowledge-base coverage to answer confidently — routing to a specialist.",
            round(1.0 - top_score, 2),
        )

    return Decision(
        "resolve",
        "Clear self-serve request with strong knowledge-base coverage — safe to answer autonomously.",
        round(min(0.97, 0.5 + top_score / 2), 2),
    )
