"""Live Gemini check. Run: `uv run pytest -m integration tests/adapters/test_gemini_live.py`.

Needs GEMINI_API_KEY (or GOOGLE_API_KEY) and CLIPFORGE_LLM_MODEL_CLEANUP in the environment.
It fails loudly when they are missing: a skipped live test hides a broken setup.
"""

import os
import time

import pytest

from app.adapters.llm import TokenBudget, model_for
from app.adapters.llm.factory import gemini_key
from app.adapters.llm.gemini import GeminiLlm, UrllibJsonClient


@pytest.mark.integration
def test_complete_when_live_key_set_returns_text_and_counts_tokens() -> None:
    key = gemini_key(os.environ)
    assert key, "set GEMINI_API_KEY (or GOOGLE_API_KEY) for this live test"
    model = model_for("cleanup", os.environ)
    budget = TokenBudget(10_000)
    llm = GeminiLlm(model, key, http=UrllibJsonClient(), budget=budget, sleep=time.sleep)

    reply = llm.complete("Answer with one word.", "Say hello.")

    assert reply.strip()
    assert budget.used > 0
