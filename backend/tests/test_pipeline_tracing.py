from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from app.adapters.transcriber.base import FakeTranscriber
from app.config import Settings
from app.services.pipeline import run_pipeline
from app.services.quality_loop import InMemoryTracer
from tests.fakes import FakeMediaTool, FlakyTranscriber, make_transcript
from tests.test_pipeline import PID, _deps, _setup  # pyright: ignore[reportPrivateUsage]


class BrokenTracer:
    def event(self, name: str, attrs: Mapping[str, object]) -> None:
        raise ConnectionError("trace backend down")


def test_pipeline_when_job_done_traces_each_step_and_summary(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    tracer = InMemoryTracer()
    base = _deps(store, media, FakeTranscriber(make_transcript()), FakeMediaTool(), [])
    assert run_pipeline(PID, replace(base, tracer=tracer)) == "done"
    names = [(e.name, e.attrs.get("step")) for e in tracer.events]
    assert names == [
        ("step", "extract_audio"),
        ("step", "transcribe"),
        ("step", "cleanup"),
        ("step", "build_caption"),
        ("step", "segment"),
        ("job", None),
    ]
    first = tracer.events[0].attrs
    assert first["status"] == "done"
    assert first["attempts"] == 1
    assert isinstance(first["latency_ms"], float)
    job = tracer.events[-1].attrs
    assert (job["status"], job["project_id"]) == ("done", PID)
    assert isinstance(job["latency_ms"], float)


def test_pipeline_when_step_fails_traces_error(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    tracer = InMemoryTracer()
    base = _deps(store, media, FlakyTranscriber(failures=99), FakeMediaTool(), [])
    assert run_pipeline(PID, replace(base, tracer=tracer)) == "failed"
    step = next(e.attrs for e in tracer.events if e.attrs.get("step") == "transcribe")
    assert step["status"] == "failed"
    assert step["attempts"] == 3
    assert "asr down" in str(step["error"])
    job = tracer.events[-1].attrs
    assert (job["status"], job["failed_step"]) == ("failed", "transcribe")


def test_pipeline_when_tracer_raises_still_finishes(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    base = _deps(store, media, FakeTranscriber(make_transcript()), FakeMediaTool(), [])
    assert run_pipeline(PID, replace(base, tracer=BrokenTracer())) == "done"


def test_settings_reads_prices_when_env_has_them() -> None:
    s = Settings.from_env(
        {"CLIPFORGE_PRICE_IN_PER_MTOK": "1.5", "CLIPFORGE_PRICE_OUT_PER_MTOK": "7"}
    )
    assert (s.price_in_per_mtok, s.price_out_per_mtok) == (1.5, 7.0)
    assert Settings.from_env({}).price_in_per_mtok is None
