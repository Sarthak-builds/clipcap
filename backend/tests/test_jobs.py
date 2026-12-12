"""Job wiring: config flags pick the optional steps; hosted ASR needs the project opt-in."""

import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.adapters.llm import LlmConfigError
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
    "CLIPCAP_LLM_MODEL_CLEANUP": "model-c",
    "WHISPER_MODEL_ID": "w",
}


def cfg(env: dict[str, str], **over: Any) -> Settings:
    return Settings.from_env(env).model_copy(update=over)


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
    env = {"CLIPCAP_ASR": "groq", "GROQ_API_KEY": "k", "GROQ_ASR_MODEL_ID": "m"}

    status = run_job(PID, cfg(env), rig.store, rig.media, rig.tool, http=http)

    assert status == "failed"
    got = rig.store.get_project(PID)
    assert got is not None and got.status == "failed"
    assert "third party" in (got.error or "")
    assert http.calls == 0
    assert rig.tool.extract_calls == 0


def test_deps_have_no_cleaner_when_flags_off(tmp_path: Path) -> None:
    rig = Rig(tmp_path)

    deps = build_pipeline_deps(cfg(LLM_ENV), rig.store, rig.media, rig.tool, _rec(rig))

    assert deps.cleaner is None
    assert deps.quality is None


def test_deps_have_cleaner_when_cleanup_flag_on(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    sdk = FakeSdk([json.dumps(["Namaste", "dosto"])])
    settings = cfg(LLM_ENV, cleanup_enabled=True)

    deps = build_pipeline_deps(settings, rig.store, rig.media, rig.tool, _rec(rig), sdk)

    assert deps.cleaner is not None
    assert deps.quality is None


def test_deps_have_quality_step_when_quality_flag_on(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    settings = cfg(LLM_ENV, quality_loop_enabled=True)

    deps = build_pipeline_deps(settings, rig.store, rig.media, rig.tool, _rec(rig), FakeSdk([]))

    assert deps.quality is not None


@pytest.mark.parametrize("flag", ["cleanup_enabled", "quality_loop_enabled"])
def test_deps_raise_when_flag_on_and_llm_not_configured(tmp_path: Path, flag: str) -> None:
    rig = Rig(tmp_path)
    no_key = cfg({"WHISPER_MODEL_ID": "w"}, **{flag: True})
    no_model = cfg({"WHISPER_MODEL_ID": "w", "ANTHROPIC_API_KEY": "k"}, **{flag: True})

    with pytest.raises(LlmConfigError, match="ANTHROPIC_API_KEY"):
        build_pipeline_deps(no_key, rig.store, rig.media, rig.tool, _rec(rig))
    with pytest.raises(LlmConfigError, match="CLIPCAP_LLM_MODEL_CLEANUP"):
        build_pipeline_deps(no_model, rig.store, rig.media, rig.tool, _rec(rig))


def _rec(rig: Rig) -> ProjectRecord:
    rec = rig.store.get_project(PID)
    assert rec is not None
    return rec


def _no_sleep(_seconds: float) -> None:
    return None


def _run(rig: Rig, settings: Settings, sdk: FakeSdk, asr: FakeTranscriber) -> str:
    deps = build_pipeline_deps(settings, rig.store, rig.media, rig.tool, _rec(rig), sdk)
    return run_pipeline(PID, replace(deps, transcriber=asr, sleep=_no_sleep))


def _text(rig: Rig) -> str:
    caption = rig.store.get_caption(PID)
    assert caption is not None
    return " ".join(s.text for s in caption.segments)


def test_pipeline_makes_no_llm_call_when_flags_off(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([])

    assert _run(rig, cfg(LLM_ENV), sdk, FakeTranscriber(make_transcript())) == "done"

    assert sdk.models == []
    assert _text(rig) == "namaste dosto"


def test_pipeline_cleans_text_when_cleanup_flag_on(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([json.dumps(["Namaste", "dosto"])])

    assert (
        _run(rig, cfg(LLM_ENV, cleanup_enabled=True), sdk, FakeTranscriber(make_transcript()))
        == "done"
    )

    assert _text(rig) == "Namaste dosto"
    assert sdk.models == ["model-c"]


def test_pipeline_uses_quality_loop_when_flag_on(tmp_path: Path) -> None:
    rig, sdk = Rig(tmp_path), FakeSdk([json.dumps(["Namaste", "dosto"])] * 3)
    asr = FakeTranscriber(make_transcript())

    assert _run(rig, cfg(LLM_ENV, quality_loop_enabled=True), sdk, asr) == "done"

    assert _text(rig) == "Namaste dosto"
    assert len(asr.calls) == 1  # the loop reuses the stored ASR result: no second paid call
    assert sdk.models == ["model-c"]
