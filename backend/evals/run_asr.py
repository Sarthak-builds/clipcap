"""ASR WER harness: run selected Transcribers on reviewed clips, write a Markdown report.

Usage:
  python -m evals.run_asr --manifest PATH --clips-dir PATH --models a,b \
      --out docs/eval-reports/asr-wer.md [--allow-hosted]
Media for clip `<id>` is any file named `<id>.*` inside --clips-dir. Reference paths in the
manifest are relative to the manifest folder. Run by hand, never in CI (architecture §11).
"""

import argparse
import hashlib
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path

from app.adapters.media import FfmpegMediaTool, MediaTool, SubprocessRunner
from app.domain.transcript import Lang, Transcript
from evals.manifest import ClipEntry, Manifest, ManifestError, load_manifest
from evals.normalize import normalize
from evals.registry import ModelEntry, build_model_entries
from evals.report import ClipScore, ModelResult, ReportHeader, render_report
from evals.wer import load_variants, wer

# Why 0: the harness joins chunk words in order. Overlap would repeat words and inflate WER.
CHUNK_OVERLAP_S = 0.0
LANGUAGE_FOR_CLIP: Mapping[str, Lang] = {"hi": "hi", "en": "en", "hinglish": "auto-hinglish"}


class NoReviewedClipsError(RuntimeError):
    """The manifest has no clip with review_status reviewed. No number may be written."""


def _find_media(clips_dir: Path, clip_id: str) -> Path:
    matches = sorted(p for p in clips_dir.glob(f"{clip_id}.*") if p.is_file())
    if not matches:
        raise FileNotFoundError(f"no media file for clip {clip_id} in {clips_dir}")
    return matches[0]


def _words(transcript: Transcript) -> list[str]:
    text = " ".join(w.text for seg in transcript.segments for w in seg.words)
    return normalize(text)


def _transcribe(
    entry: ModelEntry, wav: Path, language: Lang, duration: float, media: MediaTool, work: Path
) -> list[str]:
    if entry.max_audio_s is None or duration <= entry.max_audio_s:
        return _words(entry.transcriber.transcribe(wav, language))
    chunks = media.chunk_audio(wav, work / "chunks", entry.max_audio_s, CHUNK_OVERLAP_S)
    words: list[str] = []
    for chunk in chunks:
        words += _words(entry.transcriber.transcribe(chunk.path, language))
    return words


def _score_clip(  # noqa: PLR0913
    entry: ModelEntry,
    clip: ClipEntry,
    wav: Path,
    duration: float,
    ref: list[str],
    variants: dict[str, set[str]],
    media: MediaTool,
    work: Path,
    clock: Callable[[], float],
) -> ClipScore:
    started = clock()
    try:
        hyp = _transcribe(entry, wav, LANGUAGE_FOR_CLIP[clip.language], duration, media, work)
    except (RuntimeError, ValueError, OSError) as exc:
        return ClipScore(clip.id, clip.language, None, clock() - started, None, str(exc))
    latency = clock() - started
    cost = None if entry.cost_per_min_usd is None else entry.cost_per_min_usd * duration / 60
    return ClipScore(clip.id, clip.language, wer(ref, hyp, variants), latency, cost, None)


def run_eval(  # noqa: PLR0913
    manifest: Manifest,
    manifest_dir: Path,
    clips_dir: Path,
    models: Sequence[ModelEntry],
    media: MediaTool,
    variants: dict[str, set[str]],
    work_dir: Path,
    clock: Callable[[], float] = time.perf_counter,
) -> list[ModelResult]:
    reviewed = [c for c in manifest.clips if c.review_status == "reviewed"]
    if not reviewed:
        raise NoReviewedClipsError("no clip has review_status reviewed: no WER can be reported")
    work_dir.mkdir(parents=True, exist_ok=True)
    prepared: list[tuple[ClipEntry, Path, float, list[str]]] = []
    for clip in reviewed:
        wav = media.extract_audio(_find_media(clips_dir, clip.id), work_dir / f"{clip.id}.wav")
        ref_text = (manifest_dir / clip.script_refs["roman"]).read_text(encoding="utf-8")
        prepared.append((clip, wav, media.probe_duration(wav), normalize(ref_text)))
    results: list[ModelResult] = []
    for entry in models:
        scores = [
            _score_clip(entry, c, w, d, r, variants, media, work_dir / entry.name, clock)
            for c, w, d, r in prepared
        ]
        results.append(ModelResult(entry.name, entry.license, scores))
    return results


def manifest_version(path: Path) -> str:
    """The manifest has no version field: use a content hash so the report pins the data."""
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def git_commit() -> str:
    proc = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    return proc.stdout.strip() or "unknown"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m evals.run_asr")
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--clips-dir", type=Path, required=True)
    p.add_argument("--models", required=True, help="comma list: whisper,hinglish,groq,sarvam")
    p.add_argument("--out", type=Path, default=Path("docs/eval-reports/asr-wer.md"))
    p.add_argument("--variants", type=Path, default=Path("docs/eval-reports/variants.json"))
    p.add_argument("--allow-hosted", action="store_true", help="opt in to hosted ASR (ADR 0004)")
    return p


def main(
    argv: Sequence[str] | None = None,
    media: MediaTool | None = None,
    env: Mapping[str, str] | None = None,
    models: Sequence[ModelEntry] | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    names = [n.strip() for n in args.models.split(",") if n.strip()]
    try:
        manifest = load_manifest(args.manifest)
        entries = models or build_model_entries(
            names, os.environ if env is None else env, args.allow_hosted
        )
        results = run_eval(
            manifest, args.manifest.parent, args.clips_dir, entries,
            media or FfmpegMediaTool(SubprocessRunner()),
            load_variants(args.variants), args.out.parent / ".asr-work",
        )  # fmt: skip
    except (NoReviewedClipsError, ManifestError, ValueError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    command = "python -m evals.run_asr " + " ".join(argv if argv is not None else sys.argv[1:])
    header = ReportHeader(
        date.today().isoformat(), git_commit(), manifest_version(args.manifest), command
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_report(header, results), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
