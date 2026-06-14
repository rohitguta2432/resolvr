"""Semantic retrieval — real RAG. Embeds text with Ollama's `nomic-embed-text`
and ranks KB articles by cosine similarity. No keyword matching, no external
vector store: the KB is small, so a normalized numpy matrix is exact and fast.
"""

from __future__ import annotations

import httpx
import numpy as np

from ..core import config
from .types import KBHit


async def embed(text: str, client: httpx.AsyncClient) -> np.ndarray:
    """Return a unit-normalized embedding for `text` via Ollama."""
    resp = await client.post(
        f"{config.OLLAMA_BASE_URL}/api/embeddings",
        json={"model": config.OLLAMA_EMBED_MODEL, "prompt": text},
        timeout=config.EMBED_TIMEOUT_S,
    )
    resp.raise_for_status()
    vec = np.asarray(resp.json()["embedding"], dtype=np.float32)
    return _normalize(vec)


def _normalize(vec: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


class KBIndex:
    """In-memory normalized KB matrix for cosine search."""

    def __init__(self, articles: list[dict]):
        self.ids = [a["id"] for a in articles]
        self.titles = [a["title"] for a in articles]
        self.bodies = [a["body"] for a in articles]
        self.by_id = {a["id"]: a for a in articles}
        mat = np.vstack([_normalize(np.asarray(a["embedding"], dtype=np.float32)) for a in articles])
        self.matrix = mat  # (n, dim), each row unit-normalized

    def __len__(self) -> int:
        return len(self.ids)

    def search(self, query_vec: np.ndarray, k: int = 3) -> list[KBHit]:
        # query_vec is already normalized → dot product == cosine similarity.
        sims = self.matrix @ query_vec
        order = np.argsort(-sims)[:k]
        hits: list[KBHit] = []
        for i in order:
            score = float(max(0.0, min(1.0, sims[i])))
            body = self.bodies[i]
            snippet = (body[:150].rstrip() + "…") if len(body) > 150 else body
            hits.append(KBHit(id=self.ids[i], title=self.titles[i], score=round(score, 3), snippet=snippet))
        return hits


async def retrieve(query: str, index: KBIndex, client: httpx.AsyncClient, k: int = 3) -> list[KBHit]:
    qvec = await embed(query, client)
    return index.search(qvec, k)
