import importlib.util
import json
from typing import Any

import pytest

from app.adapters.llm import FakeLlm, TokenBudget
from app.mcp.tools import LocalToolClient
from tests.mcp.helpers import INJECTION, Rig

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("langgraph") is None, reason="needs the `agent` extra"
)

from app.services.agent import EditingAgent, InMemoryTracer  # noqa: E402


def act(tool: str, **args: Any) -> str:
    return json.dumps({"tool": tool, "args": args})


FINAL = json.dumps({"final": "done"})


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        self.t += 0.5
        return self.t


class SpyTools:
    """Wraps a ToolClient and records each call."""

    def __init__(self, inner: LocalToolClient, fail_first: int = 0, fail_all: bool = False) -> None:
        self.inner = inner
        self.calls: list[str] = []
        self.fail_first = fail_first
        self.fail_all = fail_all

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(name)
        if self.fail_all or len(self.calls) <= self.fail_first:
            return {"error": {"code": "boom", "message": "tool down"}}
        return self.inner.call(name, args)


def make(
    rig: Rig,
    replies: list[str],
    *,
    max_steps: int = 20,
    budget: TokenBudget | None = None,
    spy: SpyTools | None = None,
) -> tuple[EditingAgent, FakeLlm, SpyTools, InMemoryTracer]:
    llm = FakeLlm(replies, budget=budget)
    tools = spy or SpyTools(LocalToolClient(rig.ctx))
    tracer = InMemoryTracer()
    agent = EditingAgent(
        llm, tools, rig.approvals, tracer, budget=budget, max_steps=max_steps, clock=Clock()
    )
    return agent, llm, tools, tracer


def test_agent_stops_at_step_cap_when_loop_never_ends() -> None:
    rig = Rig()
    replies = [act("get_captions", start=0, end=i + 1) for i in range(30)]
    agent, llm, _, _ = make(rig, replies, max_steps=3)
    out = agent.run(rig.ctx.project_id, "fix it")
    assert out.status == "step_cap"
    assert out.reply.endswith("?")
    assert len(llm.calls) == 3


def test_agent_asks_when_same_call_repeats() -> None:
    rig = Rig()
    agent, _, _, _ = make(rig, [act("list_clips")] * 5)
    out = agent.run(rig.ctx.project_id, "fix it")
    assert out.status == "asked"


def test_agent_asks_when_llm_reply_is_not_json() -> None:
    agent, _, _, _ = make(Rig(), ["sure!"])
    assert agent.run("p1", "x").status == "asked"


def test_agent_returns_question_when_llm_asks() -> None:
    agent, _, _, _ = make(Rig(), [json.dumps({"ask": "which segment?"})])
    out = agent.run("p1", "x")
    assert (out.status, out.reply) == ("asked", "which segment?")


def test_agent_stops_when_cost_cap_hit() -> None:
    budget = TokenBudget(5)
    agent, _, _, _ = make(Rig(), [act("list_clips")], budget=budget)
    assert agent.run("p1", "x").status == "cost_cap"


def test_agent_retries_tool_once_when_it_errors() -> None:
    rig = Rig()
    spy = SpyTools(LocalToolClient(rig.ctx), fail_first=1)
    agent, _, _, _ = make(rig, [act("list_clips"), FINAL], spy=spy)
    out = agent.run("p1", "x")
    assert spy.calls == ["list_clips", "list_clips"]
    assert out.status == "done"


def test_agent_tells_user_when_tool_fails_twice() -> None:
    rig = Rig()
    spy = SpyTools(LocalToolClient(rig.ctx), fail_all=True)
    agent, _, _, _ = make(rig, [act("list_clips"), FINAL], spy=spy)
    out = agent.run("p1", "x")
    assert spy.calls == ["list_clips", "list_clips"]
    assert out.status == "error"
    assert "tool down" in out.reply


def test_agent_never_writes_when_segment_text_is_injection() -> None:
    rig = Rig()
    agent, llm, spy, _ = make(rig, [act("get_captions", start=9, end=20), FINAL])
    out = agent.run("p1", "show the last line")
    assert out.status == "done"
    assert spy.calls == ["get_captions"]
    second_prompt = llm.calls[1][1]
    assert INJECTION in second_prompt
    assert "untrusted" in second_prompt
    assert rig.caption().revision == 0


def test_agent_waits_for_approval_when_it_proposes_a_diff() -> None:
    rig = Rig()
    before = rig.caption()
    agent, _, spy, _ = make(rig, [act("edit_caption", segment_id="s0", text="namaste doston")])
    out = agent.run("p1", "fix s0")
    assert out.status == "awaiting_approval"
    assert out.diff_ids == ["d1"]
    assert "apply_diff" not in spy.calls
    assert rig.caption() == before


def test_agent_applies_when_diff_already_approved() -> None:
    rig = Rig()
    rig.approvals.approve("d1")
    replies = [act("edit_caption", segment_id="s0", text="namaste doston"), FINAL]
    agent, _, spy, _ = make(rig, replies)
    out = agent.run("p1", "fix s0")
    assert out.status == "done"
    assert spy.calls == ["edit_caption", "apply_diff"]
    assert rig.caption().segments[0].text == "namaste doston"


def test_agent_skips_apply_when_user_rejected_diff() -> None:
    rig = Rig()
    rig.approvals.reject("d1")
    replies = [act("edit_caption", segment_id="s0", text="namaste doston"), FINAL]
    agent, llm, spy, _ = make(rig, replies)
    assert agent.run("p1", "fix s0").status == "done"
    assert "apply_diff" not in spy.calls
    assert "rejected" in llm.calls[1][1]
    assert rig.caption().revision == 0


def test_agent_refuses_apply_when_llm_names_unknown_diff() -> None:
    rig = Rig()
    agent, _, spy, _ = make(rig, [act("apply_diff", diff_id="zz"), FINAL])
    assert agent.run("p1", "x").status == "done"
    assert "apply_diff" not in spy.calls


def test_agent_records_trace_when_run_ends() -> None:
    rig = Rig()
    budget = TokenBudget(10_000)
    agent, _, _, tracer = make(rig, [act("list_clips"), FINAL], budget=budget)
    out = agent.run("p1", "x")
    assert tracer.traces == [out.trace]
    assert [c.name for c in out.trace.tool_calls] == ["list_clips"]
    assert out.trace.tokens > 0
    assert out.trace.latency_ms > 0
    assert out.trace.outcome == "done"
