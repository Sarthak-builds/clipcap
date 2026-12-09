import pytest

from app.domain.caption import Word
from app.domain.trim import TrimConfig, default_fillers, trim_ranges


def _words(spec: list[tuple[str, float, float]]) -> list[Word]:
    return [Word(id=f"w{i}", text=t, start=s, end=e) for i, (t, s, e) in enumerate(spec)]


def test_trim_when_gap_over_600ms_cuts_with_100ms_buffer() -> None:
    words = _words([("hello", 0.0, 0.5), ("world", 1.5, 2.0)])  # gap 1.0 s
    assert trim_ranges(words, 0.0, 2.0) == [(0.0, 0.6), (1.4, 2.0)]


def test_trim_when_gap_under_threshold_keeps_all() -> None:
    words = _words([("hello", 0.0, 0.5), ("world", 1.0, 1.5)])  # gap 0.5 s
    assert trim_ranges(words, 0.0, 1.5) == [(0.0, 1.5)]


def test_trim_when_gap_exactly_600ms_keeps_all() -> None:
    words = _words([("hello", 0.0, 0.5), ("world", 1.1, 1.6)])
    assert trim_ranges(words, 0.0, 1.6) == [(0.0, 1.6)]


def test_trim_when_filler_between_words_cuts_filler() -> None:
    words = _words([("so", 0.0, 0.3), ("umm", 0.4, 0.9), ("yes", 1.0, 1.3)])
    assert trim_ranges(words, 0.0, 1.3) == [(0.0, 0.4), (0.9, 1.3)]


def test_trim_when_hindi_filler_cuts_filler() -> None:
    words = _words([("so", 0.0, 0.3), ("हम्म", 0.4, 0.9), ("yes", 1.0, 1.3)])
    assert len(trim_ranges(words, 0.0, 1.3)) == 2


def test_trim_when_filler_has_no_room_for_buffers_keeps_it() -> None:
    words = _words([("so", 0.0, 0.3), ("uh", 0.31, 0.4), ("yes", 0.41, 0.8)])
    assert trim_ranges(words, 0.0, 0.8) == [(0.0, 0.8)]


def test_trim_when_leading_and_trailing_silence_cuts_them() -> None:
    words = _words([("hi", 2.0, 2.5)])
    assert trim_ranges(words, 0.0, 5.0) == [(1.9, 2.6)]


def test_trim_when_no_words_returns_empty() -> None:
    assert trim_ranges([], 0.0, 5.0) == []


def test_trim_when_config_changes_threshold_uses_it() -> None:
    words = _words([("a", 0.0, 0.5), ("b", 1.0, 1.5)])
    cfg = TrimConfig(silence_s=0.3, buffer_s=0.1)
    assert trim_ranges(words, 0.0, 1.5, cfg) == [(0.0, 0.6), (0.9, 1.5)]


@pytest.mark.parametrize("gap", [0.7, 1.0, 2.5])
def test_trim_never_cuts_inside_a_word(gap: float) -> None:
    words = _words(
        [("a", 0.0, 0.5), ("um", 0.5 + gap / 2, 1.0 + gap / 2), ("b", 1.0 + gap, 1.5 + gap)]
    )
    keeps = trim_ranges(words, 0.0, 1.5 + gap)
    kept_words = [w for w in words if w.text not in default_fillers()]
    for w in kept_words:
        assert any(k0 <= w.start and w.end <= k1 for k0, k1 in keeps)


def test_trim_when_trailing_filler_cuts_it() -> None:
    words = _words([("yes", 0.0, 0.5), ("uh", 0.6, 0.9)])
    assert trim_ranges(words, 0.0, 1.0) == [(0.0, 0.6)]
