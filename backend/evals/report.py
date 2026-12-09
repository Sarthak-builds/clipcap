"""Markdown report writer for the ASR WER eval. Prints measured values only."""

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class ClipScore:
    clip_id: str
    language: str
    wer: float | None  # None when the clip failed: no number is invented
    latency_s: float
    cost_usd: float | None
    error: str | None


@dataclass(frozen=True)
class ModelResult:
    name: str
    license: str
    scores: list[ClipScore]


@dataclass(frozen=True)
class ReportHeader:
    date: str
    commit: str
    manifest_version: str
    command: str


def _mean_wer(scores: list[ClipScore]) -> float | None:
    values = [s.wer for s in scores if s.wer is not None]
    return sum(values) / len(values) if values else None


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _latency(scores: list[ClipScore]) -> str:
    ok = [s.latency_s for s in scores if s.error is None]
    return f"{sum(ok) / len(ok):.2f} s" if ok else "n/a"


def _cost(scores: list[ClipScore]) -> str:
    known = [s.cost_usd for s in scores if s.cost_usd is not None]
    return f"${sum(known):.4f}" if known else "n/a"


def _row(label: str, scores: list[ClipScore], license_: str) -> str:
    ok = sum(1 for s in scores if s.error is None)
    failed = len(scores) - ok
    cells = [label, str(ok), str(failed), _pct(_mean_wer(scores)), _latency(scores)]
    cells += [_cost(scores), license_]
    return "| " + " | ".join(cells) + " |"


def _sort_key(result: ModelResult) -> tuple[int, float]:
    wer = _mean_wer(result.scores)
    return (wer is None, wer if wer is not None else 0.0)


def render_report(header: ReportHeader, results: list[ModelResult]) -> str:
    ordered = sorted(results, key=_sort_key)
    cols = "| Language | Clips | Failed | WER | Latency (mean/clip) | Cost | License |\n"
    cols += "|---|---|---|---|---|---|---|"
    lines = [
        "# ASR WER report",
        "",
        f"- Date: {header.date}",
        f"- Git commit: {header.commit}",
        f"- Manifest version: {header.manifest_version}",
        f"- Command: `{header.command}`",
        "- WER: mean of per-clip WER on reviewed clips, after normalization + variants.",
        "- Cost: sum over clips from configured price; `n/a` when no price is configured.",
        "",
        "## Summary",
        "",
        "Sorted by WER, lowest first.",
        "",
        "| Model | Clips | Failed | WER | Latency (mean/clip) | Cost | License |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [_row(r.name, r.scores, r.license) for r in ordered]
    for result in ordered:
        by_lang: dict[str, list[ClipScore]] = defaultdict(list)
        for s in result.scores:
            by_lang[s.language].append(s)
        lines += ["", f"## {result.name}", "", cols]
        lines += [_row(lang, by_lang[lang], result.license) for lang in sorted(by_lang)]
        lines.append(_row("all", result.scores, result.license))
        errors = [s for s in result.scores if s.error]
        lines += ["", *[f"- `{s.clip_id}` failed: {s.error}" for s in errors]]
    return "\n".join(lines).rstrip() + "\n"
