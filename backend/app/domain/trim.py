"""Silence and filler trim (FR-14, architecture §7.6). Pure functions.

Output is a list of keep ranges in source time. A cut sits inside a gap between
two kept words and leaves `buffer_s` of air on each side, so it never cuts a word.
"""

import json
from functools import cache
from importlib import resources

from pydantic import BaseModel, ConfigDict

from app.domain.caption import Word
from app.domain.glossary import norm

Range = tuple[float, float]
_EPS = 1e-9


class TrimConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    silence_s: float = 0.6
    buffer_s: float = 0.1


@cache
def default_fillers() -> frozenset[str]:
    """Filler words, hi + en, from `fillers.json` (data, not code)."""
    raw = resources.files("app.domain").joinpath("fillers.json").read_text(encoding="utf-8")
    data: dict[str, list[str]] = json.loads(raw)
    return frozenset(norm(t) for words in data.values() for t in words)


def _cut_for_gap(
    left: float, right: float, has_filler: bool, cfg: TrimConfig, *, edge: str = ""
) -> Range | None:
    """Cut for the span (left, right) between two kept words, or None to keep it."""
    if right - left <= cfg.silence_s + _EPS and not has_filler:
        return None
    start = left if edge == "lead" else left + cfg.buffer_s
    end = right if edge == "trail" else right - cfg.buffer_s
    return (start, end) if end - start > _EPS else None


def _spoken(words: list[Word], start: float, end: float) -> list[Word]:
    return [w for w in words if w.end > start and w.start < end]


def trim_ranges(
    words: list[Word], start: float, end: float, cfg: TrimConfig | None = None
) -> list[Range]:
    """Keep ranges of [start, end] after cutting long silences and filler words."""
    cfg = cfg or TrimConfig()
    fillers = default_fillers()
    spoken = _spoken(words, start, end)
    kept = [w for w in spoken if norm(w.text) not in fillers]
    if not kept:
        return []
    cuts: list[Range] = []
    bounds = [(start, kept[0], "lead")] + [
        (a.end, b, "") for a, b in zip(kept, kept[1:], strict=False)
    ]
    for left, nxt, edge in bounds:
        fill = any(left <= w.start and w.end <= nxt.start for w in spoken if w not in kept)
        cut = _cut_for_gap(left, nxt.start, fill, cfg, edge=edge)
        if cut:
            cuts.append(cut)
    tail_fill = any(w.start >= kept[-1].end for w in spoken if w not in kept)
    tail = _cut_for_gap(kept[-1].end, end, tail_fill, cfg, edge="trail")
    if tail:
        cuts.append(tail)
    return _complement(start, end, cuts)


def _complement(start: float, end: float, cuts: list[Range]) -> list[Range]:
    keeps: list[Range] = []
    pos = start
    for c0, c1 in sorted(cuts):
        if c0 - pos > _EPS:
            keeps.append((round(pos, 6), round(c0, 6)))
        pos = max(pos, c1)
    if end - pos > _EPS:
        keeps.append((round(pos, 6), round(end, 6)))
    return keeps
