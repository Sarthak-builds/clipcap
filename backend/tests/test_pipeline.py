import io
from pathlib import Path

from app.adapters.transcriber.base import FakeTranscriber, Transcriber
from app.adapters.transcriber.groq import GroqTranscriber
from app.domain.transcript import Transcript
from app.services.pipeline import PipelineDeps, run_pipeline
from app.store.base import ProjectRecord, Store
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore
from tests.fakes import FakeMediaTool, FlakyTranscriber, make_transcript

PID = "b" * 32


class UpperCleaner:
    def clean(self, transcript: Transcript) -> Transcript:
        data = transcript.model_dump()
        for seg in data["segments"]:
            for w in seg["words"]:
                w["text"] = w["text"].upper()
        return Transcript.model_validate(data)


def _setup(tmp_path: Path) -> tuple[Store, LocalMediaStore]:
    store = InMemoryStore()
    media = LocalMediaStore(tmp_path)
    store.create_project(ProjectRecord(id=PID, filename="a.mp4", created_at=1.0))
    media.save_upload(PID, ".mp4", io.BytesIO(b"\x00\x00\x00\x18ftypmp42"), 1000)
    return store, media


def _deps(
    store: Store,
    media: LocalMediaStore,
    transcriber: Transcriber,
    tool: FakeMediaTool,
    sleeps: list[float],
    cleaner: UpperCleaner | None = None,
    max_attempts: int = 3,
) -> PipelineDeps:
    return PipelineDeps(
        store=store,
        media=media,
        media_tool=tool,
        transcriber=transcriber,
        cleaner=cleaner,
        max_attempts=max_attempts,
        backoff_base_s=1.0,
        sleep=sleeps.append,
    )


def test_pipeline_runs_steps_in_order_when_new(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    deps = _deps(store, media, FakeTranscriber(make_transcript()), FakeMediaTool(), [])
    assert run_pipeline(PID, deps) == "done"
    steps = ["extract_audio", "transcribe", "cleanup", "build_caption", "segment"]
    states = [store.get_step(PID, s) for s in steps]
    assert all(s is not None and s.status == "done" for s in states)
    caption = store.get_caption(PID)
    assert caption is not None
    assert caption.segments[0].text == "namaste dosto"
    assert caption.revision == 0
    project = store.get_project(PID)
    assert project is not None
    assert project.status == "done"


def test_pipeline_applies_cleanup_when_cleaner_given(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    deps = _deps(
        store, media, FakeTranscriber(make_transcript()), FakeMediaTool(), [], UpperCleaner()
    )
    run_pipeline(PID, deps)
    caption = store.get_caption(PID)
    assert caption is not None
    assert caption.segments[0].text == "NAMASTE DOSTO"


def test_pipeline_skips_done_steps_when_resumed(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    tool = FakeMediaTool()
    broken = FlakyTranscriber(failures=99)
    assert run_pipeline(PID, _deps(store, media, broken, tool, [], max_attempts=1)) == "failed"
    working = FlakyTranscriber(failures=0)
    assert run_pipeline(PID, _deps(store, media, working, tool, [])) == "done"
    assert tool.extract_calls == 1
    assert broken.calls == 1
    assert working.calls == 1


def test_pipeline_does_not_rerun_anything_when_already_done(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    tool = FakeMediaTool()
    transcriber = FlakyTranscriber(failures=0)
    run_pipeline(PID, _deps(store, media, transcriber, tool, []))
    run_pipeline(PID, _deps(store, media, transcriber, tool, []))
    assert (tool.extract_calls, transcriber.calls) == (1, 1)


def test_pipeline_retries_with_backoff_when_step_fails(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    sleeps: list[float] = []
    deps = _deps(store, media, FlakyTranscriber(failures=2), FakeMediaTool(), sleeps)
    assert run_pipeline(PID, deps) == "done"
    assert sleeps == [1.0, 2.0]
    state = store.get_step(PID, "transcribe")
    assert state is not None
    assert state.attempts == 3


def test_pipeline_marks_failed_when_attempts_exhausted(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    sleeps: list[float] = []
    deps = _deps(store, media, FlakyTranscriber(failures=99), FakeMediaTool(), sleeps)
    assert run_pipeline(PID, deps) == "failed"
    assert sleeps == [1.0, 2.0]
    state = store.get_step(PID, "transcribe")
    assert state is not None
    assert (state.status, state.attempts) == ("failed", 3)
    project = store.get_project(PID)
    assert project is not None
    assert project.status == "failed"
    assert project.error is not None
    assert "asr down" in project.error
    assert store.get_caption(PID) is None


class NoHttp:
    def __init__(self) -> None:
        self.calls = 0

    def post_file(self, url: str, **kw: object) -> dict[str, object]:
        self.calls += 1
        raise AssertionError("no audio may leave the machine")


def test_pipeline_fails_without_retry_when_hosted_asr_not_opted_in(tmp_path: Path) -> None:
    store, media = _setup(tmp_path)
    http = NoHttp()
    asr = GroqTranscriber(http=http, api_key="k", model_id="m", opted_in=False)  # type: ignore[arg-type]  # noqa: S106
    sleeps: list[float] = []

    assert run_pipeline(PID, _deps(store, media, asr, FakeMediaTool(), sleeps)) == "failed"

    assert sleeps == []
    assert http.calls == 0
    step = store.get_step(PID, "transcribe")
    assert step is not None and step.attempts == 1
    assert "third party" in (step.error or "")
