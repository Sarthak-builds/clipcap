"""One place that picks the LLM provider (ADR 0006). Jobs and the /chat agent both use it."""

from typing import Any

from app.adapters.llm.base import Llm, LlmConfigError, TokenBudget, model_for
from app.adapters.llm.claude import ClaudeLlm
from app.adapters.llm.gemini import GeminiLlm, JsonHttp
from app.config import LlmSettings

_PROVIDERS = ("anthropic", "gemini")


def _has_key(provider: str, cfg: LlmSettings) -> bool:
    return bool(cfg.anthropic_key if provider == "anthropic" else cfg.gemini_key)


def resolve_provider(cfg: LlmSettings) -> str | None:
    """`CLIPCAP_LLM_PROVIDER` wins. Default: anthropic, then gemini. None when no key fits."""
    if cfg.provider:
        if cfg.provider not in _PROVIDERS:
            raise LlmConfigError("CLIPCAP_LLM_PROVIDER must be gemini or anthropic")
        return cfg.provider if _has_key(cfg.provider, cfg) else None
    return next((p for p in _PROVIDERS if _has_key(p, cfg)), None)


def build_llm(
    task: str,
    cfg: LlmSettings,
    budget: TokenBudget,
    *,
    client: Any = None,
    http: JsonHttp | None = None,
) -> Llm:
    """`client` is the Anthropic SDK client and `http` the Gemini client; both are test seams."""
    provider = resolve_provider(cfg)
    if provider is None:
        raise LlmConfigError("no LLM API key: set GEMINI_API_KEY or ANTHROPIC_API_KEY")
    model = model_for(task, cfg)
    if provider == "gemini":
        return GeminiLlm(
            model, cfg.gemini_key, http=http, budget=budget, min_interval_s=cfg.min_interval_s
        )
    return ClaudeLlm(model, budget=budget, client=client)
