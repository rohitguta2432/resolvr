"""Runtime configuration, all overridable via environment variables.

Kept dependency-free (plain os.getenv) so the backend has no settings-library
requirement. See ../../.env.example for the documented set.
"""

import os

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")

# Any OpenAI-compatible endpoint. Leave LLM_API_KEY empty to disable the cloud tier.
LLM_API_BASE_URL = os.getenv("LLM_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_API_MODEL = os.getenv("LLM_API_MODEL", "gpt-4o-mini")

LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "25"))
EMBED_TIMEOUT_S = float(os.getenv("EMBED_TIMEOUT_S", "30"))

# Cosine similarity below this means the KB doesn't cover the question well
# enough to answer — the agent escalates instead of guessing.
COVERAGE_THRESHOLD = float(os.getenv("COVERAGE_THRESHOLD", "0.6"))

_DEFAULT_DB = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolvr.db"))
DB_PATH = os.path.abspath(os.getenv("RESOLVR_DB", _DEFAULT_DB))

# Seed demo tickets on a fresh DB. Set RESOLVR_SEED=0 in tests to skip the
# (LLM-backed) seeding for speed.
SEED = os.getenv("RESOLVR_SEED", "1") != "0"

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]
