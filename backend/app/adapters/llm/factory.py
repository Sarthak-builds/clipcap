"""One place that picks the LLM provider from env (ADR 0006).

`CLIPFORGE_LLM_PROVIDER` = `anthropic` | `gemini`. When unset: Anthropic if its key is set,
else Gemini if its key is set, else none. Model IDs come from `CLIPFORGE_LLM_MODEL_<TASK>`.
"""

import time
from collections.abc import Callable, Mapping
from typing import Any

from app.adapters.llm.base import Llm, LlmConfigError, TokenBudget, model_for
from app.adapters.llm.claude import ClaudeLlm
from app.adapters.llm.gemini import GeminiLlm, JsonHttp, UrllibJsonClient

PROVIDER_VAR = "CLIPFORGE_LLM_PROVIDER"
NO_KEY_MESSAGE = "No LLM key set: set ANTHROPIC_API_KEY or GEMINI_API_KEY (or GOOGLE_API_KEY)"


def gemini_key(env: Mapping[str, str]) -> str | None:
    return env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or None


def resolve_provider(env: Mapping[str, str]) -> str | None:
    """Return `anthropic`, `gemini` or None (no key). A forced provider needs its key."""
    forced = env.get(PROVIDER_VAR, "").strip().lower()
    if forced == "anthropic":
        if not env.get("ANTHROPIC_API_KEY"):
            raise LlmConfigError(f"{PROVIDER_VAR}=anthropic but ANTHROPIC_API_KEY is not set")
        return "anthropic"
    if forced == "gemini":
        if not gemini_key(env):
            raise LlmConfigError(f"{PROVIDER_VAR}=gemini but GEMINI_API_KEY is not set")
        return "gemini"
    if forced:
        raise LlmConfigError(f"{PROVIDER_VAR} must be 'anthropic' or 'gemini'")
    if env.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "gemini" if gemini_key(env) else None


def build_llm_factory(
    env: Mapping[str, str],
    task: str,
    anthropic_client: Any = None,
    http: JsonHttp | None = None,
) -> Callable[[TokenBudget], Llm]:
    """Return `budget -> Llm` for a task. Raises `LlmConfigError` on a missing key or model."""
    provider = resolve_provider(env)
    if provider is None:
        raise LlmConfigError(NO_KEY_MESSAGE)
    model = model_for(task, env)
    if provider == "anthropic":
        return lambda budget: ClaudeLlm(model, budget=budget, client=anthropic_client)
    key = gemini_key(env) or ""
    client = http or UrllibJsonClient()
    return lambda budget: GeminiLlm(model, key, http=client, budget=budget, sleep=time.sleep)
