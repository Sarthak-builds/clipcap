"""Gemini adapter over the REST API. No SDK: a small injectable JSON HTTP client.

Docs (checked 2026-12):
- generateContent: https://ai.google.dev/api/generate-content
  `POST {base}/v1beta/models/{model}:generateContent`, body `contents`, `systemInstruction`,
  `generationConfig.maxOutputTokens`. Reply: `candidates[].content.parts[].text`,
  `candidates[].finishReason`, `promptFeedback.blockReason` (no candidates when blocked),
  `usageMetadata.{promptTokenCount,candidatesTokenCount,thoughtsTokenCount,totalTokenCount}`.
- API key header `x-goog-api-key`: https://ai.google.dev/gemini-api/docs/api-key
- Errors (429, 5xx are retryable): https://ai.google.dev/gemini-api/docs/troubleshooting

The key lives only in a private field and the request header. It is never in repr or errors.
"""

import importlib
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol, cast

from app.adapters.llm.base import (
    LlmBlockedError,
    LlmEmptyError,
    LlmRequestError,
    TokenBudget,
)

type Json = Mapping[str, object]

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
_USAGE_KEYS = ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount")
_BLOCKED_FINISH = frozenset({"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"})
_MAX_WAIT_S = 60.0


@dataclass(frozen=True)
class HttpReply:
    status: int
    headers: Mapping[str, str]  # lower-case names
    body: Json


class JsonHttp(Protocol):
    def post_json(self, url: str, *, headers: Mapping[str, str], body: Json) -> HttpReply: ...


class HttpxJsonClient:
    """Real client. httpx is the optional extra `hosted`, imported lazily."""

    def __init__(self, timeout_s: float = 60.0) -> None:
        self._timeout_s = timeout_s

    def post_json(self, url: str, *, headers: Mapping[str, str], body: Json) -> HttpReply:
        try:
            httpx = importlib.import_module("httpx")
        except ImportError as exc:
            raise RuntimeError("httpx missing: run `uv sync --extra hosted`") from exc
        response = httpx.post(url, headers=dict(headers), json=dict(body), timeout=self._timeout_s)
        data: object
        try:
            data = response.json()
        except ValueError:
            data = None
        parsed: Json = cast(Json, data) if isinstance(data, dict) else {}
        lowered = {str(k).lower(): str(v) for k, v in response.headers.items()}
        return HttpReply(response.status_code, lowered, parsed)


class GeminiLlm:
    def __init__(
        self,
        model: str,
        api_key: str,
        *,
        http: JsonHttp | None = None,
        budget: TokenBudget | None = None,
        max_output_tokens: int = 1024,
        max_retries: int = 5,
        backoff_base_s: float = 1.0,
        rate_limit_wait_s: float = 5.0,
        min_interval_s: float = 0.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._http: JsonHttp = http or HttpxJsonClient()
        self._budget = budget
        self._max_output_tokens = max_output_tokens
        self._max_retries = max_retries
        self._backoff_base_s = backoff_base_s
        # A 429 without Retry-After is a per-minute quota: wait longer than for a 5xx.
        self._rate_limit_wait_s = rate_limit_wait_s
        self._min_interval_s = min_interval_s
        self._clock = clock
        self._last_call: float | None = None
        self._sleep = sleep or _real_sleep

    def __repr__(self) -> str:
        return f"GeminiLlm(model={self._model!r})"

    def complete(self, system: str, user: str) -> str:
        reply = self._post_with_retry(system, user)
        usage = reply.body.get("usageMetadata")
        if self._budget is not None and isinstance(usage, dict):
            usage_map = cast(Json, usage)
            self._budget.charge(sum(_int(usage_map.get(k)) for k in _USAGE_KEYS))
        return _text(reply.body)

    def _post_with_retry(self, system: str, user: str) -> HttpReply:
        url = f"{BASE_URL}/models/{self._model}:generateContent"
        headers = {"x-goog-api-key": self._api_key, "content-type": "application/json"}
        body: Json = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": self._max_output_tokens},
        }
        for attempt in range(self._max_retries + 1):
            self._throttle()
            reply = self._http.post_json(url, headers=headers, body=body)
            self._last_call = self._clock()
            if reply.status < 400:
                return reply
            retryable = reply.status == 429 or reply.status >= 500
            if not retryable or attempt == self._max_retries:
                # Status only: the reply body could echo the key.
                raise LlmRequestError(f"Gemini request failed with status {reply.status}")
            self._sleep(self._wait_s(reply, attempt))
        raise AssertionError("unreachable")  # pragma: no cover

    def _throttle(self) -> None:
        """Keep calls at least `min_interval_s` apart (free-tier requests per minute)."""
        if self._min_interval_s <= 0 or self._last_call is None:
            return
        gap = self._clock() - self._last_call
        if gap < self._min_interval_s:
            self._sleep(self._min_interval_s - gap)

    def _wait_s(self, reply: HttpReply, attempt: int) -> float:
        base = self._rate_limit_wait_s if reply.status == 429 else self._backoff_base_s
        try:
            hinted = float(reply.headers.get("retry-after", ""))
        except ValueError:
            hinted = base * 2**attempt
        return min(max(hinted, 0.0), _MAX_WAIT_S)


def _real_sleep(seconds: float) -> None:
    import time

    time.sleep(seconds)


def _int(value: object) -> int:
    return value if isinstance(value, int) else 0


def _text(body: Json) -> str:
    feedback = body.get("promptFeedback")
    if isinstance(feedback, dict):
        reason = cast(Json, feedback).get("blockReason")
        if reason:
            raise LlmBlockedError(f"Gemini blocked the prompt: {reason}")
    candidates = body.get("candidates")
    first = cast(object, candidates[0]) if isinstance(candidates, list) and candidates else None
    if not isinstance(first, dict):
        raise LlmEmptyError("Gemini returned no candidates")
    cand = cast(Json, first)
    finish = cand.get("finishReason")
    if isinstance(finish, str) and finish in _BLOCKED_FINISH:
        raise LlmBlockedError(f"Gemini blocked the answer: {finish}")
    content = cand.get("content")
    parts = cast(Json, content).get("parts") if isinstance(content, dict) else None
    texts = [
        p["text"]
        for p in (cast(list[Json], parts) if isinstance(parts, list) else [])
        if isinstance(p, dict) and isinstance(p.get("text"), str)
    ]
    out = "".join(cast(list[str], texts))
    if not out:
        raise LlmEmptyError("Gemini returned no text")
    return out
