import pytest

from app.domain.caption import Caption, Segment, Style, Video, Word
from app.domain.edits import (
    Diff,
    Edit,
    EditError,
    EditWordText,
    MergeSegments,
    RetimeWord,
    SetStyle,
    SplitSegment,
    StaleRevisionError,
    TimeRange,
    apply_diff,
    apply_edit,
    make_diff,
    undo,
)


def _caption(revision: int = 3) -> Caption:
    s0 = Segment(
        id="s0",
        start=0.0,
        end=2.0,
        words=[
            Word(id="a", text="namaste", start=0.0, end=0.5),
            Word(id="b", text="dosto", start=0.6, end=1.0),
            Word(id="c", text="kaise", start=1.2, end=1.8),
        ],
    )
    s1 = Segment(id="s1", start=5.0, end=6.0, words=[Word(id="d", text="ho", start=5.0, end=5.5)])
    return Caption(
        project_id="p",
        video=Video(path="v.mp4", duration_s=10),
        language="hi",
        script="romanized",
        segments=[s0, s1],
        styles={"default": Style(), "big": Style(size=96)},
        revision=revision,
    )


def _texts(c: Caption) -> list[str]:
    return [s.text for s in c.segments]


def test_edit_when_applied_raises_revision_by_one_and_keeps_input() -> None:
    c = _caption()
    out = apply_edit(c, EditWordText(word_id="a", text="Namaste"), base_revision=3)
    assert out.revision == 4
    assert _texts(out)[0] == "Namaste dosto kaise"
    assert _texts(c)[0] == "namaste dosto kaise"
    assert c.revision == 3


def test_edit_when_stale_revision_rejected() -> None:
    with pytest.raises(StaleRevisionError):
        apply_edit(_caption(3), EditWordText(word_id="a", text="x"), base_revision=2)


def test_edit_when_word_unknown_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit(_caption(), EditWordText(word_id="zz", text="x"), base_revision=3)


def test_undo_when_edit_applied_restores_text() -> None:
    c = _caption()
    edited = apply_edit(c, EditWordText(word_id="a", text="X"), base_revision=3)
    restored = undo(c, edited)
    assert _texts(restored) == _texts(c)
    assert restored.revision == edited.revision + 1


def test_split_when_at_word_makes_two_segments_with_inside_times() -> None:
    out = apply_edit(_caption(), SplitSegment(segment_id="s0", before_word_id="c"), base_revision=3)
    assert _texts(out)[:2] == ["namaste dosto", "kaise"]
    first, second = out.segments[0], out.segments[1]
    assert first.end <= second.start
    assert first.end == 1.0 and second.start == 1.2 and second.end == 2.0
    assert out.revision == 4


def test_split_when_at_first_word_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit(_caption(), SplitSegment(segment_id="s0", before_word_id="a"), base_revision=3)


def test_merge_when_next_segment_joins_words_and_span() -> None:
    out = apply_edit(_caption(), MergeSegments(segment_id="s0"), base_revision=3)
    assert len(out.segments) == 1
    assert out.segments[0].text == "namaste dosto kaise ho"
    assert (out.segments[0].start, out.segments[0].end) == (0.0, 6.0)


def test_merge_when_last_segment_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit(_caption(), MergeSegments(segment_id="s1"), base_revision=3)


def test_retime_when_inside_segment_changes_times() -> None:
    out = apply_edit(_caption(), RetimeWord(word_id="b", start=0.7, end=1.1), base_revision=3)
    assert (out.segments[0].words[1].start, out.segments[0].words[1].end) == (0.7, 1.1)


def test_retime_when_outside_segment_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit(_caption(), RetimeWord(word_id="c", start=1.2, end=2.5), base_revision=3)


def test_set_style_when_known_changes_segment_style() -> None:
    out = apply_edit(_caption(), SetStyle(segment_id="s1", style_id="big"), base_revision=3)
    assert out.segments[1].style_id == "big"


def test_set_style_when_unknown_rejected() -> None:
    with pytest.raises(EditError):
        apply_edit(_caption(), SetStyle(segment_id="s1", style_id="nope"), base_revision=3)


def test_diff_when_applied_bumps_revision_once_for_all_ops() -> None:
    c = _caption()
    ops: list[Edit] = [EditWordText(word_id="a", text="A"), EditWordText(word_id="d", text="D")]
    out = apply_diff(c, make_diff(c, ops))
    assert out.revision == 4
    assert out.segments[0].words[0].text == "A" and out.segments[1].words[0].text == "D"


def test_make_diff_when_ops_given_reports_touched_range() -> None:
    c = _caption()
    diff = make_diff(c, [EditWordText(word_id="d", text="D")])
    assert diff.base_revision == 3
    assert diff.touched == TimeRange(start=5.0, end=6.0)


def test_diff_when_stale_revision_rejected() -> None:
    c = _caption()
    diff = make_diff(c, [EditWordText(word_id="a", text="A")])
    newer = apply_edit(c, EditWordText(word_id="b", text="B"), base_revision=3)
    with pytest.raises(StaleRevisionError):
        apply_diff(newer, diff)


def test_diff_when_edit_outside_allowed_range_rejected() -> None:
    c = _caption()
    diff = make_diff(c, [EditWordText(word_id="d", text="D")])
    with pytest.raises(EditError):
        apply_diff(c, diff, allowed=TimeRange(start=0.0, end=3.0))


def test_diff_when_forged_touched_range_still_checked_against_real_ops() -> None:
    c = _caption()
    real = make_diff(c, [EditWordText(word_id="d", text="D")])
    forged = Diff(base_revision=3, ops=real.ops, touched=TimeRange(start=0.0, end=1.0))
    with pytest.raises(EditError):
        apply_diff(c, forged, allowed=TimeRange(start=0.0, end=3.0))


def test_diff_when_inside_allowed_range_applies() -> None:
    c = _caption()
    diff = make_diff(c, [EditWordText(word_id="a", text="A")])
    out = apply_diff(c, diff, allowed=TimeRange(start=0.0, end=3.0))
    assert out.revision == 4


def test_diff_when_retime_moves_outside_allowed_range_rejected() -> None:
    c = _caption()
    diff = make_diff(c, [MergeSegments(segment_id="s0")])
    with pytest.raises(EditError):
        apply_diff(c, diff, allowed=TimeRange(start=0.0, end=3.0))
