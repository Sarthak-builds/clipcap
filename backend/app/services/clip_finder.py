"""Clip finder (FR-13, architecture §7.6).

Steps: cut points (topic shifts + pauses) → raw ranges → snap to sentence ends →
critic → Claude scores hook, completeness, ending → rank → `Caption.clips`.

Spoken text is untrusted data. It goes into a DATA block and the model reply is
parsed as JSON only, never executed.
"""

import json
from functools import cache
from importlib import resources

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.adapters.llm.base import Llm
from app.domain.caption import Caption, Clip, Word
from app.domain.glossary import norm

TERMINALS = (".", "?", "!", "।", "॥")
MAX_ATTEMPTS = 2  # first try + one retry
_MID_SENTENCE = ("start_mid_sentence", "end_mid_sentence")
Span = tuple[int, int]  # inclusive word indexes


class ClipScoringError(RuntimeError):
    """The model gave no usable scores after the retry."""


class FinderConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    min_s: float = 15.0
    max_s: float = 60.0
    min_clips: int = 3
    max_clips: int = 10
    cut_pause_s: float = 0.4  # a pause this long is a candidate cut point
    sentence_pause_s: float = 0.8  # a pause this long also ends a sentence
    window: int = 30  # words each side when comparing topics
    shift_overlap: float = 0.1  # Jaccard below this = topic shift
    max_scored: int = 20
    overlap_limit: float = 0.5


class _Score(BaseModel):
    id: str
    hook: float = Field(ge=0, le=1)
    completeness: float = Field(ge=0, le=1)
    ending: float = Field(ge=0, le=1)
    reason: str


@cache
def _prompt(name: str) -> str:
    return resources.files("app.prompts").joinpath(name).read_text(encoding="utf-8")


def _flat(caption: Caption) -> list[Word]:
    return [w for s in caption.segments for w in s.words]


def sentence_ends(caption: Caption, cfg: FinderConfig) -> list[bool]:
    """Per word: does a sentence end here? Punctuation, segment end, or a long pause."""
    ends: list[bool] = []
    for seg in caption.segments:
        ends.extend([False] * len(seg.words))
        if seg.words:
            ends[-1] = True
    words = _flat(caption)
    for i, w in enumerate(words):
        if w.text.rstrip("\"')”’").endswith(TERMINALS):
            ends[i] = True
        elif i + 1 < len(words) and words[i + 1].start - w.end >= cfg.sentence_pause_s:
            ends[i] = True
    if ends:
        ends[-1] = True
    return ends


def _content(words: list[Word]) -> set[str]:
    return {t for w in words if len(t := norm(w.text)) > 3}


def _topic_shift(words: list[Word], i: int, cfg: FinderConfig) -> bool:
    before, after = _content(words[max(0, i - cfg.window) : i]), _content(words[i : i + cfg.window])
    if len(before) < 3 or len(after) < 3:
        return False
    return len(before & after) / len(before | after) < cfg.shift_overlap


def boundary_points(words: list[Word], ends: list[bool], cfg: FinderConfig) -> list[int]:
    """Indexes `i` where a cut before word `i` is allowed. Includes 0 and len(words)."""
    pts = {0, len(words)}
    for i in range(1, len(words)):
        if words[i].start - words[i - 1].end >= cfg.cut_pause_s:
            pts.add(i)
        elif ends[i - 1] and _topic_shift(words, i, cfg):
            pts.add(i)
    return sorted(pts)


def _dur(words: list[Word], a: int, b: int) -> float:
    return words[b].end - words[a].start


def raw_candidates(words: list[Word], pts: list[int], cfg: FinderConfig) -> list[Span]:
    """Per start point: the shortest and the longest range that fit the duration limits."""
    out: set[Span] = set()
    for p in pts:
        if p >= len(words):
            continue
        fits = [q - 1 for q in pts if q > p and cfg.min_s <= _dur(words, p, q - 1) <= cfg.max_s]
        if fits:
            out.update({(p, fits[0]), (p, fits[-1])})
    return sorted(out)


def snap_to_sentences(words: list[Word], ends: list[bool], a: int, b: int) -> Span | None:
    """Move the start to the nearest sentence start, the end to the nearest sentence end."""
    starts = [0] + [i + 1 for i, e in enumerate(ends) if e and i + 1 < len(words)]
    end_ix = [i for i, e in enumerate(ends) if e]
    na = min(starts, key=lambda i: (abs(words[i].start - words[a].start), i))
    nb = min(end_ix, key=lambda i: (abs(words[i].end - words[b].end), i))
    return (na, nb) if na <= nb else None


def critic(words: list[Word], ends: list[bool], a: int, b: int, cfg: FinderConfig) -> str | None:
    """Return a rejection reason, or None when the cut is clean."""
    if a > 0 and not ends[a - 1]:
        return "start_mid_sentence"
    if not ends[b]:
        return "end_mid_sentence"
    d = _dur(words, a, b)
    if d < cfg.min_s - 1e-9:
        return "too_short"
    return "too_long" if d > cfg.max_s + 1e-9 else None


def is_mid_sentence_cut(caption: Caption, start: float, end: float, cfg: FinderConfig) -> bool:
    """True when the clip [start, end] cuts a sentence at either side (used by the eval)."""
    words, ends = _flat(caption), sentence_ends(caption, cfg)
    inside = [i for i, w in enumerate(words) if w.start >= start - 1e-6 and w.end <= end + 1e-6]
    if not inside:
        return True
    return critic(words, ends, inside[0], inside[-1], FinderConfig(min_s=0, max_s=1e9)) in (
        _MID_SENTENCE
    )


def _render_data(items: list[dict[str, str]]) -> str:
    # Escape "<" so spoken text cannot close the DATA block.
    return json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")


def _score(ranges: list[Span], words: list[Word], llm: Llm) -> dict[int, tuple[float, str]]:
    items = [
        {"id": f"c{i}", "text": " ".join(w.text for w in words[a : b + 1])}
        for i, (a, b) in enumerate(ranges)
    ]
    base = _prompt("clips_user.txt").format(data=_render_data(items))
    user = base
    for _ in range(MAX_ATTEMPTS):
        try:
            rows = _parse(llm.complete(_prompt("clips_system.txt"), user))
        except ValidationError:
            user = base + _prompt("clips_retry.txt")
            continue
        return {
            int(r.id[1:]): (
                (r.hook + r.completeness + r.ending) / 3,
                " ".join(r.reason.split())[:200],
            )
            for r in rows
            if r.id.startswith("c") and r.id[1:].isdigit() and int(r.id[1:]) < len(ranges)
        }
    raise ClipScoringError("model gave no valid scores")


def _parse(reply: str) -> list[_Score]:
    return TypeAdapter(list[_Score]).validate_json(reply)


def _spread(items: list[Span], n: int) -> list[Span]:
    if len(items) <= n:
        return items
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)] if n > 1 else items[:1]


def _overlap(x: tuple[float, float], y: tuple[float, float]) -> float:
    inter = max(0.0, min(x[1], y[1]) - max(x[0], y[0]))
    return inter / min(x[1] - x[0], y[1] - y[0])


def _pick(ranked: list[tuple[float, float, float, str]], cfg: FinderConfig) -> list[Clip]:
    """Best first. Skip heavy overlaps, then refill up to `min_clips` from the skipped."""
    chosen: list[tuple[float, float, float, str]] = []
    skipped: list[tuple[float, float, float, str]] = []
    for r in ranked:
        clash = any(_overlap((r[0], r[1]), (c[0], c[1])) > cfg.overlap_limit for c in chosen)
        (skipped if clash or len(chosen) >= cfg.max_clips else chosen).append(r)
    while len(chosen) < cfg.min_clips and skipped:
        chosen.append(skipped.pop(0))
    return [
        Clip(id=f"c{i}", start=s, end=e, score=sc, reason=why)
        for i, (s, e, sc, why) in enumerate(chosen)
    ]


def find_clips(caption: Caption, llm: Llm, cfg: FinderConfig | None = None) -> Caption:
    """Return `caption` with `clips` set (3–10 when the video has that many valid cuts)."""
    cfg = cfg or FinderConfig()
    words, ends = _flat(caption), sentence_ends(caption, cfg)
    if not words:
        return caption.model_copy(update={"clips": []})
    snapped = {
        s
        for a, b in raw_candidates(words, boundary_points(words, ends, cfg), cfg)
        if (s := snap_to_sentences(words, ends, a, b))
    }
    valid = _spread(
        sorted(s for s in snapped if critic(words, ends, *s, cfg) is None), cfg.max_scored
    )
    if not valid:
        return caption.model_copy(update={"clips": []})
    scores = _score(valid, words, llm)
    ranked = sorted(
        (
            (words[a].start, words[b].end, *scores[i])
            for i, (a, b) in enumerate(valid)
            if i in scores
        ),
        key=lambda r: (-r[2], r[0]),
    )
    return caption.model_copy(update={"clips": _pick(ranked, cfg)})
