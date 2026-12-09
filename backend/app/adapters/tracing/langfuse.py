"""Langfuse tracer. One trace per job (architecture §9).

The SDK is the optional extra `tracing` and is imported only inside the sink factory.
Tracing must never break a job: sink errors are logged and swallowed.
"""

import importlib
import logging
from collections.abc import Callable, Mapping
from typing import Any, Protocol

from app.adapters.tracing.base import NoopTracer
from app.adapters.tracing.cost import Prices, cost_usd
from app.adapters.tracing.redact import redact
from app.services.agent import AgentTrace

log = logging.getLogger("clipforge.tracing")

PUBLIC_KEY = "LANGFUSE_PUBLIC_KEY"
SECRET_KEY = "LANGFUSE_SECRET_KEY"  # noqa: S105  # env var name, not a secret
HOST = "LANGFUSE_HOST"
_FAILED = {"failed", "error"}


class Sink(Protocol):
    def emit(self, trace_id: str, name: str, payload: dict[str, Any], *, error: bool) -> None: ...

    def flush(self) -> None: ...


class LangfuseSink:
    """Thin wrapper over the Langfuse client (SDK v3+ API)."""

    def __init__(self, client: Any) -> None:
        self._client = client

    def emit(self, trace_id: str, name: str, payload: dict[str, Any], *, error: bool) -> None:
        self._client.create_event(
            trace_context={"trace_id": self._client.create_trace_id(seed=trace_id)},
            name=name,
            metadata=payload,
            level="ERROR" if error else "DEFAULT",
        )

    def flush(self) -> None:
        self._client.flush()


def sdk_sink(env: Mapping[str, str]) -> Sink:
    try:
        module = importlib.import_module("langfuse")
    except ImportError as exc:
        raise RuntimeError("langfuse missing: run `uv sync --extra tracing`") from exc
    kwargs = {"public_key": env[PUBLIC_KEY], "secret_key": env[SECRET_KEY]}
    if host := env.get(HOST):
        kwargs["host"] = host
    return LangfuseSink(module.Langfuse(**kwargs))


class LangfuseTracer:
    """Implements both Tracer Protocols: quality loop `event` and agent `record`."""

    def __init__(self, sink: Sink, prices: Prices | None, trace_id: str = "clipforge") -> None:
        self._sink = sink
        self._prices = prices
        self._trace_id = trace_id

    def event(self, name: str, attrs: Mapping[str, object]) -> None:
        payload = _dict(redact(dict(attrs)))
        tokens = attrs.get("tokens")
        if isinstance(tokens, int):
            payload["cost_usd"] = cost_usd(total=tokens, prices=self._prices)
        failed = attrs.get("status") in _FAILED
        self._send(self._trace_id, name, payload, error=failed)

    def record(self, trace: AgentTrace) -> None:
        calls = [  # args are left out: they can hold transcript text
            {"name": c.name, "ok": c.ok, "latency_ms": c.latency_ms, "error_code": c.error_code}
            for c in trace.tool_calls
        ]
        payload: dict[str, Any] = {
            "steps": trace.steps,
            "tool_calls": calls,
            "tokens": trace.tokens,
            "latency_ms": trace.latency_ms,
            "outcome": trace.outcome,
            "cost_usd": cost_usd(total=trace.tokens, prices=self._prices),
        }
        self._send(trace.project_id, "agent_run", payload, error=trace.outcome == "error")

    def flush(self) -> None:
        try:
            self._sink.flush()
        except Exception:  # noqa: BLE001  # tracing never breaks a job
            log.warning("trace flush failed")

    def _send(self, trace_id: str, name: str, payload: dict[str, Any], *, error: bool) -> None:
        try:
            self._sink.emit(trace_id, name, _dict(redact(payload)), error=error)
        except Exception:  # noqa: BLE001  # tracing never breaks a job
            log.warning("trace send failed", extra={"event": name})


def _dict(value: object) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}  # pyright: ignore[reportUnknownArgumentType]


def build_tracer(
    env: Mapping[str, str],
    prices: Prices | None = None,
    trace_id: str = "clipforge",
    sink_factory: Callable[[Mapping[str, str]], Sink] = sdk_sink,
) -> LangfuseTracer | NoopTracer:
    """Langfuse tracer when both keys are set, else a no-op tracer."""
    if not (env.get(PUBLIC_KEY) and env.get(SECRET_KEY)):
        return NoopTracer()
    try:
        sink = sink_factory(env)
    except ImportError as exc:
        raise RuntimeError("langfuse missing: run `uv sync --extra tracing`") from exc
    return LangfuseTracer(sink, prices, trace_id)
