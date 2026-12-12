"""Gemini adapter over the REST API. No SDK: a small injectable JSON HTTP client.

Docs (checked 2026-12):
- generateContent: https://ai.google.dev/api/generate-content
  `POST {base}/v1beta/models/{model}:generateContent`, body `contents`, `systemInstruction`,
  `generationConfig.maxOutputTokens`. Response: `candidates[].content.parts[].text`,
  `candidates[].finishReason`, `promptFeedback.blockReason`, `usageMetadata`.
- API key header `x-goog-api-key`: https://ai.google.dev/gemini-api/docs/api-key
- Errors and backoff advice (429, 5xx): https://ai.google.dev/gemini-api/docs/troubleshooting

The key lives only in a private field and the request header. Error text carries status only.
"""

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol, cast

from app.adapters.llm.base import LlmBlockedError, LlmRequestError, TokenBudget

type Json = Mapping[str, object]

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
MAX_RETRIES = 3
BACKOFF_BASE_S = 1.0
MAX_WAIT_S = (
    60.0  # Free-tier limits reset per minute: waiting longer in one call is not polite use.
)


@dataclass(frozen=True)
class HttpReply:
    status: int
    headers: Mapping[str, str]
    body: Json


class JsonHttp(Protocol):
    def post_json(self, url: str, *, headers: Mapping[str, str], body: Json) -> HttpReply: ...


class UrllibJsonClient:
    """Real client on the stdlib (no new dependency). HTTP error statuses are returned."""

    def __init__(self, timeout_s: float = 120.0) -> None:
        self._timeout_s = timeout_s

    def post_json(self, url: str, *, headers: Mapping[str, str], body: Json) -> HttpReply:
        request = urllib.request.Request(  # noqa: S310 - fixed https endpoint
            url, data=json.dumps(body).encode(), headers=dict(headers), method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_s) as response:  # noqa: S310
                return HttpReply(response.status, dict(response.headers), _json(response.read()))
        except urllib.error.HTTPError as exc:
            return HttpReply(exc.code, dict(exc.headers), _json(exc.read()))
        except urllib.error.URLError as exc:
            # Reason only: the URL is safe, but keep the text short and free of headers.
            raise LlmRequestError(f"Gemini network error: {exc.reason}", retryable=True) from None


def _json(raw: bytes) -> Json:
    try:
        return _obj(json.loads(raw))
    except ValueError:
        return {}


class GeminiLlm:
    def __init__(
        self,
        model: str,
        api_key: str,
        *,
        http: JsonHttp,
        budget: TokenBudget | None = None,
        max_output_tokens: int = 1024,
        sleep: Callable[[float], None],
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._http = http
        self._budget = budget
        self._max_output_tokens = max_output_tokens
        self._sleep = sleep

    def complete(self, system: str, user: str) -> str:
        body: Json = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": self._max_output_tokens},
        }
        reply = self._post_with_retry(body)
        usage = _obj(reply.body.get("usageMetadata"))
        if self._budget is not None:
            self._budget.charge(sum(_int(usage.get(k)) for k in _USAGE_KEYS))
        return _text_or_raise(reply.body)

    def _post_with_retry(self, body: Json) -> HttpReply:
        url = f"{BASE_URL}/models/{self._model}:generateContent"
        headers = {"x-goog-api-key": self._api_key, "content-type": "application/json"}
        for attempt in range(MAX_RETRIES + 1):
            reply = self._http.post_json(url, headers=headers, body=body)
            if reply.status < 400:
                return reply
            retryable = reply.status in (408, 429) or reply.status >= 500
            if not retryable or attempt == MAX_RETRIES:
                # Status only: the body could echo the key or the prompt.
                raise LlmRequestError(
                    f"Gemini request failed with status {reply.status}", retryable=retryable
                )
            self._sleep(_wait_s(reply, attempt))
        raise AssertionError("unreachable")  # pragma: no cover


def _wait_s(reply: HttpReply, attempt: int) -> float:
    """Respect Retry-After (seconds form), else exponential backoff; always bounded."""
    header = {k.lower(): v for k, v in reply.headers.items()}.get("retry-after", "")
    try:
        wanted = float(header)
    except ValueError:
        wanted = BACKOFF_BASE_S * 2**attempt
    return min(max(wanted, 0.0), MAX_WAIT_S)


def _text_or_raise(body: Json) -> str:
    reason = _obj(body.get("promptFeedback")).get("blockReason")
    if isinstance(reason, str):
        raise LlmBlockedError(f"Gemini blocked the prompt: {reason}")
    text = _text(body)
    if text:
        return text
    finish = _first_candidate(body).get("finishReason")
    if isinstance(finish, str) and finish in _BLOCKED_FINISH:
        raise LlmBlockedError(f"Gemini blocked the reply: {finish}")
    raise LlmRequestError("Gemini returned no text", retryable=True)


# https://ai.google.dev/api/generate-content : finishReason values that mean a filter stopped it.
_BLOCKED_FINISH = frozenset(
    {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "IMAGE_SAFETY"}
)

_USAGE_KEYS = ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount")


def _obj(value: object) -> Json:
    return cast(Json, value) if isinstance(value, dict) else {}


def _int(value: object) -> int:
    return value if isinstance(value, int) else 0


def _first_candidate(body: Json) -> Json:
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return {}
    return _obj(cast(list[object], candidates)[0])


def _text(body: Json) -> str:
    first = _first_candidate(body)
    parts = _obj(first.get("content")).get("parts")
    if not isinstance(parts, list):
        return ""
    texts = [_obj(p).get("text") for p in cast(list[object], parts)]
    return "".join(t for t in texts if isinstance(t, str))
