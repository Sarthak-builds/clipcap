import io
from collections.abc import Sequence
from pathlib import Path

import pytest

from app.adapters.media import CommandResult
from app.services.render.burn import FfmpegBurner
from app.services.render.service import (
    RENDER_ERROR,
    RENDER_PATH,
    RENDER_STATUS,
    AssRenderService,
    run_render,
)
from app.store.base import ProjectRecord
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore
from tests.fakes import FakeBurner
from tests.mcp.helpers import make_caption

PID = "a" * 32


class Rig:
    def __init__(self, tmp_path: Path, burner: FakeBurner, with_caption: bool = True) -> None:
        self.store = InMemoryStore()
        self.media = LocalMediaStore(tmp_path)
        self.media.save_upload(PID, ".mp4", io.BytesIO(b"video"), 1000)
        self.store.create_project(ProjectRecord(id=PID, filename="a.mp4", created_at=0.0))
        if with_caption:
            caption = make_caption().model_copy(update={"project_id": PID})
            self.store.save_caption(PID, caption, expected_revision=None)
        self.burner = burner
        self.service = AssRenderService(self.store, self.media, burner, tmp_path / "fonts")


def test_render_writes_ass_and_burns_when_caption_exists(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeBurner())

    out = rig.service.render(PID)

    (src, ass_text, dst, res, fit, fonts) = rig.burner.calls[0]
    assert src == rig.media.upload_path(PID)
    assert "[Script Info]" in ass_text
    assert "namaste" in ass_text
    assert dst == out == rig.media.outputs_dir(PID) / "captioned.mp4"
    assert (res.width, res.height, fit, fonts) == (1080, 1920, "pad", tmp_path / "fonts")


def test_render_raises_when_caption_missing(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeBurner(), with_caption=False)

    with pytest.raises(RuntimeError, match="captions"):
        rig.service.render(PID)


def test_render_status_done_when_job_succeeds(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeBurner())

    status = run_render(PID, rig.service, rig.store)

    assert status == "done"
    assert rig.store.get_artifact(PID, RENDER_STATUS) == "done"
    assert rig.store.get_artifact(PID, RENDER_PATH) == str(
        rig.media.outputs_dir(PID) / "captioned.mp4"
    )


def test_render_status_failed_when_burner_raises(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeBurner(fail=True))

    status = run_render(PID, rig.service, rig.store)

    assert status == "failed"
    assert rig.store.get_artifact(PID, RENDER_STATUS) == "failed"
    assert "boom" in (rig.store.get_artifact(PID, RENDER_ERROR) or "")
    assert rig.store.get_artifact(PID, RENDER_PATH) is None


class _Runner:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode
        self.args: list[str] = []

    def run(self, args: Sequence[str]) -> CommandResult:
        self.args = list(args)
        return CommandResult(self.returncode, "", "bad")


def test_render_fails_when_fake_ffmpeg_exits_nonzero(tmp_path: Path) -> None:
    runner = _Runner(1)
    rig = Rig(tmp_path, FakeBurner())
    service = AssRenderService(rig.store, rig.media, FfmpegBurner(runner), tmp_path / "fonts")

    assert run_render(PID, service, rig.store) == "failed"
    assert runner.args[0] == "ffmpeg"
    assert any(a.startswith("scale=1080:1920") for a in runner.args)
