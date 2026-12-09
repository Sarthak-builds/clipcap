"""Quality loop (FR-12, architecture §7.4): transcribe → score → retry → clean → verify → flag.

Node logic is plain functions on a frozen `LoopState`, so it is tested without LangGraph.
Two engines run the same nodes: a plain loop (default) and a LangGraph graph (optional
extra `agent`, imported lazily). Hard limits: retries per segment, total steps, token cap.
Every run reports each step to a `Tracer` (Langfuse arrives in phase 09).
"""

import importlib
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.llm.base import CostCapExceededError, Llm, TokenBudget
from app.adapters.transcriber.base import Transcriber
from app.domain.caption import Caption, GlossaryEntry, Script, Segment, Video, Word, from_transcript
from app.domain.confidence import DEFAULT_THRESHOLD, is_low, mark_low_confidence
from app.domain.transcript import Lang, Transcript
from app.domain.verifier import verify
from app.services.cleanup import cleanup_segment_counted

log = logging.getLogger(__name__)

END = "end"
Halt = Literal["step_limit", "cost_cap"]
_EPS = 1e-6
_TAIL_STEPS = 3  # clean, verify, flag must still fit after a retry round (retry + score)


class Tracer(Protocol):
    def event(self, name: str, attrs: Mapping[str, object]) -> None: ...


@dataclass(frozen=True)
class TraceEvent:
    name: str
    attrs: Mapping[str, object]


class InMemoryTracer:
    """Keeps events in a list. For tests; Langfuse replaces it in phase 09."""

    def __init__(self) -> None:
        self.events: list[TraceEvent] = []

    def event(self, name: str, attrs: Mapping[str, object]) -> None:
        self.events.append(TraceEvent(name, dict(attrs)))


class LoopConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    threshold: float = DEFAULT_THRESHOLD
    max_attempts: int = Field(default=2, ge=0)
    max_steps: int = Field(default=20, ge=2)


@dataclass(frozen=True)
class RetryPlan:
    """Another Transcriber and/or a language hint for one retry attempt."""

    transcriber: Transcriber
    language: Lang


@dataclass(frozen=True)
class LoopDeps:
    primary: Transcriber
    retries: list[RetryPlan]
    llm: Llm
    budget: TokenBudget
    tracer: Tracer
    wav: Path
    language: Lang
    project_id: str
    video: Video
    script: Script
    glossary: list[GlossaryEntry] = field(default_factory=lambda: list[GlossaryEntry]())
    cfg: LoopConfig = field(default_factory=LoopConfig)


class LoopState(BaseModel):
    model_config = ConfigDict(frozen=True)

    caption: Caption | None = None
    pre_clean: list[Segment] = Field(default_factory=lambda: list[Segment]())
    attempts: dict[str, int] = Field(default_factory=lambda: dict[str, int]())
    stages: tuple[str, ...] = ()
    steps: int = 0
    retries: int = 0
    tokens: int = 0
    cleanup_rejects: int = 0
    verify_rejects: int = 0
    halted: Halt | None = None


@dataclass(frozen=True)
class LoopResult:
    caption: Caption
    steps: int
    retries: int
    tokens: int
    halted: Halt | None


def _caption(state: LoopState) -> Caption:
    if state.caption is None:
        raise RuntimeError("quality loop: no caption yet")
    return state.caption


def _with_segments(caption: Caption, segments: list[Segment]) -> Caption:
    # Re-validate: `model_copy` skips the id-uniqueness and ordering checks.
    return Caption.model_validate(caption.model_copy(update={"segments": segments}).model_dump())


def _mean_conf(words: list[Word]) -> float:
    return sum(w.conf for w in words) / len(words)


def pending_retries(state: LoopState, deps: LoopDeps) -> list[Segment]:
    """Low-confidence segments that still have an attempt and a retry plan left."""
    limit = min(deps.cfg.max_attempts, len(deps.retries))
    return [
        s
        for s in _caption(state).segments
        if s.status == "ok"
        and is_low(s, deps.cfg.threshold)
        and state.attempts.get(s.id, 0) < limit
    ]


def node_transcribe(state: LoopState, deps: LoopDeps) -> LoopState:
    transcript = deps.primary.transcribe(deps.wav, deps.language)
    caption = from_transcript(transcript, deps.project_id, deps.video, deps.script)
    return state.model_copy(update={"caption": caption})


def node_score(state: LoopState, deps: LoopDeps) -> LoopState:
    """Recompute each segment confidence from its words (they change after a retry)."""
    caption = _caption(state)
    segs = [
        s.model_copy(update={"confidence": _mean_conf(s.words)}) if s.words else s
        for s in caption.segments
    ]
    return state.model_copy(update={"caption": _with_segments(caption, segs)})


def _better(seg: Segment, transcript: Transcript, attempt: int) -> Segment:
    """Replace `seg` words by the retry words in its time window, only if confidence rises."""
    alt = [
        w
        for ts in transcript.segments
        for w in ts.words
        if w.start >= seg.start - _EPS and w.end <= seg.end + _EPS
    ]
    if not alt:
        return seg
    words = [
        Word(
            id=f"{seg.id}_a{attempt}_{i}",
            text=w.text,
            start=w.start,
            end=w.end,
            conf=w.conf,
            lang=w.lang,
        )
        for i, w in enumerate(alt)
    ]
    conf = _mean_conf(words)
    if conf <= seg.confidence:
        return seg
    try:
        return Segment(
            id=seg.id, start=seg.start, end=seg.end, confidence=conf,
            status=seg.status, style_id=seg.style_id, words=words,
        )  # fmt: skip
    except ValueError:  # retry words overlap: keep the original
        return seg


def node_retry(state: LoopState, deps: LoopDeps) -> LoopState:
    caption = _caption(state)
    todo = {s.id: s for s in pending_retries(state, deps)}
    transcripts: dict[int, Transcript] = {}
    attempts = dict(state.attempts)
    segs: list[Segment] = []
    for seg in caption.segments:
        if seg.id not in todo:
            segs.append(seg)
            continue
        k = attempts.get(seg.id, 0)
        if k not in transcripts:
            plan = deps.retries[k]
            transcripts[k] = plan.transcriber.transcribe(deps.wav, plan.language)
        attempts[seg.id] = k + 1
        segs.append(_better(seg, transcripts[k], k))
    return state.model_copy(
        update={
            "caption": _with_segments(caption, segs),
            "attempts": attempts,
            "retries": state.retries + len(todo),
        }
    )


def node_clean(state: LoopState, deps: LoopDeps) -> LoopState:
    caption = _caption(state)
    done: list[Segment] = []
    rejects = 0
    halted: Halt | None = None
    for seg in caption.segments:
        if halted:
            done.append(seg.model_copy(update={"status": "fallback"}))
            continue
        try:
            out, rej = cleanup_segment_counted(seg, deps.script, deps.glossary, deps.llm)
        except CostCapExceededError:
            halted = "cost_cap"
            out, rej = seg.model_copy(update={"status": "fallback"}), 0
        done.append(out)
        rejects += rej
    return state.model_copy(
        update={
            "caption": _with_segments(caption, done),
            "pre_clean": list(caption.segments),
            "cleanup_rejects": rejects,
            "halted": halted or state.halted,
        }
    )


def node_verify(state: LoopState, deps: LoopDeps) -> LoopState:
    """Second gate after clean: any segment that breaks ADR 0003 goes back to raw text."""
    caption = _caption(state)
    segs: list[Segment] = []
    rejects = 0
    for raw, new in zip(state.pre_clean, caption.segments, strict=True):
        if new.status != "fallback" and not verify(raw, new, deps.glossary).ok:
            segs.append(raw.model_copy(update={"status": "fallback"}))
            rejects += 1
        else:
            segs.append(new)
    return state.model_copy(
        update={"caption": _with_segments(caption, segs), "verify_rejects": rejects}
    )


def node_flag(state: LoopState, deps: LoopDeps) -> LoopState:
    caption = _caption(state)
    segs = mark_low_confidence(caption.segments, deps.cfg.threshold)
    skipped = "verify" not in state.stages and state.halted is None
    return state.model_copy(
        update={
            "caption": _with_segments(caption, segs),
            "halted": "step_limit" if skipped else state.halted,
        }
    )


Node = Callable[[LoopState, LoopDeps], LoopState]
NODES: dict[str, Node] = {
    "transcribe": node_transcribe,
    "score": node_score,
    "retry": node_retry,
    "clean": node_clean,
    "verify": node_verify,
    "flag": node_flag,
}
_EDGES = {"transcribe": "score", "retry": "score", "clean": "verify", "verify": "flag"}


def route_after(name: str, state: LoopState, deps: LoopDeps) -> str:
    """Next node. Retry needs room for the retry round and the tail; the last step is `flag`."""
    if name == "flag":
        return END
    if name == "score":
        room = state.steps + 2 + _TAIL_STEPS <= deps.cfg.max_steps
        nxt = "retry" if room and pending_retries(state, deps) else "clean"
    else:
        nxt = _EDGES[name]
    if nxt != "flag" and state.steps >= deps.cfg.max_steps - 1:
        return "flag"
    return nxt


def run_node(name: str, state: LoopState, deps: LoopDeps) -> LoopState:
    out = NODES[name](state, deps)
    out = out.model_copy(
        update={
            "steps": state.steps + 1,
            "stages": (*state.stages, name),
            "tokens": deps.budget.used,
        }
    )
    deps.tracer.event(
        name,
        {"step": out.steps, "retries": out.retries, "tokens": out.tokens, "halted": out.halted},
    )
    return out


def _finish(state: LoopState, deps: LoopDeps) -> LoopResult:
    flagged = sum(s.status == "flagged" for s in _caption(state).segments)
    summary: dict[str, object] = {
        "steps": state.steps,
        "retries": state.retries,
        "tokens": state.tokens,
        "halted": state.halted,
        "flagged": flagged,
        "cleanup_rejects": state.cleanup_rejects,
        "verify_rejects": state.verify_rejects,
    }
    deps.tracer.event("run", summary)
    log.info("quality_loop_done", extra=summary)
    return LoopResult(_caption(state), state.steps, state.retries, state.tokens, state.halted)


def _run_plain(deps: LoopDeps) -> LoopState:
    state, name = LoopState(), "transcribe"
    while name != END:
        state = run_node(name, state, deps)
        name = route_after(name, state, deps)
    return state


class _Box(TypedDict):
    state: LoopState


class _Compiled(Protocol):
    def invoke(self, state: _Box, config: Mapping[str, object]) -> _Box: ...


def _lg_node(name: str, deps: LoopDeps, box: _Box) -> _Box:
    return {"state": run_node(name, box["state"], deps)}


def _lg_route(name: str, deps: LoopDeps, box: _Box) -> str:
    return route_after(name, box["state"], deps)


def _build_langgraph(deps: LoopDeps) -> _Compiled:
    try:
        graph_mod = importlib.import_module("langgraph.graph")
    except ImportError as exc:
        raise RuntimeError("langgraph missing: run `uv sync --extra agent`") from exc
    graph: Any = graph_mod.StateGraph(_Box)
    paths: dict[str, Any] = {n: n for n in NODES} | {END: graph_mod.END}
    for name in NODES:
        graph.add_node(name, partial(_lg_node, name, deps))
        graph.add_conditional_edges(name, partial(_lg_route, name, deps), paths)
    graph.set_entry_point("transcribe")
    return graph.compile()


def _run_langgraph(deps: LoopDeps) -> LoopState:
    compiled = _build_langgraph(deps)
    out = compiled.invoke({"state": LoopState()}, {"recursion_limit": deps.cfg.max_steps + 5})
    return out["state"]


def run_quality_loop(deps: LoopDeps, engine: Literal["plain", "langgraph"] = "plain") -> LoopResult:
    state = _run_langgraph(deps) if engine == "langgraph" else _run_plain(deps)
    return _finish(state, deps)
