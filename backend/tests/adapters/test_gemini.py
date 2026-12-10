"""GeminiLlm over a fake JSON HTTP client. No network."""

from collections.abc import Mapping

import pytest

from app.adapters.llm import (
    CostCapExceededError,
    LlmBlockedError,
    LlmEmptyError,
    LlmRequestError,
    TokenBudget,
)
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


def llm(http: FakeJsonHttp, budget: TokenBudget | None = None, **kw: object) -> GeminiLlm:
    return GeminiLlm(MODEL, KEY, http=http, budget=budget, sleep=lambda _s: None, **kw)  # type: ignore[arg-type]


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


def test_complete_when_429_with_retry_after_waits_then_succeeds() -> None:
    http = FakeJsonHttp([HttpReply(429, {"retry-after": "7"}, {}), ok("fine")])
    waits: list[float] = []
    g = GeminiLlm(MODEL, KEY, http=http, sleep=waits.append)

    assert g.complete("s", "u") == "fine"
    assert waits == [7.0]


def test_complete_when_5xx_without_retry_after_uses_exponential_backoff() -> None:
    http = FakeJsonHttp([HttpReply(503, {}, {}), HttpReply(500, {}, {}), ok("fine")])
    waits: list[float] = []
    g = GeminiLlm(MODEL, KEY, http=http, sleep=waits.append, backoff_base_s=1.0)

    assert g.complete("s", "u") == "fine"
    assert waits == [1.0, 2.0]


def test_complete_when_retries_used_up_raises_request_error_without_key() -> None:
    http = FakeJsonHttp([HttpReply(429, {}, {"error": {"message": KEY}})] * 3)
    g = GeminiLlm(MODEL, KEY, http=http, sleep=lambda _s: None, max_retries=2)

    with pytest.raises(LlmRequestError) as err:
        g.complete("s", "u")

    assert "429" in str(err.value)
    assert KEY not in str(err.value)
    assert len(http.requests) == 3


def test_complete_when_4xx_raises_at_once_without_retry() -> None:
    http = FakeJsonHttp([HttpReply(400, {}, {}), ok()])

    with pytest.raises(LlmRequestError, match="400"):
        llm(http).complete("s", "u")

    assert len(http.requests) == 1


def test_complete_when_prompt_blocked_raises_blocked_and_still_charges_budget() -> None:
    body: dict[str, object] = {
        "promptFeedback": {"blockReason": "SAFETY"},
        "usageMetadata": {"promptTokenCount": 4},
    }
    budget = TokenBudget(100)

    with pytest.raises(LlmBlockedError, match="SAFETY"):
        llm(FakeJsonHttp([HttpReply(200, {}, body)]), budget).complete("s", "u")

    assert budget.used == 4


def test_complete_when_candidate_finishes_with_safety_raises_blocked() -> None:
    body: dict[str, object] = {"candidates": [{"finishReason": "SAFETY"}]}

    with pytest.raises(LlmBlockedError, match="SAFETY"):
        llm(FakeJsonHttp([HttpReply(200, {}, body)])).complete("s", "u")


def test_complete_when_reply_has_no_text_raises_empty() -> None:
    body: dict[str, object] = {"candidates": [{"content": {"parts": []}, "finishReason": "STOP"}]}

    with pytest.raises(LlmEmptyError):
        llm(FakeJsonHttp([HttpReply(200, {}, body)])).complete("s", "u")


def test_repr_when_built_hides_key() -> None:
    assert KEY not in repr(llm(FakeJsonHttp([])))


@pytest.mark.integration
def test_complete_when_live_key_set_returns_text() -> None:
    import os

    key = os.environ.get("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"]
    live = GeminiLlm(os.environ["CLIPCAP_LLM_MODEL_CLEANUP"], key)

    assert live.complete("Reply with one word.", "Say hello.").strip()


def test_complete_when_429_without_retry_after_waits_for_the_quota_window() -> None:
    quota = HttpReply(429, {}, {})
    http = FakeJsonHttp([quota, quota, ok("fine")])
    waits: list[float] = []
    g = GeminiLlm(MODEL, KEY, http=http, sleep=waits.append)

    assert g.complete("s", "u") == "fine"
    assert waits[0] >= 5.0 and waits[1] > waits[0]


def test_complete_waits_the_min_interval_when_two_calls_follow_each_other() -> None:
    http = FakeJsonHttp([ok("a"), ok("b")])
    waits: list[float] = []
    g = GeminiLlm(
        MODEL, KEY, http=http, sleep=waits.append, min_interval_s=4.0, clock=lambda: 100.0
    )

    g.complete("s", "u")
    g.complete("s", "u")

    assert waits == [4.0]
