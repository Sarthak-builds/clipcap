import json
import logging
from pathlib import Path

import pytest

from app.adapters.llm import FakeLlm, TokenBudget
from app.domain.caption import Caption, Segment, Video, Word
from app.domain.transcript import Lang, Transcript, TranscriptSegment, TranscriptWord
from app.services.quality_loop import (
    InMemoryTracer,
    LoopConfig,
    LoopDeps,
    LoopState,
    RetryPlan,
    node_verify,
    run_quality_loop,
)


def transcript(confs: list[float], tag: str = "a") -> Transcript:
    segs: list[TranscriptSegment] = []
    for i, c in enumerate(confs):
        t0 = i * 2.0
        words = [
            TranscriptWord(text=f"{tag}{i}x", start=t0, end=t0 + 0.9, conf=c),
            TranscriptWord(text=f"{tag}{i}y", start=t0 + 1.0, end=t0 + 1.9, conf=c),
        ]
        segs.append(TranscriptSegment(start=t0, end=t0 + 1.9, words=words))
    return Transcript(language="hi", segments=segs)


class SeqTranscriber:
    def __init__(self, result: Transcript) -> None:
        self.result = result
        self.calls: list[Lang] = []

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        self.calls.append(language)
        return self.result


def llm_for(n: int, budget: TokenBudget | None = None) -> FakeLlm:
    return FakeLlm([json.dumps(["ok1", "ok2"])] * n, budget)


def deps(
    primary: list[float],
    plans: list[SeqTranscriber] | None = None,
    llm: FakeLlm | None = None,
    budget: TokenBudget | None = None,
    cfg: LoopConfig | None = None,
    tracer: InMemoryTracer | None = None,
) -> LoopDeps:
    return LoopDeps(
        primary=SeqTranscriber(transcript(primary)),
        retries=[RetryPlan(p, "en") for p in plans or []],
        llm=llm or llm_for(len(primary) * 3),
        budget=budget or TokenBudget(10_000),
        tracer=tracer or InMemoryTracer(),
        wav=Path("a.wav"),
        language="hi",
        project_id="p",
        video=Video(path="v.mp4", duration_s=30),
        script="romanized",
        glossary=[],
        cfg=cfg or LoopConfig(),
    )


def test_loop_when_segment_low_conf_retries_with_next_plan() -> None:
    plan = SeqTranscriber(transcript([0.8, 0.9], "r"))
    res = run_quality_loop(deps([0.3, 0.9], [plan]))
    assert plan.calls == ["en"]
    assert res.retries == 1
    assert res.caption.segments[0].confidence == pytest.approx(0.8)
    assert res.caption.segments[0].status == "ok"
    ids = [w.id for s in res.caption.segments for w in s.words]
    assert len(ids) == len(set(ids))


def test_loop_when_retry_not_better_keeps_original_words() -> None:
    plan = SeqTranscriber(transcript([0.2], "r"))
    d = deps([0.3], [plan], llm=FakeLlm([json.dumps(["a0x", "a0y"])] * 3))
    res = run_quality_loop(d)
    assert [w.text for w in res.caption.segments[0].words] == ["a0x", "a0y"]
    assert res.caption.segments[0].status == "flagged"


def test_loop_when_retries_used_up_flags_segment() -> None:
    plans = [SeqTranscriber(transcript([c])) for c in (0.35, 0.4, 0.45)]
    res = run_quality_loop(deps([0.3], plans))
    assert [len(p.calls) for p in plans] == [1, 1, 0]  # max 2 attempts
    assert res.retries == 2
    assert res.caption.segments[0].status == "flagged"


def test_loop_when_no_retry_plans_flags_without_retry() -> None:
    res = run_quality_loop(deps([0.3, 0.9]))
    assert res.retries == 0
    assert [s.status for s in res.caption.segments] == ["flagged", "ok"]


def test_loop_when_step_limit_hit_goes_to_flag() -> None:
    tracer = InMemoryTracer()
    plan = SeqTranscriber(transcript([0.9]))
    d = deps([0.3], [plan], cfg=LoopConfig(max_steps=4), tracer=tracer)
    res = run_quality_loop(d)
    assert res.steps <= 4
    assert res.halted == "step_limit"
    assert [e.name for e in tracer.events if e.name != "run"][-1] == "flag"
    assert res.caption.segments[0].status == "flagged"


def test_loop_when_cost_cap_hit_keeps_raw_text() -> None:
    budget = TokenBudget(1)
    res = run_quality_loop(deps([0.9, 0.9], llm=llm_for(2, budget), budget=budget))
    assert res.halted == "cost_cap"
    assert [s.status for s in res.caption.segments] == ["fallback", "fallback"]
    assert [w.text for w in res.caption.segments[0].words] == ["a0x", "a0y"]


def test_loop_when_run_ends_stores_trace_with_retry_count_and_cost(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tracer = InMemoryTracer()
    budget = TokenBudget(10_000)
    plan = SeqTranscriber(transcript([0.8]))
    with caplog.at_level(logging.INFO):
        res = run_quality_loop(
            deps([0.3], [plan], llm=llm_for(1, budget), budget=budget, tracer=tracer)
        )
    names = [e.name for e in tracer.events]
    assert names == ["transcribe", "score", "retry", "score", "clean", "verify", "flag", "run"]
    summary = tracer.events[-1].attrs
    assert summary["retries"] == 1
    assert summary["tokens"] == budget.used > 0
    assert res.tokens == budget.used
    rec = [r for r in caplog.records if r.getMessage() == "quality_loop_done"]
    assert rec
    assert vars(rec[0])["retries"] == 1
    assert vars(rec[0])["tokens"] == budget.used


def test_node_verify_when_cleaned_segment_moves_timing_restores_raw() -> None:
    raw = Segment(
        id="s0",
        start=0,
        end=2,
        words=[Word(id="w0", text="a", start=0, end=1), Word(id="w1", text="b", start=1, end=2)],
    )
    moved = raw.model_copy(
        update={"words": [raw.words[0], raw.words[1].model_copy(update={"end": 1.9})]}
    )
    caption = Caption(
        project_id="p",
        video=Video(path="v", duration_s=3),
        language="hi",
        script="romanized",
        segments=[moved],
    )
    state = LoopState(caption=caption, pre_clean=[raw])
    out = node_verify(state, deps([0.9]))
    assert out.caption is not None
    assert out.caption.segments[0].status == "fallback"
    assert out.caption.segments[0].words[1].end == 2
    assert out.verify_rejects == 1


def test_langgraph_engine_when_installed_matches_plain_engine() -> None:
    pytest.importorskip("langgraph")
    plan_a, plan_b = (
        SeqTranscriber(transcript([0.8, 0.9], "r")),
        SeqTranscriber(transcript([0.8, 0.9], "r")),
    )
    plain = run_quality_loop(deps([0.3, 0.9], [plan_a]), engine="plain")
    graph = run_quality_loop(deps([0.3, 0.9], [plan_b]), engine="langgraph")
    assert graph.caption == plain.caption
    assert (graph.retries, graph.steps) == (plain.retries, plain.steps)
