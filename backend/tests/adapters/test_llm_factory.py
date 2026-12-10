"""Provider switch: one factory for jobs and the /chat agent."""

import pytest

from app.adapters.llm import (
    ClaudeLlm,
    GeminiLlm,
    LlmConfigError,
    TokenBudget,
    build_llm,
    resolve_provider,
)

MODELS = {"CLIPFORGE_LLM_MODEL_CLEANUP": "m-c", "CLIPFORGE_LLM_MODEL_AGENT": "m-a"}


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, None),
        ({"ANTHROPIC_API_KEY": "a"}, "anthropic"),
        ({"GEMINI_API_KEY": "g"}, "gemini"),
        ({"GOOGLE_API_KEY": "g"}, "gemini"),
        ({"ANTHROPIC_API_KEY": "a", "GEMINI_API_KEY": "g"}, "anthropic"),
        (
            {"ANTHROPIC_API_KEY": "a", "GEMINI_API_KEY": "g", "CLIPFORGE_LLM_PROVIDER": "gemini"},
            "gemini",
        ),
        (
            {
                "ANTHROPIC_API_KEY": "a",
                "GEMINI_API_KEY": "g",
                "CLIPFORGE_LLM_PROVIDER": "anthropic",
            },
            "anthropic",
        ),
        ({"GEMINI_API_KEY": "g", "CLIPFORGE_LLM_PROVIDER": "anthropic"}, None),
        ({"ANTHROPIC_API_KEY": "a", "CLIPFORGE_LLM_PROVIDER": "gemini"}, None),
    ],
)
def test_resolve_provider_when_env_given_follows_matrix(
    env: dict[str, str], expected: str | None
) -> None:
    assert resolve_provider(env) == expected


def test_resolve_provider_when_provider_unknown_raises() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_PROVIDER"):
        resolve_provider({"CLIPFORGE_LLM_PROVIDER": "openai"})


def test_build_llm_when_gemini_selected_returns_gemini_with_task_model() -> None:
    llm = build_llm("cleanup", {"GEMINI_API_KEY": "g", **MODELS}, TokenBudget(10))

    assert isinstance(llm, GeminiLlm)


def test_build_llm_when_anthropic_selected_returns_claude() -> None:
    llm = build_llm("agent", {"ANTHROPIC_API_KEY": "a", **MODELS}, TokenBudget(10), client=object())

    assert isinstance(llm, ClaudeLlm)


def test_build_llm_when_no_key_raises_config_error() -> None:
    with pytest.raises(LlmConfigError, match="API_KEY"):
        build_llm("cleanup", MODELS, TokenBudget(10))


def test_build_llm_when_model_missing_raises_config_error() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_MODEL_CLEANUP"):
        build_llm("cleanup", {"GEMINI_API_KEY": "g"}, TokenBudget(10))
