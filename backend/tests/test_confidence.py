import pytest

from app.domain.caption import Segment, Word
from app.domain.confidence import mark_low_confidence


def _seg(sid: str, confidence: float, status: str = "ok") -> Segment:
    words = [Word(id=f"{sid}w0", text="hi", start=0.0, end=0.5, conf=confidence)]
    return Segment(
        id=sid,
        start=0.0,
        end=1.0,
        confidence=confidence,
        status=status,  # pyright: ignore[reportArgumentType]
        words=words,
    )


def test_mark_when_confidence_below_threshold_sets_flagged() -> None:
    out = mark_low_confidence([_seg("a", 0.4), _seg("b", 0.9)], threshold=0.6)
    assert [s.status for s in out] == ["flagged", "ok"]


def test_mark_when_confidence_equals_threshold_keeps_ok() -> None:
    assert mark_low_confidence([_seg("a", 0.6)], threshold=0.6)[0].status == "ok"


def test_mark_when_fallback_keeps_fallback() -> None:
    assert mark_low_confidence([_seg("a", 0.1, "fallback")], threshold=0.6)[0].status == "fallback"


@pytest.mark.parametrize("bad", [-0.1, 1.1])
def test_mark_when_threshold_out_of_range_raises(bad: float) -> None:
    with pytest.raises(ValueError):
        mark_low_confidence([_seg("a", 0.5)], threshold=bad)
