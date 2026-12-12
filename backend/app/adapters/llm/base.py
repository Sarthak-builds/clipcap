"""Llm Protocol, fake, token budget (cost cap) and model config (spec 03)."""

from collections.abc import Mapping
from typing import Protocol


class Llm(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class LlmConfigError(RuntimeError):
    """A required LLM setting is missing."""


class LlmRequestError(RuntimeError):
    """An LLM call failed. `retryable` tells the caller whether a later retry can help."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class LlmBlockedError(LlmRequestError):
    """A safety filter refused the prompt or the reply. Retrying the same text will not help."""

    def __init__(self, message: str) -> None:
        super().__init__(message, retryable=False)


class CostCapExceededError(RuntimeError):
    """The per-job token cap is used up."""


class TokenBudget:
    """Per-job token counter. `charge` raises once the cap is passed."""

    def __init__(self, max_tokens: int) -> None:
        self.max_tokens = max_tokens
        self.used = 0

    def charge(self, tokens: int) -> None:
        self.used += tokens
        if self.used > self.max_tokens:
            raise CostCapExceededError(f"token cap {self.max_tokens} exceeded")


def model_for(task: str, env: Mapping[str, str]) -> str:
    """Read the model ID for a task from env. IDs are never hard-coded."""
    key = f"CLIPFORGE_LLM_MODEL_{task.upper()}"
    value = env.get(key)
    if not value:
        raise LlmConfigError(f"{key} is not set")
    return value


class FakeLlm:
    """Scripted replies, recorded calls. For tests only."""

    def __init__(self, replies: list[str], budget: TokenBudget | None = None) -> None:
        self._replies = list(replies)
        self._budget = budget
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if not self._replies:
            raise RuntimeError("FakeLlm has no replies left")
        reply = self._replies.pop(0)
        if self._budget is not None:
            self._budget.charge(len((system + " " + user + " " + reply).split()))
        return reply
