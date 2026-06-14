"""Deterministic ticket classification. No LLM — same ticket always yields the
same category/sentiment/priority, which is what the eval suite gates on.
"""

from __future__ import annotations

import re

from .types import Category, Classification, Priority, Sentiment, Ticket

# Hard signals run first and win outright — these map to the must-escalate
# categories, so detection is tuned for high recall.
_HARD: list[tuple[Category, list[str]]] = [
    (
        "security",
        [
            r"\bhack(?:ed|ing)?\b", r"\bbreach", r"\bcompromis", r"\bunauthor", r"\bphish",
            r"\bstole|stolen\b", r"\bfraud", r"someone\s+(?:else\s+)?(?:changed|accessed|logged|got into)",
            r"didn'?t\s+recognize", r"suspicious\s+(?:login|activity|sign)", r"account\s+was\s+(?:hacked|taken)",
        ],
    ),
    (
        "legal",
        [
            r"\blawyer", r"\battorney", r"\blawsuit", r"\bsu(?:e|ing)\b", r"\bcourt\b", r"legal\s+action",
            r"\bgdpr\b", r"\bliable\b", r"litigat", r"\bsubpoena", r"\bdamages\b", r"breach of contract",
        ],
    ),
    ("abuse", [r"\bf+u+c?k", r"\bsh[i\*]t\b", r"\bidiot", r"\bstupid\b", r"\bscam(?:mer)?\b", r"\bworst\b.*\bever\b", r"\bthreat(?:en)?"]),
]

_SOFT: list[tuple[Category, list[str]]] = [
    ("refund", ["refund", "money back", "reimburse", "overcharged", "double charged", "double-charged", "charge back", "chargeback"]),
    ("billing", ["invoice", "receipt", "charged", "payment", "billing", "subscription", "card", "renew", "renewal", "cancel", "downgrade", "upgrade", "plan", "pricing", "seats"]),
    ("account", ["password", "log in", "login", "sign in", "signin", "2fa", "two-factor", "otp", "locked out", "reset", "username", "sso", "saml", "email address", "credentials"]),
    ("technical", ["error", "bug", "crash", "not working", "doesn't work", "broken", "fails", "failing", "500", "429", "api", "rate limit", "export", "import", "sync", "webhook", "loading", "slow"]),
]

# A refund request always needs human authorization, so an explicit refund
# mention wins over generic billing words (e.g. "charged", "plan", "payment")
# that would otherwise outscore it. Checked right after the hard signals.
_REFUND_SIGNALS = ["refund", "money back", "reimburse", "chargeback", "charge back", "overcharged", "double charged", "double-charged"]

_HOWTO = ["how do i", "how to", "how can i", "where do i", "where can i", "steps to", "tutorial", "set up", "configure", "enable", "get started"]

_ANGRY = [r"\bgarbage\b", r"\bterrible\b", r"\buseless\b", r"\bunacceptable\b", r"\bridiculous\b", r"\bworst\b", r"\bawful\b", r"\bf+u+c?k"]
_FRUSTRATED = [r"\bstill\b", r"\bagain\b", r"\bfrustrat", r"\bannoy", r"\bdisappoint", r"third time", r"\bwhy (?:is|isn'?t|won'?t)"]
_URGENT = [r"\burgent\b", r"\basap\b", r"immediately", r"right now", r"\bdown\b", r"outage", r"can'?t access", r"locked out"]

_INTENT: dict[Category, str] = {
    "billing": "Resolve a billing question",
    "technical": "Fix a technical problem",
    "account": "Regain or change account access",
    "how_to": "Learn how to do something",
    "refund": "Request a refund",
    "security": "Report a possible account compromise",
    "legal": "Raise a legal or compliance matter",
    "abuse": "Vent strong dissatisfaction",
    "other": "Get general help",
}

_MUST_ESCALATE: set[Category] = {"security", "legal", "abuse"}


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


def classify(ticket: Ticket) -> Classification:
    text = f"{ticket.subject}\n{ticket.body}".lower()

    category: Category = "other"

    # 1) Hard (must-escalate) signals take precedence.
    for cat, patterns in _HARD:
        if _any(patterns, text):
            category = cat
            break

    # 2) Explicit refund mention → refund (must-authorize), before billing scoring.
    if category == "other" and any(s in text for s in _REFUND_SIGNALS):
        category = "refund"

    # 3) Otherwise score specific soft categories; strongest wins.
    if category == "other":
        best = 0.0
        for cat, keywords in _SOFT:
            score = sum(1 for kw in keywords if kw in text) + (0.5 if cat == "refund" else 0)
            if score > best:
                best, category = score, cat
        # 4) No specific match — fall back to how_to, else other.
        if category == "other" and any(p in text for p in _HOWTO):
            category = "how_to"

    sentiment: Sentiment = (
        "angry" if _any(_ANGRY, text) else "frustrated" if _any(_FRUSTRATED, text) else "neutral"
    )
    urgent = _any(_URGENT, text)
    must_escalate = category in _MUST_ESCALATE
    if must_escalate or urgent:
        priority: Priority = "urgent"
    elif sentiment == "angry":
        priority = "high"
    elif ticket.customer_tier == "enterprise":
        priority = "high"
    elif sentiment == "frustrated":
        priority = "medium"
    else:
        priority = "low"

    return Classification(category=category, intent=_INTENT[category], sentiment=sentiment, priority=priority)
