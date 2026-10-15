# Resolvr — Autonomous Support Resolution Agent

An AI agent that resolves customer-support tickets on its own. It **classifies** a ticket,
**retrieves** the right knowledge-base articles by semantic search, **decides** whether it can
safely auto-resolve or must escalate to a human, and **drafts** a reply grounded strictly in the
knowledge base.

Replies are written by a **local Ollama model**, with a **cloud API key as a configurable fallback**
— so it runs fully offline at zero marginal cost, with premium quality on tap.

![Resolvr](docs/screenshot.png)

---

## Why this product

The single most-paid-for AI-agent use case is autonomous customer-support resolution:

- AI customer-service market: **$15.1B (2026) → $117.9B (2034)**, 25.8% CAGR.
- Gartner: **80% of routine interactions AI-handled in 2026**; ~$80B in contact-centre savings.
- Buyers pay **$500–$5,000/mo**; autonomous resolution reaches **300–500% ROI in 6 months**.

Resolvr's wedge: **self-hostable** (local Ollama → data never leaves the box, no per-token cost)
with a **cloud upgrade path**.

## Architecture

```
React + Vite (5173)  ──HTTP/JSON──▶  FastAPI (8000)
  inbox · ticket form               ├─ agent: classify → retrieve → decide → draft
  resolution view                   ├─ SQLite (tickets, resolutions, KB + embeddings)
                                     └─ LLM tiers: Ollama → cloud API → rule template
                                                        │
                                              Ollama (11434)
                                              nomic-embed-text (RAG) · qwen2.5:14b (replies)
```

- **Deterministic safety**: classification + the resolve/escalate decision are deterministic and
  eval-gated. The LLM only phrases the reply. A hard gate forces escalation on **security, legal,
  abuse, and refund** tickets — proven at **100% must-escalate recall**.
- **Real RAG**: KB articles are embedded with `nomic-embed-text`; retrieval is cosine similarity.
- **Grounded replies**: the model may only use retrieved KB context — it can't invent policy or
  promise refunds.

Full design in [`specs/resolvr-spec.md`](specs/resolvr-spec.md).

## Tech stack

| Layer    | Tech |
|----------|------|
| Backend  | Python · FastAPI · httpx · numpy · SQLite (stdlib) · pytest |
| Frontend | React 19 · Vite · TypeScript · Tailwind CSS 4 |
| LLM      | Ollama (`qwen2.5:14b` generation, `nomic-embed-text` embeddings) → OpenAI-compatible API fallback |

## Quick start

Prerequisites: Python 3.12+, Node 18+, and [Ollama](https://ollama.com) running locally.

```bash
# 1. Pull the models Resolvr uses
ollama pull qwen2.5:14b
ollama pull nomic-embed-text

# 2. One command brings up both services
make dev
# backend → http://localhost:8000  (docs at /docs)
# frontend → http://localhost:5173
```

Or run them separately:

```bash
# Backend
cd backend
python -m venv .venv && ./.venv/bin/pip install -r requirements.txt
./.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install && npm run dev
```

Docker:

```bash
docker compose up --build   # set OLLAMA_BASE_URL=http://host.docker.internal:11434
```

## Configuration

Copy `backend/.env.example` to `backend/.env`. Key settings:

| Var | Default | Notes |
|-----|---------|-------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | local Ollama |
| `OLLAMA_MODEL` | `qwen2.5:14b` | reply generation |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | RAG embeddings |
| `LLM_API_KEY` | _(empty)_ | set to enable the cloud fallback tier |
| `LLM_API_BASE_URL` | `https://api.openai.com/v1` | any OpenAI-compatible endpoint |
| `COVERAGE_THRESHOLD` | `0.6` | min cosine to auto-answer, else escalate |

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/api/health` | Ollama reachability + model names + KB size |
| POST | `/api/tickets` | create a ticket, run the agent, persist + return the resolution |
| GET  | `/api/tickets` | inbox (newest first) |
| GET  | `/api/tickets/{id}` | ticket + stored resolution |
| POST | `/api/resolve` | run the agent without persisting |
| GET  | `/api/kb` | list KB articles |
| POST | `/api/kb` | add an article (id derived from title), embed it, rebuild the index |
| PUT  | `/api/kb/{id}` | edit an article and re-embed it |
| DELETE | `/api/kb/{id}` | remove an article and rebuild the index |
| POST | `/api/kb/reindex` | recompute embeddings |

The **Knowledge base** tab in the UI is a full CRUD editor over these endpoints —
every add/edit/delete re-embeds the affected article and rebuilds the live retrieval
index in place, so new answers are searchable immediately without a restart.

## Tests

```bash
cd backend && ./.venv/bin/python -m pytest
```

- `test_eval.py` — offline safety gate: 100% must-escalate recall, category & action accuracy.
- `test_rag.py` — real embeddings + retrieval + full pipeline (skips if Ollama is down).
- `test_api.py` — FastAPI integration via TestClient.

## How it decides

| Ticket | Category | Outcome |
|--------|----------|---------|
| "How do I reset my password?" | account | **resolve** — drafted from KB |
| "Where's my invoice?" | billing | **resolve** |
| "I want a refund" | refund | **escalate** → Billing |
| "My account was hacked" | security | **escalate** → Trust & Safety |
| "I'll see you in court" | legal | **escalate** → Legal & Compliance |

---

Built by [Rohit Raj](https://rohitraj.tech). One of a series of autonomous agents aimed at
billion-dollar markets — see [rohitraj.tech/agents](https://rohitraj.tech/agents).

---

### 🤝 Work with me

I'm an **AI Consultant · Forward Deployed Engineer** — I embed with teams and ship AI to production: agents, MCP integrations, and LLM features, with evals proving they work.

**→ [rohitraj.tech/en/hire](https://rohitraj.tech/en/hire)**
