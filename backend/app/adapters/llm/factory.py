"""One place that picks the LLM provider (ADR 0006). Jobs and the /chat agent both use it."""

from collections.abc import Mapping
from typing import Any

from app.adapters.llm.base import Llm, LlmConfigError, TokenBudget, model_for
from app.adapters.llm.claude import ClaudeLlm
from app.adapters.llm.gemini import GeminiLlm, JsonHttp

_PROVIDERS = ("anthropic", "gemini")


def gemini_key(env: Mapping[str, str]) -> str:
    return env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or ""


def _has_key(provider: str, env: Mapping[str, str]) -> bool:
    return bool(env.get("ANTHROPIC_API_KEY") if provider == "anthropic" else gemini_key(env))


def resolve_provider(env: Mapping[str, str]) -> str | None:
    """`CLIPCAP_LLM_PROVIDER` wins. Default: anthropic, then gemini. None when no key fits."""
    chosen = env.get("CLIPCAP_LLM_PROVIDER", "").strip().lower()
    if chosen:
        if chosen not in _PROVIDERS:
            raise LlmConfigError("CLIPCAP_LLM_PROVIDER must be gemini or anthropic")
        return chosen if _has_key(chosen, env) else None
    return next((p for p in _PROVIDERS if _has_key(p, env)), None)


def build_llm(
    task: str,
    env: Mapping[str, str],
    budget: TokenBudget,
    *,
    client: Any = None,
    http: JsonHttp | None = None,
) -> Llm:
    """`client` is the Anthropic SDK client and `http` the Gemini client; both are test seams."""
    provider = resolve_provider(env)
    if provider is None:
        raise LlmConfigError("no LLM API key: set GEMINI_API_KEY or ANTHROPIC_API_KEY")
    model = model_for(task, env)
    if provider == "gemini":
        # Free tier allows few requests per minute: space calls out (override via env).
        gap = float(env.get("CLIPCAP_LLM_MIN_INTERVAL_S", "4.0"))
        return GeminiLlm(model, gemini_key(env), http=http, budget=budget, min_interval_s=gap)
    return ClaudeLlm(model, budget=budget, client=client)
