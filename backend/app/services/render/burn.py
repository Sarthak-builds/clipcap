"""FFmpeg burn-in: build the command and run it through an injectable runner."""

import re
from pathlib import Path

from app.adapters.media import CommandRunner
from app.services.render.resolution import Fit, Resolution

_SSIM_ALL = re.compile(r"All:([\d.]+)")
_OPTION_SPECIAL = "\\':"
_GRAPH_SPECIAL = "\\'[],;"


def escape_filter_value(value: str) -> str:
    """Escape a value for an FFmpeg filtergraph (two levels, see ffmpeg-filters notes).

    Level 1 protects the option parser (backslash, quote, colon). Level 2 protects the
    graph parser (backslash, quote, brackets, comma, semicolon). Without it, a path can
    end the filter early.
    """
    return _escape(_escape(value, _OPTION_SPECIAL), _GRAPH_SPECIAL)


def _escape(value: str, special: str) -> str:
    return "".join("\\" + ch if ch in special else ch for ch in value)


def _fit_filter(res: Resolution, fit: Fit) -> str:
    w, h = res.width, res.height
    if fit == "crop":
        return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    )


def build_burn_command(
    src: Path, ass: Path, dst: Path, res: Resolution, fit: Fit, fonts_dir: Path
) -> list[str]:
    ass_arg = escape_filter_value(ass.as_posix())
    fonts_arg = escape_filter_value(fonts_dir.as_posix())
    vf = f"{_fit_filter(res, fit)},ass=filename={ass_arg}:fontsdir={fonts_arg}"
    return [
        "ffmpeg", "-y", "-i", str(src), "-vf", vf,
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst),
    ]  # fmt: skip


def parse_ssim(log: str) -> float:
    """Read the overall score from an FFmpeg `ssim` filter log."""
    matches = _SSIM_ALL.findall(log)
    if not matches:
        raise ValueError("no SSIM value in ffmpeg output")
    return float(matches[-1])


class FfmpegBurner:
    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner

    def burn(
        self, src: Path, ass: Path, dst: Path, res: Resolution, fit: Fit, fonts_dir: Path
    ) -> Path:
        result = self._runner.run(build_burn_command(src, ass, dst, res, fit, fonts_dir))
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")
        return dst
