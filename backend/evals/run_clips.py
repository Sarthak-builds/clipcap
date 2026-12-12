"""Clips eval: IoU vs hand-picked ranges and mid-sentence cut rate (architecture §11).

Run: uv run python -m evals.run_clips --ranges R --captions DIR --out FILE
Inputs: `R` lists hand-picked ranges per long video; `DIR/<id>.json` is that video's
Caption JSON. Only videos marked `reviewed` count. With none, nothing real exists to
measure: the report is not written and the exit code is 1. No number is ever invented.
The mid-sentence rule is the finder's own sentence rule, so treat the rate as a regression
check, not as proof of human-perceived quality.
"""

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from app.adapters.llm import ClaudeLlm, Llm, TokenBudget, model_for
from app.config import Settings
from app.domain.caption import Caption
from app.services.clip_finder import FinderConfig, find_clips, is_mid_sentence_cut

DEFAULT_BUDGET_TOKENS = 500_000
Range = tuple[float, float]


class NoReviewedRangesError(RuntimeError):
    """No video has reviewed hand-picked ranges, so no honest number can be produced."""


class _VideoEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    review_status: Literal["unreviewed", "reviewed"] = "unreviewed"
    ranges: list[Range]


class _RangesFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    videos: list[_VideoEntry]


@dataclass(frozen=True)
class VideoResult:
    video_id: str
    best_ious: list[float]  # per hand-picked range: best IoU over found clips
    n_clips: int
    mid_cuts: int


def iou(a: Range, b: Range) -> float:
    inter = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    union = (a[1] - a[0]) + (b[1] - b[0]) - inter
    return inter / union if union > 0 else 0.0


def evaluate_video(
    video_id: str, caption: Caption, ranges: list[Range], llm: Llm, cfg: FinderConfig | None = None
) -> VideoResult:
    cfg = cfg or FinderConfig()
    clips = find_clips(caption, llm, cfg).clips
    best = [max((iou(r, (c.start, c.end)) for c in clips), default=0.0) for r in ranges]
    mid = sum(is_mid_sentence_cut(caption, c.start, c.end, cfg) for c in clips)
    return VideoResult(video_id, best, len(clips), mid)


def render_report(rows: list[VideoResult], *, model: str, commit: str, ranges: str) -> str:
    ious = [x for r in rows for x in r.best_ious]
    clips = sum(r.n_clips for r in rows)
    mid = sum(r.mid_cuts for r in rows)
    lines = [
        "# Clips eval",
        "",
        f"- Commit: {commit}",
        f"- Ranges: {ranges}",
        f"- Model: {model}",
        "- Command: `uv run python -m evals.run_clips`",
        "",
        "| Video | Hand-picked ranges | Mean best IoU | Clips found | Mid-sentence cuts |",
        "|---|---|---|---|---|",
        *(
            f"| {r.video_id} | {len(r.best_ious)} "
            f"| {sum(r.best_ious) / len(r.best_ious) if r.best_ious else 0.0:.3f} "
            f"| {r.n_clips} | {r.mid_cuts} |"
            for r in rows
        ),
        "",
        f"Mean best IoU: {sum(ious) / len(ious) if ious else 0.0:.3f}.",
        f"Mid-sentence cut rate: {mid / clips if clips else 0.0:.3f} ({mid} of {clips} clips).",
        "",
    ]
    return "\n".join(lines)


def load_reviewed(path: Path) -> list[_VideoEntry]:
    try:
        data = _RangesFile.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise NoReviewedRangesError(f"bad ranges file: {exc}") from exc
    reviewed = [v for v in data.videos if v.review_status == "reviewed" and v.ranges]
    if not reviewed:
        raise NoReviewedRangesError("no reviewed hand-picked ranges")
    return reviewed


def run(
    entries: list[_VideoEntry], captions: Path, out: Path, llm: Llm, model: str, commit: str
) -> None:
    rows = [
        evaluate_video(
            e.id,
            Caption.model_validate_json((captions / f"{e.id}.json").read_text(encoding="utf-8")),
            e.ranges,
            llm,
        )
        for e in entries
    ]
    out.write_text(
        render_report(rows, model=model, commit=commit, ranges="hand-picked ranges"),
        encoding="utf-8",
    )


def _git_commit() -> str:
    proc = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() or "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ranges", type=Path, required=True)
    parser.add_argument("--captions", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("docs/eval-reports/clips.md"))
    args = parser.parse_args(argv)
    try:
        entries = load_reviewed(args.ranges)
    except NoReviewedRangesError as exc:
        print(f"error: {exc}; report not written", file=sys.stderr)
        return 1
    model = model_for("clips", Settings.from_env(os.environ).llm)
    llm = ClaudeLlm(model, TokenBudget(DEFAULT_BUDGET_TOKENS))
    run(entries, args.captions, args.out, llm, model, _git_commit())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
