"""Internal pipeline types (dataclasses). API request/response models live in
app/api/routes.py as Pydantic models; these are the agent's working types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Category = Literal[
    "billing", "technical", "account", "how_to", "refund", "security", "legal", "abuse", "other"
]
Sentiment = Literal["positive", "neutral", "frustrated", "angry"]
Priority = Literal["low", "medium", "high", "urgent"]
Action = Literal["resolve", "escalate"]
CustomerTier = Literal["free", "pro", "enterprise"]


@dataclass
class Ticket:
    subject: str
    body: str
    customer_tier: CustomerTier = "pro"


@dataclass
class Classification:
    category: Category
    intent: str
    sentiment: Sentiment
    priority: Priority


@dataclass
class KBHit:
    id: str
    title: str
    score: float  # 0..1 (cosine similarity, clamped)
    snippet: str


@dataclass
class Decision:
    action: Action
    reason: str
    confidence: float


@dataclass
class Resolution:
    ticket_id: str
    classification: Classification
    sources: list[KBHit]
    decision: Decision
    reply: str
    routing_note: str | None
    backend: str
    trace: list[str] = field(default_factory=list)
    latency_ms: int = 0
    created_at: str = ""
