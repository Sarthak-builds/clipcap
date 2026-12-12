import pytest

from app.adapters.llm import (
    CostCapExceededError,
    FakeLlm,
    LlmConfigError,
    TokenBudget,
    model_for,
)
from app.config import Settings


def test_fake_llm_when_replies_scripted_returns_in_order_and_records_calls() -> None:
    llm = FakeLlm(["one", "two"])
    assert llm.complete("sys", "u1") == "one"
    assert llm.complete("sys", "u2") == "two"
    assert llm.calls == [("sys", "u1"), ("sys", "u2")]


def test_fake_llm_when_replies_run_out_raises() -> None:
    llm = FakeLlm([])
    with pytest.raises(RuntimeError):
        llm.complete("s", "u")


def test_budget_when_tokens_exceed_cap_raises() -> None:
    budget = TokenBudget(max_tokens=10)
    budget.charge(6)
    with pytest.raises(CostCapExceededError):
        budget.charge(5)


def test_fake_llm_when_budget_attached_counts_tokens() -> None:
    budget = TokenBudget(max_tokens=100)
    FakeLlm(["a b c"], budget=budget).complete("x y", "z")
    assert budget.used == 6


def test_model_for_when_env_set_returns_it() -> None:
    assert (
        model_for("cleanup", Settings.from_env({"CLIPCAP_LLM_MODEL_CLEANUP": "m-x"}).llm) == "m-x"
    )


def test_model_for_when_env_missing_raises() -> None:
    with pytest.raises(LlmConfigError):
        model_for("cleanup", Settings().llm)


class _Block:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class _Usage:
    input_tokens = 7
    output_tokens = 3


class _Response:
    content = [_Block("hi "), _Block("there")]
    usage = _Usage()


class _Messages:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}

    def create(self, **kwargs: object) -> _Response:
        self.kwargs = kwargs
        return _Response()


class _Client:
    def __init__(self) -> None:
        self.messages = _Messages()


def test_claude_llm_when_called_sends_model_and_charges_usage() -> None:
    from app.adapters.llm import ClaudeLlm

    client, budget = _Client(), TokenBudget(100)
    out = ClaudeLlm("m-x", budget, client=client).complete("sys", "usr")
    assert out == "hi there"
    assert client.messages.kwargs["model"] == "m-x"
    assert client.messages.kwargs["system"] == "sys"
    assert budget.used == 10


@pytest.mark.integration
def test_claude_llm_when_real_api_returns_text() -> None:
    import os

    from app.adapters.llm import ClaudeLlm

    model = model_for("cleanup", Settings.from_env(os.environ).llm)
    assert ClaudeLlm(model, TokenBudget(2000), 32).complete("Reply with one word.", "ping")
