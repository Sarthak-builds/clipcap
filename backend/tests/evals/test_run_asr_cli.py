import json
from pathlib import Path

import pytest

from app.adapters.transcriber.base import FakeTranscriber
from evals.registry import ModelEntry
from evals.run_asr import main
from tests.evals.test_run_asr import FakeMedia, make_transcript


def write_manifest(root: Path, status: str) -> Path:
    clip = {
        "id": "a", "source": "s", "license": "CC0", "language": "hi", "duration_s": 10.0,
        "script_refs": {"roman": "refs/a.txt"}, "review_status": status,
    }  # fmt: skip
    (root / "refs").mkdir()
    (root / "refs" / "a.txt").write_text("yeh hai", encoding="utf-8")
    (root / "clips").mkdir()
    (root / "clips" / "a.mp4").write_bytes(b"x")
    (root / "variants.json").write_text("{}", encoding="utf-8")
    path = root / "manifest.json"
    path.write_text(json.dumps({"clips": [clip]}), encoding="utf-8")
    return path


def args(root: Path, manifest: Path) -> list[str]:
    return [
        "--manifest", str(manifest), "--clips-dir", str(root / "clips"), "--models", "fake",
        "--out", str(root / "out" / "asr-wer.md"), "--variants", str(root / "variants.json"),
    ]  # fmt: skip


def fake_models() -> list[ModelEntry]:
    return [ModelEntry("fake", FakeTranscriber(make_transcript(["yeh", "hai"])), "MIT")]


def test_main_when_no_reviewed_clips_exits_nonzero_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = write_manifest(tmp_path, "unreviewed")

    code = main(args(tmp_path, manifest), media=FakeMedia(), models=fake_models())

    assert code != 0
    assert "reviewed" in capsys.readouterr().err
    assert not (tmp_path / "out" / "asr-wer.md").exists()


def test_main_when_reviewed_clip_writes_report_with_header(tmp_path: Path) -> None:
    manifest = write_manifest(tmp_path, "reviewed")

    code = main(args(tmp_path, manifest), media=FakeMedia(), models=fake_models())

    text = (tmp_path / "out" / "asr-wer.md").read_text(encoding="utf-8")
    assert code == 0
    assert "Manifest version: sha256:" in text and "| fake |" in text


def test_main_when_hosted_model_without_flag_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = write_manifest(tmp_path, "reviewed")
    argv = args(tmp_path, manifest)
    argv[argv.index("fake")] = "groq"

    code = main(argv, media=FakeMedia(), env={"GROQ_API_KEY": "k", "GROQ_ASR_MODEL_ID": "m"})

    assert code != 0
    assert "--allow-hosted" in capsys.readouterr().err
