from collections.abc import Callable, Mapping
from typing import Any

import pytest

from app.adapters.tracing.base import NoopTracer
from app.adapters.tracing.cost import Prices
from app.adapters.tracing.langfuse import LangfuseTracer, build_tracer
from app.services.agent import AgentTrace, ToolCallRecord

KEYS = {"LANGFUSE_PUBLIC_KEY": "pk-lf-aaaaaaaaaa", "LANGFUSE_SECRET_KEY": "sk-lf-bbbbbbbbbb"}
PRICES = Prices(input_per_mtok=3.0, output_per_mtok=15.0)


class FakeSink:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, dict[str, Any]]] = []
        self.flushed = False

    def emit(self, trace_id: str, name: str, payload: dict[str, Any], *, error: bool) -> None:
        self.sent.append((trace_id, name, payload))

    def flush(self) -> None:
        self.flushed = True


class BrokenSink(FakeSink):
    def emit(self, trace_id: str, name: str, payload: dict[str, Any], *, error: bool) -> None:
        raise ConnectionError("langfuse down")


def _factory(sink: FakeSink) -> Callable[[Mapping[str, str]], FakeSink]:
    def make(env: Mapping[str, str]) -> FakeSink:
        return sink

    return make


def test_build_tracer_when_keys_missing_returns_noop() -> None:
    tracer = build_tracer({}, sink_factory=_factory(FakeSink()))
    assert isinstance(tracer, NoopTracer)
    tracer.event("x", {"a": 1})  # must not raise


def test_build_tracer_when_keys_set_returns_langfuse() -> None:
    tracer = build_tracer(KEYS, trace_id="job1", sink_factory=_factory(FakeSink()))
    assert isinstance(tracer, LangfuseTracer)


def test_build_tracer_when_sdk_missing_names_the_extra() -> None:
    def missing(env: Mapping[str, str]) -> FakeSink:
        raise ModuleNotFoundError("langfuse")

    with pytest.raises(RuntimeError, match="--extra tracing"):
        build_tracer(KEYS, sink_factory=missing)


def test_event_when_sent_goes_to_sink_redacted_with_cost() -> None:
    sink = FakeSink()
    tracer = LangfuseTracer(sink, PRICES, trace_id="job1")
    tracer.event("run", {"tokens": 1000, "api_key": "zzz", "retries": 1})
    trace_id, name, payload = sink.sent[0]
    assert (trace_id, name) == ("job1", "run")
    assert payload["api_key"] == "[REDACTED]"
    assert payload["retries"] == 1
    assert payload["cost_usd"] == pytest.approx(0.015)


def test_record_when_agent_trace_sends_tool_calls_and_tokens() -> None:
    sink = FakeSink()
    tracer = LangfuseTracer(sink, None)
    call = ToolCallRecord(
        name="get_range", args={"token": "secret"}, ok=False, latency_ms=12.0, error_code="stale"
    )
    tracer.record(
        AgentTrace(
            project_id="p1", steps=2, tool_calls=[call], tokens=50, latency_ms=99.0, outcome="done"
        )
    )
    trace_id, name, payload = sink.sent[0]
    assert (trace_id, name) == ("p1", "agent_run")
    assert payload["tool_calls"] == [
        {"name": "get_range", "ok": False, "latency_ms": 12.0, "error_code": "stale"}
    ]
    assert payload["tokens"] == 50
    assert payload["cost_usd"] is None
    assert payload["outcome"] == "done"


def test_tracer_when_sink_raises_does_not_propagate() -> None:
    LangfuseTracer(BrokenSink(), None, trace_id="j").event("x", {})
