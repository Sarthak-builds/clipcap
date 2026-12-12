"""Cleanup eval: WER before/after cleanup and verifier violation count (spec 03.4).

Run: uv run python -m evals.run_cleanup --manifest M --transcripts DIR --out FILE
Inputs per reviewed clip `<id>`: `DIR/<id>.json` (a Transcript) and the Romanized
reference named in the manifest. With no reviewed clips there is nothing real to
measure: the report is not written and the exit code is 1. No number is ever invented.
"""

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from app.adapters.llm import ClaudeLlm, Llm, TokenBudget, model_for
from app.config import Settings
from app.domain.caption import Segment, Word
from app.domain.transcript import Transcript
from app.services.cleanup import cleanup_segment_counted
from evals.manifest import load_manifest
from evals.normalize import normalize
from evals.wer import load_variants, wer

DEFAULT_VARIANTS = Path(__file__).resolve().parents[2] / "docs" / "eval-reports" / "variants.json"
DEFAULT_BUDGET_TOKENS = 500_000


class NoReviewedClipsError(RuntimeError):
    """No clip is marked `reviewed`, so no honest number can be produced."""


@dataclass(frozen=True)
class ClipResult:
    clip_id: str
    wer_before: float
    wer_after: float
    violations: int
    fallbacks: int
    segments: int


def _words(segs: list[Segment]) -> list[str]:
    return [t for s in segs for w in s.words for t in normalize(w.text)]


def evaluate_clip(
    clip_id: str,
    segments: list[Segment],
    ref: list[str],
    llm: Llm,
    variants: dict[str, set[str]],
) -> ClipResult:
    cleaned: list[Segment] = []
    violations = fallbacks = 0
    for seg in segments:
        out, rejected = cleanup_segment_counted(seg, "romanized", [], llm)
        cleaned.append(out)
        violations += rejected
        fallbacks += out.status == "fallback"
    return ClipResult(
        clip_id,
        wer(ref, _words(segments), variants),
        wer(ref, _words(cleaned), variants),
        violations,
        fallbacks,
        len(segments),
    )


def render_report(rows: list[ClipResult], *, model: str, commit: str, manifest: str) -> str:
    mean_b = sum(r.wer_before for r in rows) / len(rows)
    mean_a = sum(r.wer_after for r in rows) / len(rows)
    lines = [
        "# Cleanup eval",
        "",
        f"- Commit: {commit}",
        f"- Manifest: {manifest}",
        f"- Model: {model}",
        "- Command: `uv run python -m evals.run_cleanup`",
        "",
        "| Clip | WER before | WER after | Violations | Fallbacks |",
        "|---|---|---|---|---|",
        *(
            f"| {r.clip_id} | {r.wer_before:.3f} | {r.wer_after:.3f} "
            f"| {r.violations} | {r.fallbacks} |"
            for r in rows
        ),
        "",
        f"Mean WER before: {mean_b:.3f}. Mean WER after: {mean_a:.3f}.",
        f"Violations: {sum(r.violations for r in rows)}. "
        f"Fallback segments: {sum(r.fallbacks for r in rows)}.",
        "",
    ]
    return "\n".join(lines)


def _to_segments(transcript: Transcript) -> list[Segment]:
    return [
        Segment(
            id=f"s{si}",
            start=ts.start,
            end=ts.end,
            words=[
                Word(id=f"w{si}_{wi}", text=w.text, start=w.start, end=w.end)
                for wi, w in enumerate(ts.words)
            ],
        )
        for si, ts in enumerate(transcript.segments)
    ]


def run(manifest: Path, transcripts: Path, out: Path, llm: Llm, model: str, commit: str) -> None:
    entries = [c for c in load_manifest(manifest).clips if c.review_status == "reviewed"]
    if not entries:
        raise NoReviewedClipsError("no reviewed clips in manifest")
    variants = load_variants(DEFAULT_VARIANTS) if DEFAULT_VARIANTS.exists() else {}
    rows: list[ClipResult] = []
    for clip in entries:
        transcript = Transcript.model_validate_json(
            (transcripts / f"{clip.id}.json").read_text(encoding="utf-8")
        )
        ref_path = manifest.parent / clip.script_refs["roman"]
        ref = normalize(ref_path.read_text(encoding="utf-8"))
        rows.append(evaluate_clip(clip.id, _to_segments(transcript), ref, llm, variants))
    out.write_text(
        render_report(rows, model=model, commit=commit, manifest=manifest.name), encoding="utf-8"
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
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--transcripts", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("docs/eval-reports/cleanup.md"))
    args = parser.parse_args(argv)
    model = model_for("cleanup", Settings.from_env(os.environ).llm)
    llm = ClaudeLlm(model, TokenBudget(DEFAULT_BUDGET_TOKENS))
    try:
        run(args.manifest, args.transcripts, args.out, llm, model, _git_commit())
    except NoReviewedClipsError as exc:
        print(f"error: {exc}; report not written", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
