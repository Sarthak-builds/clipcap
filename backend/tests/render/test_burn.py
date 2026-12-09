from collections.abc import Sequence
from pathlib import Path

import pytest

from app.adapters.media import CommandResult
from app.services.render.burn import (
    FfmpegBurner,
    build_burn_command,
    escape_filter_value,
    parse_ssim,
)
from app.services.render.resolution import LANDSCAPE, VERTICAL, Fit, Resolution


class FakeRunner:
    def __init__(self, returncode: int = 0, stderr: str = "") -> None:
        self.result = CommandResult(returncode, "", stderr)
        self.calls: list[list[str]] = []

    def run(self, args: Sequence[str]) -> CommandResult:
        self.calls.append(list(args))
        return self.result


def vf_of(cmd: list[str]) -> str:
    return cmd[cmd.index("-vf") + 1]


def build(res: Resolution = VERTICAL, fit: Fit = "pad", ass: Path = Path("a.ass")) -> list[str]:
    return build_burn_command(Path("in.mp4"), ass, Path("out.mp4"), res, fit, Path("fonts"))


def test_burn_when_vertical_pads_to_1080x1920() -> None:
    vf = vf_of(build())

    assert "scale=1080:1920:force_original_aspect_ratio=decrease" in vf
    assert "pad=1080:1920:(ow-iw)/2:(oh-ih)/2" in vf
    assert "ass=filename=a.ass:fontsdir=fonts" in vf


def test_burn_when_landscape_crop_uses_crop_filter() -> None:
    vf = vf_of(build(LANDSCAPE, "crop"))

    assert "scale=1920:1080:force_original_aspect_ratio=increase" in vf
    assert "crop=1920:1080" in vf
    assert "pad=" not in vf


def test_burn_when_ass_after_scale_draws_on_final_frame() -> None:
    vf = vf_of(build())

    assert vf.index("pad=") < vf.index("ass=")


def test_burn_when_path_has_colon_escapes_both_levels() -> None:
    vf = vf_of(build(ass=Path("C:/my dir/it's,a;b.ass")))

    assert "C\\\\:/my dir/it\\\\\\'s\\,a\\;b.ass" in vf


def test_escape_when_backslash_and_bracket_escapes_each_level() -> None:
    assert escape_filter_value("a:b") == "a\\\\:b"
    assert escape_filter_value("[x]") == "\\[x\\]"
    assert escape_filter_value("a\\b") == "a\\\\\\\\b"


def test_burn_when_called_runs_ffmpeg_and_returns_dst(tmp_path: Path) -> None:
    runner = FakeRunner()

    out = FfmpegBurner(runner).burn(
        tmp_path / "in.mp4", tmp_path / "a.ass", tmp_path / "o.mp4", VERTICAL, "pad", tmp_path
    )

    assert out == tmp_path / "o.mp4"
    assert runner.calls[0][0] == "ffmpeg"
    assert runner.calls[0][-1] == str(tmp_path / "o.mp4")


def test_burn_when_ffmpeg_fails_raises(tmp_path: Path) -> None:
    burner = FfmpegBurner(FakeRunner(returncode=1, stderr="boom"))

    with pytest.raises(RuntimeError, match="boom"):
        burner.burn(Path("i"), Path("a"), Path("o"), VERTICAL, "pad", Path("f"))


def test_ssim_when_ffmpeg_log_has_all_value_parses() -> None:
    log = "[Parsed_ssim_0 @ 0x1] SSIM Y:0.9 U:0.9 V:0.9 All:0.912345 (10.5)"

    assert parse_ssim(log) == pytest.approx(0.912345)


def test_ssim_when_log_has_no_value_raises() -> None:
    with pytest.raises(ValueError, match="SSIM"):
        parse_ssim("nothing here")
