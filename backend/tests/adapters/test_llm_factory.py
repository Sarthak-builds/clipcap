"""Provider selection (ADR 0006). No network."""

import pytest

from app.adapters.llm import ClaudeLlm, LlmConfigError, TokenBudget
from app.adapters.llm.factory import build_llm_factory, resolve_provider
from app.adapters.llm.gemini import GeminiLlm

MODELS = {"CLIPFORGE_LLM_MODEL_CLEANUP": "m", "CLIPFORGE_LLM_MODEL_AGENT": "m"}
ANTHROPIC = {"ANTHROPIC_API_KEY": "a"}
GEMINI = {"GEMINI_API_KEY": "g"}


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, None),
        (ANTHROPIC, "anthropic"),
        (GEMINI, "gemini"),
        ({"GOOGLE_API_KEY": "g"}, "gemini"),
        ({**ANTHROPIC, **GEMINI}, "anthropic"),
        ({**ANTHROPIC, **GEMINI, "CLIPFORGE_LLM_PROVIDER": "gemini"}, "gemini"),
        ({**ANTHROPIC, **GEMINI, "CLIPFORGE_LLM_PROVIDER": "Anthropic"}, "anthropic"),
    ],
)
def test_resolve_provider_when_env_given_follows_the_matrix(
    env: dict[str, str], expected: str | None
) -> None:
    assert resolve_provider(env) == expected


def test_resolve_provider_when_forced_provider_has_no_key_raises() -> None:
    with pytest.raises(LlmConfigError, match="GEMINI_API_KEY"):
        resolve_provider({**ANTHROPIC, "CLIPFORGE_LLM_PROVIDER": "gemini"})
    with pytest.raises(LlmConfigError, match="ANTHROPIC_API_KEY"):
        resolve_provider({**GEMINI, "CLIPFORGE_LLM_PROVIDER": "anthropic"})


def test_resolve_provider_when_value_unknown_raises() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_PROVIDER"):
        resolve_provider({"CLIPFORGE_LLM_PROVIDER": "openai"})


def test_factory_when_no_key_raises_naming_both_keys() -> None:
    with pytest.raises(LlmConfigError) as err:
        build_llm_factory({**MODELS}, "cleanup")
    assert "ANTHROPIC_API_KEY" in str(err.value)
    assert "GEMINI_API_KEY" in str(err.value)


def test_factory_when_model_missing_raises_naming_the_variable() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_MODEL_AGENT"):
        build_llm_factory(GEMINI, "agent")


def test_factory_when_gemini_selected_builds_gemini_llm() -> None:
    make = build_llm_factory({**GEMINI, **MODELS}, "cleanup")
    assert isinstance(make(TokenBudget(10)), GeminiLlm)


def test_factory_when_anthropic_selected_builds_claude_llm() -> None:
    make = build_llm_factory({**ANTHROPIC, **MODELS}, "cleanup", anthropic_client=object())
    assert isinstance(make(TokenBudget(10)), ClaudeLlm)


def test_factory_when_google_key_set_uses_it() -> None:
    make = build_llm_factory({"GOOGLE_API_KEY": "g", **MODELS}, "cleanup")
    assert isinstance(make(TokenBudget(10)), GeminiLlm)
