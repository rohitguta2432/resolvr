"""Pytest setup — runs before any test module imports the app, so it can point
the backend at a throwaway DB and disable LLM-backed seeding for speed.
"""

import os
import tempfile

_TEST_DB = os.path.join(tempfile.gettempdir(), "resolvr_test.db")
if os.path.exists(_TEST_DB):
    os.remove(_TEST_DB)
os.environ["RESOLVR_DB"] = _TEST_DB
os.environ["RESOLVR_SEED"] = "0"
