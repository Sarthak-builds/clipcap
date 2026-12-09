"""Shared parts of hosted ASR adapters (ADR 0004): opt-in gate, HTTP seam, JSON helpers.

Hosted adapters send audio to a third party. They run only after an explicit opt-in,
only on the user's own clips. API keys come from env and are never logged or put in repr.
"""

import importlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, cast

from app.adapters.transcriber.base import HostedAsrNotEnabledError

type Json = Mapping[str, object]


class HttpClient(Protocol):
    def post_file(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        fields: Sequence[tuple[str, str]],
        file_field: str,
        file_path: Path,
    ) -> Json: ...


class HttpxClient:
    """Real client. httpx is the optional extra `hosted`, imported lazily."""

    def __init__(self, timeout_s: float = 120.0) -> None:
        self._timeout_s = timeout_s

    def post_file(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        fields: Sequence[tuple[str, str]],
        file_field: str,
        file_path: Path,
    ) -> Json:
        try:
            httpx = importlib.import_module("httpx")
        except ImportError as exc:
            raise RuntimeError("httpx missing: run `uv sync --extra hosted`") from exc
        with file_path.open("rb") as handle:
            response = httpx.post(
                url,
                headers=dict(headers),
                data=list(fields),
                files={file_field: (file_path.name, handle, "audio/wav")},
                timeout=self._timeout_s,
            )
        if response.status_code >= 400:
            # Status only: the body or request could echo secrets.
            raise RuntimeError(f"hosted ASR request failed with status {response.status_code}")
        return cast(Json, response.json())


def require_opt_in(opted_in: bool, provider: str) -> None:
    if not opted_in:
        raise HostedAsrNotEnabledError(
            f"{provider} sends audio to a third party. Enable hosted ASR for this project first."
        )


def require_env(env: Mapping[str, str], name: str) -> str:
    value = env.get(name)
    if not value:
        raise ValueError(f"{name} is not set")
    return value


def dict_list(value: object) -> list[Json]:
    if not isinstance(value, list):
        return []
    items = cast(list[object], value)
    return [cast(Json, item) for item in items if isinstance(item, dict)]


def number(value: object, default: float = 0.0) -> float:
    return float(value) if isinstance(value, int | float) else default


def text(value: object) -> str:
    return value if isinstance(value, str) else ""
