"""Claude adapter. The `anthropic` SDK is the optional extra `llm`, imported lazily."""

import importlib
from typing import Any

from app.adapters.llm.base import TokenBudget


class ClaudeLlm:
    def __init__(
        self,
        model: str,
        budget: TokenBudget | None = None,
        max_output_tokens: int = 1024,
        client: Any = None,
    ) -> None:
        self._model = model
        self._budget = budget
        self._max_output_tokens = max_output_tokens
        self._client: Any = client

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                sdk = importlib.import_module("anthropic")
            except ImportError as exc:
                raise RuntimeError("anthropic missing: run `uv sync --extra llm`") from exc
            self._client = sdk.Anthropic()  # key from ANTHROPIC_API_KEY, never logged
        return self._client

    def complete(self, system: str, user: str) -> str:
        response = self._get_client().messages.create(
            model=self._model,
            max_tokens=self._max_output_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        if self._budget is not None:
            self._budget.charge(response.usage.input_tokens + response.usage.output_tokens)
        return "".join(b.text for b in response.content if b.type == "text")
