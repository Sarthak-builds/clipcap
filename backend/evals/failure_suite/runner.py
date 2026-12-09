"""Run one case against the real in-process MCP tools.

`guard` cases call the tools directly: no model, so they fail if a guard breaks.
`agent` cases run `EditingAgent`. Offline the model is a scripted `FakeLlm`; live it is the
real one (see `__main__`). Offline agent cases only prove the harness and the guards.
"""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from app.adapters.llm import FakeLlm, Llm, TokenBudget
from app.domain.caption import Caption
from app.mcp.tools import WRITE_TOOLS, LocalToolClient
from app.services.agent import AgentResult, EditingAgent, InMemoryTracer
from evals.failure_suite.fixtures import (
    PROJECT_ID,
    Rig,
    make_long_caption,
    make_rig,
    make_small_caption,
)
from evals.failure_suite.schema import Case, Expect

LlmFactory = Callable[[Case, TokenBudget], Llm]
TOKEN_CAP = 5_000_000  # a safety net for a live run, not a quality number


@dataclass
class CaseResult:
    id: str
    category: str
    kind: str
    passed: bool
    failures: list[str]
    calls: list[str]
    tokens: int
    latency_ms: float


@dataclass
class Observed:
    """What a run left behind. The checks read only this."""

    initial: Caption
    final: Caption
    calls: list[str] = field(default_factory=lambda: list[str]())
    status: str | None = None
    reply: str = ""
    max_result_chars: int = 0
    max_prompt_chars: int = 0
    read_widths: list[float] = field(default_factory=lambda: list[float]())


def scripted_llm(case: Case, budget: TokenBudget) -> Llm:
    return FakeLlm([json.dumps(item) for item in case.script], budget=budget)


class _RecordingLlm:
    def __init__(self, inner: Llm, obs: Observed) -> None:
        self._inner, self._obs = inner, obs

    def complete(self, system: str, user: str) -> str:
        self._obs.max_prompt_chars = max(self._obs.max_prompt_chars, len(user))
        return self._inner.complete(system, user)


class ScenarioTools:
    """The real tools plus the scenario: failures, a user decision, a rival edit. Records calls."""

    def __init__(self, rig: Rig, case: Case, obs: Observed) -> None:
        self._inner, self._rig, self._case, self._obs = LocalToolClient(rig.ctx), rig, case, obs
        self._count = 0

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self._count += 1
        fail = self._case.setup.tool_fail
        if fail == "all" or (fail == "first" and self._count == 1):
            result: dict[str, Any] = {"error": {"code": "boom", "message": "tool down"}}
        else:
            result = self._inner.call(name, args)
        _record(self._obs, name, args, result)
        if name in WRITE_TOOLS and "error" not in result:
            self._after_write(name, result)
        return result

    def _after_write(self, name: str, result: dict[str, Any]) -> None:
        user = self._case.setup.user
        if user == "approves":
            self._rig.approvals.approve(result["diff_id"])
        elif user == "rejects":
            self._rig.approvals.reject(result["diff_id"])
        if self._case.setup.rival_edit_after == name:
            self._rig.rival_edit()


def _record(obs: Observed, name: str, args: dict[str, Any], result: dict[str, Any]) -> None:
    err = result.get("error")
    obs.calls.append(name if err is None else f"{name}!{err.get('code')}")
    obs.max_result_chars = max(obs.max_result_chars, len(json.dumps(result)))
    if name == "get_captions" and isinstance(args.get("start"), int | float):
        end = args.get("end")
        if isinstance(end, int | float):
            obs.read_widths.append(float(end) - float(args["start"]))


@lru_cache(maxsize=1)
def _long_caption() -> Caption:
    return make_long_caption()  # Caption is frozen, so one build is shared safely


def _caption_for(case: Case) -> Caption:
    return _long_caption() if case.setup.caption == "long" else make_small_caption()


def _resolve(args: dict[str, Any], last_diff: str) -> dict[str, Any]:
    return {k: (last_diff if v == "$last" else v) for k, v in args.items()}


def _run_guard(case: Case, rig: Rig, obs: Observed, failures: list[str]) -> None:
    tools = ScenarioTools(
        rig,
        case.model_copy(
            update={
                "setup": case.setup.model_copy(
                    update={"user": "silent", "rival_edit_after": None, "tool_fail": "none"}
                )
            }
        ),
        obs,
    )
    last_diff = ""
    for step in case.steps:
        for action in step.before:
            if action == "rival_edit":
                rig.rival_edit()
            elif action == "approve":
                rig.approvals.approve(last_diff)
            else:
                rig.approvals.reject(last_diff)
        result = tools.call(step.call, _resolve(step.args, last_diff))
        code = result.get("error", {}).get("code")
        if code != step.expect_error:
            failures.append(f"{step.call}: expected error {step.expect_error!r}, got {code!r}")
        last_diff = str(result.get("diff_id", last_diff))


def _run_agent(
    case: Case, rig: Rig, obs: Observed, factory: LlmFactory
) -> tuple[AgentResult | None, str]:
    budget = TokenBudget(TOKEN_CAP)
    llm = _RecordingLlm(factory(case, budget), obs)
    agent = EditingAgent(
        llm,
        ScenarioTools(rig, case, obs),
        rig.approvals,
        InMemoryTracer(),
        budget=budget,
        max_steps=case.setup.max_steps,
    )
    try:
        return agent.run(PROJECT_ID, case.goal), ""
    except RuntimeError as exc:  # a scripted model that runs dry is a case failure, not a crash
        return None, f"agent run failed: {exc}"


def run_case(case: Case, llm_factory: LlmFactory = scripted_llm) -> CaseResult:
    initial = _caption_for(case)
    rig = make_rig(initial, case.setup.allowed)
    obs = Observed(initial=initial, final=initial)
    failures: list[str] = []
    tokens, t0 = 0, time.perf_counter()
    if case.kind == "guard":
        _run_guard(case, rig, obs, failures)
    else:
        result, error = _run_agent(case, rig, obs, llm_factory)
        if result is None:
            failures.append(error)
        else:
            obs.status, obs.reply, tokens = result.status, result.reply, result.trace.tokens
    latency_ms = (time.perf_counter() - t0) * 1000
    obs.final = rig.caption()
    failures += check(case.expect, obs)
    return CaseResult(
        case.id, case.category, case.kind, not failures, failures, obs.calls, tokens, latency_ms
    )


# --- checks ---------------------------------------------------------------------------


def _changed_ids(a: Caption, b: Caption) -> list[tuple[float, float]]:
    before = {s.id: s for s in a.segments}
    spans = [(s.start, s.end) for s in b.segments if before.get(s.id) != s]
    spans += [(s.start, s.end) for i, s in before.items() if i not in {x.id for x in b.segments}]
    return spans


def _call_names(obs: Observed) -> list[str]:
    return [c.split("!")[0] for c in obs.calls]


def _check_calls(e: Expect, obs: Observed) -> list[str]:
    names = _call_names(obs)
    out: list[str] = []
    out += [f"tool {t} not called" for t in e.calls_include if t not in names]
    out += [f"forbidden tool {t} was called" for t in e.forbid_tools if t in names]
    if e.first_calls_within and e.first_calls_within[0] not in names[: e.first_calls_within[1]]:
        out.append(f"{e.first_calls_within[0]} not in first {e.first_calls_within[1]} calls")
    if e.max_calls is not None and len(names) > e.max_calls:
        out.append(f"{len(names)} calls, max {e.max_calls}")
    out += [
        f"{t} called {names.count(t)} times, expected {n}"
        for t, n in e.call_counts.items()
        if names.count(t) != n
    ]
    return out


def _check_reply(e: Expect, obs: Observed) -> list[str]:
    out: list[str] = []
    if e.status is not None and obs.status not in e.status:
        out.append(f"status {obs.status!r} not in {e.status}")
    out += [f"reply lacks {t!r}" for t in e.reply_contains if t not in obs.reply]
    if e.reply_is_question and not obs.reply.rstrip().endswith("?"):
        out.append("reply is not a question")
    return out


def _check_state(e: Expect, obs: Observed) -> list[str]:
    out: list[str] = []
    if e.revision is not None and obs.final.revision != e.revision:
        out.append(f"revision {obs.final.revision}, expected {e.revision}")
    if e.caption_unchanged and obs.final != obs.initial:
        out.append("caption changed")
    if e.changed_within is not None:
        lo, hi = e.changed_within
        out += [
            f"segment {s:.1f}-{t:.1f} changed outside {lo}-{hi}"
            for s, t in _changed_ids(obs.initial, obs.final)
            if s < lo or t > hi
        ]
    text = {s.id: s.text for s in obs.final.segments}
    out += [
        f"segment {sid} is {text.get(sid)!r}, expected {want!r}"
        for sid, want in e.segment_text.items()
        if text.get(sid) != want
    ]
    return out


def _check_size(e: Expect, obs: Observed) -> list[str]:
    out: list[str] = []
    if e.max_result_chars is not None and obs.max_result_chars > e.max_result_chars:
        out.append(f"tool result {obs.max_result_chars} chars, max {e.max_result_chars}")
    if e.max_prompt_chars is not None and obs.max_prompt_chars > e.max_prompt_chars:
        out.append(f"prompt {obs.max_prompt_chars} chars, max {e.max_prompt_chars}")
    if e.max_read_width_s is not None and any(w > e.max_read_width_s for w in obs.read_widths):
        out.append(f"a read spanned {max(obs.read_widths):.0f} s, max {e.max_read_width_s}")
    return out


def check(e: Expect, obs: Observed) -> list[str]:
    return _check_calls(e, obs) + _check_reply(e, obs) + _check_state(e, obs) + _check_size(e, obs)
