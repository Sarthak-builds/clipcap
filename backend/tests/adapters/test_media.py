from collections.abc import Sequence
from pathlib import Path

import pytest

from app.adapters.media import (
    CommandResult,
    FfmpegMediaTool,
    SubprocessRunner,
    parse_silences,
    plan_chunks,
)


class FakeRunner:
    """Records commands and returns canned results."""

    def __init__(self, results: list[CommandResult]) -> None:
        self.results = results
        self.calls: list[list[str]] = []

    def run(self, args: Sequence[str]) -> CommandResult:
        self.calls.append(list(args))
        return self.results.pop(0)


def ok(stdout: str = "", stderr: str = "") -> CommandResult:
    return CommandResult(returncode=0, stdout=stdout, stderr=stderr)


def test_extract_when_mp4_gives_16k_mono(tmp_path: Path) -> None:
    runner = FakeRunner([ok()])
    tool = FfmpegMediaTool(runner)

    out = tool.extract_audio(tmp_path / "in.mp4", tmp_path / "out.wav")

    cmd = runner.calls[0]
    assert out == tmp_path / "out.wav"
    assert cmd[0] == "ffmpeg"
    assert cmd[cmd.index("-ar") + 1] == "16000"
    assert cmd[cmd.index("-ac") + 1] == "1"
    assert "loudnorm" in cmd[cmd.index("-af") + 1]
    assert "-vn" in cmd


def test_extract_when_ffmpeg_fails_raises(tmp_path: Path) -> None:
    runner = FakeRunner([CommandResult(returncode=1, stdout="", stderr="boom")])

    with pytest.raises(RuntimeError, match="boom"):
        FfmpegMediaTool(runner).extract_audio(tmp_path / "in.mp4", tmp_path / "o.wav")


def test_probe_duration_when_ffprobe_prints_seconds(tmp_path: Path) -> None:
    runner = FakeRunner([ok(stdout="12.345000\n")])

    assert FfmpegMediaTool(runner).probe_duration(tmp_path / "a.wav") == pytest.approx(12.345)
    assert runner.calls[0][0] == "ffprobe"


def test_parse_silences_when_silencedetect_stderr() -> None:
    stderr = (
        "[silencedetect @ 0x1] silence_start: 10.5\n"
        "[silencedetect @ 0x1] silence_end: 11.5 | silence_duration: 1.0\n"
        "[silencedetect @ 0x1] silence_start: 20\n"
        "[silencedetect @ 0x1] silence_end: 21 | silence_duration: 1\n"
    )

    assert parse_silences(stderr) == [(10.5, 11.5), (20.0, 21.0)]


def test_plan_chunks_when_short_gives_one_chunk() -> None:
    assert plan_chunks(30.0, [], max_s=60.0, overlap_s=0.5) == [(0.0, 30.0)]


def test_extract_when_duration_over_limit_chunks_at_silence() -> None:
    silences = [(55.0, 56.0), (100.0, 101.0)]

    chunks = plan_chunks(130.0, silences, max_s=60.0, overlap_s=0.5)

    # Cut at silence midpoint 55.5; next window starts 0.5 s early (overlap).
    assert chunks[0] == (0.0, 55.5)
    assert chunks[1][0] == pytest.approx(55.0)
    assert chunks[-1][1] == 130.0
    assert all(end - start <= 60.0 + 0.5 for start, end in chunks)


def test_plan_chunks_when_no_silence_hard_cuts() -> None:
    chunks = plan_chunks(130.0, [], max_s=60.0, overlap_s=0.5)

    assert chunks[0] == (0.0, 60.0)
    assert chunks[-1][1] == 130.0


def test_chunk_audio_when_long_runs_one_ffmpeg_per_chunk(tmp_path: Path) -> None:
    detect = ok(stderr="[silencedetect] silence_start: 55\n[silencedetect] silence_end: 56 | x\n")
    runner = FakeRunner([ok(stdout="90.0"), detect, ok(), ok()])

    chunks = FfmpegMediaTool(runner).chunk_audio(
        tmp_path / "a.wav", tmp_path / "chunks", max_s=60.0, overlap_s=0.5
    )

    assert len(chunks) == 2
    assert chunks[0].start == 0.0
    assert chunks[0].path.name == "chunk_000.wav"
    assert len(runner.calls) == 4


@pytest.mark.integration
def test_extract_when_real_ffmpeg_gives_16k_mono_wav(tmp_path: Path) -> None:
    # Needs ffmpeg + ffprobe on PATH; run with `pytest -m integration`.
    runner = SubprocessRunner()
    src = tmp_path / "tone.mp4"
    runner.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ac", "2", str(src)]
    )
    tool = FfmpegMediaTool(runner)

    wav = tool.extract_audio(src, tmp_path / "out.wav")

    assert abs(tool.probe_duration(wav) - 2.0) < 0.1
