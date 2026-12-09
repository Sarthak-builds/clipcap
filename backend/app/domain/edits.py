"""Pure edit ops on Caption JSON (ADR 0001) and diffs for MCP writes (ADR 0002).

Every function returns a new Caption. A stale base revision is rejected. A Diff is a
proposal only: `apply_diff` is the one place that commits it.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.domain.caption import Caption, Segment, Word


class EditError(ValueError):
    """The edit is invalid or outside the allowed range."""


class StaleRevisionError(EditError):
    """The edit was made against an older revision."""


class _Op(BaseModel):
    model_config = ConfigDict(frozen=True)


class EditWordText(_Op):
    kind: Literal["edit_word_text"] = "edit_word_text"
    word_id: str
    text: str


class SplitSegment(_Op):
    """Split `segment_id` so that `before_word_id` starts the new segment."""

    kind: Literal["split_segment"] = "split_segment"
    segment_id: str
    before_word_id: str


class MergeSegments(_Op):
    """Merge `segment_id` with the segment that follows it."""

    kind: Literal["merge_segments"] = "merge_segments"
    segment_id: str


class RetimeWord(_Op):
    kind: Literal["retime_word"] = "retime_word"
    word_id: str
    start: float
    end: float


class SetStyle(_Op):
    kind: Literal["set_style"] = "set_style"
    segment_id: str
    style_id: str


Edit = Annotated[
    EditWordText | SplitSegment | MergeSegments | RetimeWord | SetStyle,
    Field(discriminator="kind"),
]


class TimeRange(_Op):
    start: float
    end: float

    def contains(self, other: "TimeRange") -> bool:
        return self.start <= other.start and other.end <= self.end

    def union(self, other: "TimeRange") -> "TimeRange":
        return TimeRange(start=min(self.start, other.start), end=max(self.end, other.end))


class Diff(_Op):
    base_revision: int
    ops: list[Edit]
    touched: TimeRange


# --- lookup helpers -------------------------------------------------------------------


def _seg_index(c: Caption, segment_id: str) -> int:
    for i, s in enumerate(c.segments):
        if s.id == segment_id:
            return i
    raise EditError(f"unknown segment {segment_id!r}")


def _word_pos(c: Caption, word_id: str) -> tuple[int, int]:
    for si, s in enumerate(c.segments):
        for wi, w in enumerate(s.words):
            if w.id == word_id:
                return si, wi
    raise EditError(f"unknown word {word_id!r}")


def _with_segments(c: Caption, segments: list[Segment]) -> Caption:
    # Re-validate so every invariant is checked after the edit.
    return Caption.model_validate({**c.model_dump(), "segments": segments})


def _span(s: Segment) -> TimeRange:
    return TimeRange(start=s.start, end=s.end)


# --- ops ------------------------------------------------------------------------------


def _edit_word_text(c: Caption, op: EditWordText) -> Caption:
    si, wi = _word_pos(c, op.word_id)
    seg = c.segments[si]
    words = list(seg.words)
    words[wi] = words[wi].model_copy(update={"text": op.text})
    return _with_segments(c, _replaced(c, si, [seg.model_copy(update={"words": words})]))


def _replaced(c: Caption, index: int, new: list[Segment], count: int = 1) -> list[Segment]:
    return [*c.segments[:index], *new, *c.segments[index + count :]]


def _split(c: Caption, op: SplitSegment) -> Caption:
    si = _seg_index(c, op.segment_id)
    seg = c.segments[si]
    cut = next((i for i, w in enumerate(seg.words) if w.id == op.before_word_id), None)
    if cut is None or cut == 0:
        raise EditError("split needs a word that is not first in the segment")
    left, right = seg.words[:cut], seg.words[cut:]
    first = seg.model_copy(update={"end": left[-1].end, "words": left})
    second = seg.model_copy(
        update={"id": f"{seg.id}_{op.before_word_id}", "start": right[0].start, "words": right}
    )
    return _with_segments(c, _replaced(c, si, [first, second]))


def _merge(c: Caption, op: MergeSegments) -> Caption:
    si = _seg_index(c, op.segment_id)
    if si + 1 >= len(c.segments):
        raise EditError("no segment follows to merge with")
    a, b = c.segments[si], c.segments[si + 1]
    words: list[Word] = [*a.words, *b.words]
    status = a.status if a.status == b.status else "flagged"
    merged = a.model_copy(
        update={
            "end": b.end,
            "words": words,
            "status": status,
            "confidence": min(a.confidence, b.confidence),
        }
    )
    return _with_segments(c, _replaced(c, si, [merged], count=2))


def _retime(c: Caption, op: RetimeWord) -> Caption:
    si, wi = _word_pos(c, op.word_id)
    seg = c.segments[si]
    words = list(seg.words)
    words[wi] = words[wi].model_copy(update={"start": op.start, "end": op.end})
    return _with_segments(c, _replaced(c, si, [seg.model_copy(update={"words": words})]))


def _set_style(c: Caption, op: SetStyle) -> Caption:
    if op.style_id not in c.styles:
        raise EditError(f"unknown style {op.style_id!r}")
    si = _seg_index(c, op.segment_id)
    seg = c.segments[si].model_copy(update={"style_id": op.style_id})
    return _with_segments(c, _replaced(c, si, [seg]))


def _op_span(c: Caption, op: Edit) -> TimeRange:
    """Time span of the segments an op touches, measured before the op runs."""
    match op:
        case EditWordText() | RetimeWord():
            return _span(c.segments[_word_pos(c, op.word_id)[0]])
        case SplitSegment() | SetStyle():
            return _span(c.segments[_seg_index(c, op.segment_id)])
        case MergeSegments():
            si = _seg_index(c, op.segment_id)
            if si + 1 >= len(c.segments):
                raise EditError("no segment follows to merge with")
            return _span(c.segments[si]).union(_span(c.segments[si + 1]))


def _run_op(c: Caption, op: Edit) -> Caption:
    try:
        match op:
            case EditWordText():
                return _edit_word_text(c, op)
            case SplitSegment():
                return _split(c, op)
            case MergeSegments():
                return _merge(c, op)
            case RetimeWord():
                return _retime(c, op)
            case SetStyle():
                return _set_style(c, op)
    except ValidationError as exc:
        raise EditError(f"edit breaks a caption invariant: {exc.errors()[0]['msg']}") from exc


def _check_revision(c: Caption, base_revision: int) -> None:
    if base_revision != c.revision:
        raise StaleRevisionError(f"base revision {base_revision} != current {c.revision}")


def _bump(c: Caption) -> Caption:
    return c.model_copy(update={"revision": c.revision + 1})


# --- public API -----------------------------------------------------------------------


def apply_edit(c: Caption, edit: Edit, base_revision: int) -> Caption:
    _check_revision(c, base_revision)
    return _bump(_run_op(c, edit))


def undo(before: Caption, current: Caption) -> Caption:
    """Restore the content of `before`. The revision still rises, so history stays linear."""
    return before.model_copy(update={"revision": current.revision + 1})


def _run_ops(c: Caption, ops: list[Edit]) -> tuple[Caption, TimeRange]:
    if not ops:
        raise EditError("a diff needs at least one op")
    touched: TimeRange | None = None
    for op in ops:
        span = _op_span(c, op)
        touched = span if touched is None else touched.union(span)
        c = _run_op(c, op)
    assert touched is not None
    return c, touched


def make_diff(c: Caption, ops: list[Edit]) -> Diff:
    """Propose ops against `c`. Nothing is committed."""
    _, touched = _run_ops(c, ops)
    return Diff(base_revision=c.revision, ops=ops, touched=touched)


def apply_diff(c: Caption, diff: Diff, allowed: TimeRange | None = None) -> Caption:
    """Commit a diff as one new revision.

    The touched range is recomputed from the ops, never trusted from the diff.
    """
    _check_revision(c, diff.base_revision)
    result, touched = _run_ops(c, diff.ops)
    if allowed is not None and not allowed.contains(touched):
        raise EditError("diff touches captions outside the allowed range")
    return _bump(result)
