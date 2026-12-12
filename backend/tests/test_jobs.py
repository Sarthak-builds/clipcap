"""Job wiring: config flags pick the optional steps; hosted ASR needs the project opt-in."""

import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from app.adapters.llm import LlmConfigError
from app.adapters.llm.gemini import HttpReply
from app.adapters.transcriber.base import FakeTranscriber
from app.adapters.transcriber.hosted import Json
from app.config import Settings
from app.services.jobs import build_pipeline_deps, run_job
from app.services.pipeline import run_pipeline
from app.store.base import ProjectRecord
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore
from tests.fakes import FakeMediaTool, FakeSdk, make_transcript

PID = "c" * 32
LLM_ENV = {
    "ANTHROPIC_API_KEY": "k",
    "CLIPFORGE_LLM_MODEL_CLEANUP": "model-c",
    "WHISPER_MODEL_ID": "w",
}


class NoHttp:
    def __init__(self) -> None:
        self.calls = 0

    def post_file(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        fields: Sequence[tuple[str, str]],
        file_field: str,
        file_path: Path,
    ) -> Json:
        self.calls += 1
        raise AssertionError("no audio may leave the machine")


class Rig:
    def __init__(self, tmp_path: Path, hosted: bool = False) -> None:
        self.store = InMemoryStore()
        self.media = LocalMediaStore(tmp_path)
        self.store.create_project(
            ProjectRecord(id=PID, filename="a.mp4", created_at=1.0, hosted_asr=hosted)
        )
        self.media.save_upload(PID, ".mp4", io.BytesIO(b"\x00\x00\x00\x18ftypmp42"), 1000)
        self.tool = FakeMediaTool()


def test_job_fails_at_once_when_hosted_asr_not_opted_in(tmp_path: Path) -> None:
    rig = Rig(tmp_path, hosted=False)
    http = NoHttp()
    env = {"CLIPFORGE_ASR": "groq", "GROQ_API_KEY": "k", "GROQ_ASR_MODEL_ID": "m"}

    status = run_job(PID, env, Settings(), rig.store, rig.media, rig.tool, http=http)

    assert status == "failed"
    got = rig.store.get_project(PID)
    assert got is not None and got.status == "failed"
    assert "third party" in (got.error or "")
    assert http.calls == 0
    assert rig.tool.extract_calls == 0


def test_deps_have_no_cleaner_when_flags_off(tmp_path: Path) -> None:
    rig = Rig(tmp_path)

    deps = build_pipeline_deps(LLM_ENV, Settings(), rig.store, rig.media, rig.tool, _rec(rig))

    assert deps.cleaner is None
    assert deps.quality is None


def test_deps_have_cleaner_when_cleanup_flag_on(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    sdk = FakeSdk([json.dumps(["Namaste", "dosto"])])
    settings = Settings(cleanup_enabled=True)

    deps = build_pipeline_deps(LLM_ENV, settings, rig.store, rig.media, rig.tool, _rec(rig), sdk)

    assert deps.cleaner is not None
    assert deps.quality is None


def test_deps_have_quality_step_when_quality_flag_on(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    settings = Settings(quality_loop_enabled=True)

    deps = build_pipeline_deps(
        LLM_ENV, settings, rig.store, rig.media, rig.tool, _rec(rig), FakeSdk([])
    )

    assert deps.quality is not None


@pytest.mark.parametrize("flag", ["cleanup_enabled", "quality_loop_enabled"])
def test_deps_raise_when_flag_on_and_llm_not_configured(tmp_path: Path, flag: str) -> None:
    rig = Rig(tmp_path)
    settings = Settings.model_validate({flag: True})

    with pytest.raises(LlmConfigError, match="ANTHROPIC_API_KEY"):
        build_pipeline_deps(
            {"WHISPER_MODEL_ID": "w"}, settings, rig.store, rig.media, rig.tool, _rec(rig)
        )
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_MODEL_CLEANUP"):
        build_pipeline_deps(
            {"WHISPER_MODEL_ID": "w", "ANTHROPIC_API_KEY": "k"},
            settings, rig.store, rig.media, rig.tool, _rec(rig),
        )  # fmt: skip


def _rec(rig: Rig) -> ProjectRecord:
    rec = rig.store.get_project(PID)
    assert rec is not None
    return rec


def _no_sleep(_seconds: float) -> None:
    return None


def _run(rig: Rig, settings: Settings, sdk: FakeSdk, asr: FakeTranscriber) -> str:
    deps = build_pipeline_deps(LLM_ENV, settings, rig.store, rig.media, rig.tool, _rec(rig), sdk)
    return run_pipeline(PID, replace(deps, transcriber=asr, sleep=_no_sleep))


def _text(rig: Rig) -> str:
    caption = rig.store.get_caption(PID)
    assert caption is not None
    return " ".join(s.text for s in caption.segments)


def test_pipeline_makes_no_llm_call_when_flags_off(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([])

    assert _run(rig, Settings(), sdk, FakeTranscriber(make_transcript())) == "done"

    assert sdk.models == []
    assert _text(rig) == "namaste dosto"


def test_pipeline_cleans_text_when_cleanup_flag_on(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([json.dumps(["Namaste", "dosto"])])

    assert (
        _run(rig, Settings(cleanup_enabled=True), sdk, FakeTranscriber(make_transcript())) == "done"
    )

    assert _text(rig) == "Namaste dosto"
    assert sdk.models == ["model-c"]


def test_pipeline_uses_quality_loop_when_flag_on(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([json.dumps(["Namaste", "dosto"])] * 3)
    asr = FakeTranscriber(make_transcript())

    assert _run(rig, Settings(quality_loop_enabled=True), sdk, asr) == "done"

    assert _text(rig) == "Namaste dosto"
    assert len(asr.calls) == 1  # the loop reuses the stored ASR result: no second paid call
    assert sdk.models == ["model-c"]


class _GeminiHttp:
    def __init__(self) -> None:
        self.calls = 0

    def post_json(
        self, url: str, *, headers: Mapping[str, str], body: Mapping[str, object]
    ) -> HttpReply:
        self.calls += 1
        text = json.dumps(["Namaste", "dosto"])
        reply = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return HttpReply(200, {}, reply)


def test_deps_use_gemini_when_only_gemini_key_set(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    env = {"GEMINI_API_KEY": "g", "CLIPFORGE_LLM_MODEL_CLEANUP": "m", "WHISPER_MODEL_ID": "w"}
    http = _GeminiHttp()

    deps = build_pipeline_deps(
        env,
        Settings(cleanup_enabled=True),
        rig.store,
        rig.media,
        rig.tool,
        _rec(rig),
        llm_http=http,
    )

    assert deps.cleaner is not None
    deps.cleaner.clean(make_transcript())
    assert http.calls >= 1
