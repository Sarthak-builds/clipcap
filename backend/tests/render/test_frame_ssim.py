"""Frame-level golden test: burned frame vs browser preview frame (needs FFmpeg + Montserrat).

No skip on purpose. Without FFmpeg, the font dir or the preview PNG, the test fails loudly.
Run with `uv run pytest -m integration`. Env: CLIPFORGE_FONTS_DIR = dir with Montserrat.
The SSIM threshold is set after the first real measurement (spec 04, "SSIM threshold").
"""

import json
import os
from pathlib import Path

import pytest

from app.adapters.media import SubprocessRunner
from app.domain.caption import Caption
from app.domain.segmentation import Limits, segment
from app.services.render.ass import to_ass
from app.services.render.burn import FfmpegBurner, parse_ssim
from app.services.render.resolution import VERTICAL

GOLDEN = Path(__file__).parent.parent / "golden"
FRAME_AT_S = "0.8"  # inside the first cue of the golden caption
SSIM_FLOOR = 0.0  # placeholder, not a measured value: replace after the first measurement

pytestmark = pytest.mark.integration


def _run(args: list[str]) -> str:
    result = SubprocessRunner().run(args)
    assert result.returncode == 0, result.stderr
    return result.stderr


def _render_frame(tmp: Path) -> Path:
    data = json.loads((GOLDEN / "caption_hinglish.json").read_text(encoding="utf-8"))
    caption = Caption.model_validate(data)
    ass = tmp / "cap.ass"
    ass.write_text(to_ass(caption, segment(caption, Limits(max_chars=14))), encoding="utf-8")
    src = tmp / "src.mp4"
    _run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x303030:s=1080x1920:d=4:r=30",
         "-pix_fmt", "yuv420p", str(src)]
    )  # fmt: skip
    out = tmp / "out.mp4"
    fonts = Path(os.environ["CLIPFORGE_FONTS_DIR"])
    FfmpegBurner(SubprocessRunner()).burn(src, ass, out, VERTICAL, "pad", fonts)
    frame = tmp / "frame.png"
    _run(["ffmpeg", "-y", "-ss", FRAME_AT_S, "-i", str(out), "-frames:v", "1", str(frame)])
    return frame


def test_burn_when_ffmpeg_present_writes_playable_frame(tmp_path: Path) -> None:
    frame = _render_frame(tmp_path)

    assert frame.stat().st_size > 0


def test_render_when_frame_vs_preview_measures_ssim(tmp_path: Path) -> None:
    frame = _render_frame(tmp_path)
    preview = GOLDEN / "preview" / "default_frame.png"  # captured from the browser (phase 06)

    log = _run(
        ["ffmpeg", "-i", str(frame), "-i", str(preview), "-lavfi", "ssim", "-f", "null", "-"]
    )
    score = parse_ssim(log)

    print(f"SSIM render vs preview: {score}")
    assert score > SSIM_FLOOR
