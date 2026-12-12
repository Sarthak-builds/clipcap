"""GeminiLlm over a fake JSON HTTP client. No network."""

from collections.abc import Mapping

import pytest

from app.adapters.llm import CostCapExceededError, LlmBlockedError, LlmRequestError, TokenBudget
from app.adapters.llm.gemini import GeminiLlm, HttpReply

KEY = "sekret-key-123"
MODEL = "model-x"


class FakeJsonHttp:
    """Scripted replies, recorded requests."""

    def __init__(self, replies: list[HttpReply]) -> None:
        self._replies = list(replies)
        self.requests: list[tuple[str, Mapping[str, str], Mapping[str, object]]] = []

    def post_json(
        self, url: str, *, headers: Mapping[str, str], body: Mapping[str, object]
    ) -> HttpReply:
        self.requests.append((url, headers, body))
        return self._replies.pop(0)


def ok(text: str = "hello", prompt: int = 7, out: int = 3, thoughts: int = 0) -> HttpReply:
    usage: dict[str, object] = {"promptTokenCount": prompt, "candidatesTokenCount": out}
    if thoughts:
        usage["thoughtsTokenCount"] = thoughts
    body: dict[str, object] = {
        "candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}],
        "usageMetadata": usage,
    }
    return HttpReply(200, {}, body)


def llm(
    http: FakeJsonHttp,
    budget: TokenBudget | None = None,
    sleeps: list[float] | None = None,
) -> GeminiLlm:
    log = sleeps if sleeps is not None else []
    return GeminiLlm(MODEL, KEY, http=http, budget=budget, sleep=log.append)


def fail(status: int, headers: Mapping[str, str] | None = None) -> HttpReply:
    # The body echoes the key on purpose: error text must never carry it.
    return HttpReply(status, headers or {}, {"error": {"message": f"bad key {KEY}"}})


def test_complete_when_called_sends_system_instruction_and_key_header() -> None:
    http = FakeJsonHttp([ok("hi there")])

    assert llm(http).complete("be brief", "say hi") == "hi there"

    url, headers, body = http.requests[0]
    assert url == (
        "https://generativelanguage.googleapis.com/v1beta/models/model-x:generateContent"
    )
    assert headers["x-goog-api-key"] == KEY
    assert KEY not in url
    assert body["systemInstruction"] == {"parts": [{"text": "be brief"}]}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "say hi"}]}]
    assert body["generationConfig"] == {"maxOutputTokens": 1024}


def test_complete_when_usage_reported_charges_budget_with_prompt_and_output_and_thoughts() -> None:
    budget = TokenBudget(100)

    llm(FakeJsonHttp([ok(prompt=7, out=3, thoughts=5)]), budget).complete("s", "u")

    assert budget.used == 15


def test_complete_when_cap_passed_raises_cost_cap() -> None:
    with pytest.raises(CostCapExceededError):
        llm(FakeJsonHttp([ok(prompt=60, out=60)]), TokenBudget(100)).complete("s", "u")


def test_complete_when_429_with_retry_after_waits_that_long_then_succeeds() -> None:
    http = FakeJsonHttp([fail(429, {"retry-after": "7"}), ok("fine")])
    sleeps: list[float] = []

    assert llm(http, sleeps=sleeps).complete("s", "u") == "fine"

    assert sleeps == [7.0]
    assert len(http.requests) == 2


def test_complete_when_5xx_without_retry_after_backs_off_exponentially() -> None:
    http = FakeJsonHttp([fail(503), fail(500), ok("fine")])
    sleeps: list[float] = []

    llm(http, sleeps=sleeps).complete("s", "u")

    assert sleeps == [1.0, 2.0]


def test_complete_when_retry_after_is_huge_caps_the_wait() -> None:
    http = FakeJsonHttp([fail(429, {"retry-after": "9999"}), ok()])
    sleeps: list[float] = []

    llm(http, sleeps=sleeps).complete("s", "u")

    assert sleeps == [60.0]


def test_complete_when_429_persists_raises_retryable_error_without_key() -> None:
    http = FakeJsonHttp([fail(429)] * 4)

    with pytest.raises(LlmRequestError) as err:
        llm(http).complete("s", "u")

    assert err.value.retryable is True
    assert "429" in str(err.value)
    assert KEY not in str(err.value)
    assert len(http.requests) == 4


def test_complete_when_400_raises_non_retryable_error_without_retry() -> None:
    http = FakeJsonHttp([fail(400)])

    with pytest.raises(LlmRequestError) as err:
        llm(http).complete("s", "u")

    assert err.value.retryable is False
    assert KEY not in str(err.value)
    assert len(http.requests) == 1


def test_complete_when_prompt_blocked_raises_blocked_error() -> None:
    reply = HttpReply(200, {}, {"promptFeedback": {"blockReason": "SAFETY"}})

    with pytest.raises(LlmBlockedError, match="SAFETY"):
        llm(FakeJsonHttp([reply])).complete("s", "u")


def test_complete_when_candidate_stopped_for_safety_raises_blocked_error() -> None:
    reply = HttpReply(200, {}, {"candidates": [{"finishReason": "SAFETY"}]})

    with pytest.raises(LlmBlockedError, match="SAFETY"):
        llm(FakeJsonHttp([reply])).complete("s", "u")


def test_complete_when_reply_has_no_text_raises_retryable_error() -> None:
    reply = HttpReply(200, {}, {"candidates": [{"finishReason": "STOP"}]})

    with pytest.raises(LlmRequestError) as err:
        llm(FakeJsonHttp([reply])).complete("s", "u")

    assert err.value.retryable is True
    assert not isinstance(err.value, LlmBlockedError)


def test_repr_when_llm_built_hides_the_key() -> None:
    assert KEY not in repr(llm(FakeJsonHttp([])))
    assert KEY not in str(vars(llm(FakeJsonHttp([]))).get("_http"))
