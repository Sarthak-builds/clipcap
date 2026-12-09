"""Split Caption JSON into caption lines (architecture §7.5).

Pure functions. Break rules: chars per line, lines per cue, cue duration, pause between words.
"""

from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from app.domain.caption import Caption, Word


class Limits(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_chars: int = 42
    max_lines: int = 2
    max_duration_s: float = 6.0
    pause_s: float = 0.3
    reel_max_words: int = 3


class CaptionLine(BaseModel):
    """One timed cue: up to `max_lines` text lines."""

    model_config = ConfigDict(frozen=True)

    start: float
    end: float
    lines: list[str]
    word_ids: list[str]

    @property
    def text(self) -> str:
        return " ".join(self.lines)


Fits = Callable[[list[Word], Word, Limits], bool]


def wrap(words: list[str], max_chars: int) -> list[str]:
    """Greedy wrap. A word longer than `max_chars` gets its own line, uncut."""
    lines: list[str] = []
    for w in words:
        if lines and len(lines[-1]) + 1 + len(w) <= max_chars:
            lines[-1] = f"{lines[-1]} {w}"
        else:
            lines.append(w)
    return lines


def _fits(group: list[Word], word: Word, limits: Limits) -> bool:
    if not group:
        return True
    if word.start - group[-1].end > limits.pause_s + 1e-9:
        return False
    if word.end - group[0].start > limits.max_duration_s:
        return False
    lines = wrap([w.text for w in [*group, word]], limits.max_chars)
    return len(lines) <= limits.max_lines


def _cue(group: list[Word], limits: Limits) -> CaptionLine:
    return CaptionLine(
        start=group[0].start,
        end=group[-1].end,
        lines=wrap([w.text for w in group], limits.max_chars),
        word_ids=[w.id for w in group],
    )


def _group(words: list[Word], fits: Fits, limits: Limits) -> list[CaptionLine]:
    cues: list[CaptionLine] = []
    group: list[Word] = []
    for w in words:
        if not fits(group, w, limits):
            cues.append(_cue(group, limits))
            group = []
        group.append(w)
    if group:
        cues.append(_cue(group, limits))
    return cues


def segment(c: Caption, limits: Limits) -> list[CaptionLine]:
    """Standard mode. Cues never cross a caption segment."""
    out: list[CaptionLine] = []
    for s in c.segments:
        out.extend(_group(s.words, _fits, limits))
    return out


def _reel_fits(group: list[Word], word: Word, limits: Limits) -> bool:
    if not group:
        return True
    if len(group) >= limits.reel_max_words:
        return False
    return word.start - group[-1].end <= limits.pause_s + 1e-9


def segment_reel(c: Caption, limits: Limits) -> list[CaptionLine]:
    """Reel mode: 1–3 words per cue, one line."""
    out: list[CaptionLine] = []
    for s in c.segments:
        out.extend(_group(s.words, _reel_fits, limits))
    return out
