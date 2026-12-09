from app.domain.caption import Caption, Segment, Video, Word
from app.domain.segmentation import Limits, segment, segment_reel


def _caption(words: list[tuple[str, float, float]]) -> Caption:
    ws = [Word(id=f"w{i}", text=t, start=s, end=e) for i, (t, s, e) in enumerate(words)]
    seg = Segment(id="s0", start=ws[0].start, end=ws[-1].end, words=ws)
    return Caption(
        project_id="p",
        video=Video(path="v.mp4", duration_s=100),
        language="en",
        script="romanized",
        segments=[seg],
    )


def _timed(texts: list[str], step: float = 0.3, gap: float = 0.0) -> list[tuple[str, float, float]]:
    out: list[tuple[str, float, float]] = []
    t = 0.0
    for x in texts:
        out.append((x, t, t + step))
        t += step + gap
    return out


def test_line_when_over_42_chars_splits() -> None:
    cap = _caption(_timed(["abcdefgh"] * 7))  # 7 words * 8 + 6 spaces = 62 chars
    (line,) = segment(cap, Limits())
    assert len(line.lines) == 2
    assert all(len(x) <= 42 for x in line.lines)


def test_line_when_over_two_lines_makes_new_caption_line() -> None:
    cap = _caption(_timed(["abcdefgh"] * 14))  # 125 chars > 2 * 42
    out = segment(cap, Limits())
    assert len(out) >= 2
    assert all(len(x.lines) <= 2 and all(len(ln) <= 42 for ln in x.lines) for x in out)


def test_line_when_pause_over_300ms_breaks() -> None:
    words = [("ek", 0.0, 0.3), ("do", 0.31, 0.6), ("teen", 1.0, 1.3), ("char", 1.31, 1.6)]
    out = segment(_caption(words), Limits())
    assert [x.text for x in out] == ["ek do", "teen char"]


def test_line_when_pause_exactly_300ms_stays_joined() -> None:
    words = [("ek", 0.0, 0.3), ("do", 0.6, 0.9)]
    assert len(segment(_caption(words), Limits())) == 1


def test_line_when_duration_over_6s_breaks() -> None:
    cap = _caption(_timed(["go"] * 10, step=1.0))  # 10 s, no pauses
    out = segment(cap, Limits())
    assert len(out) >= 2
    assert all(x.end - x.start <= 6.0 for x in out)


def test_segment_when_words_present_keeps_all_words_in_order() -> None:
    cap = _caption(_timed([f"w{i}" for i in range(30)]))
    out = segment(cap, Limits())
    ids = [i for x in out for i in x.word_ids]
    assert ids == [f"w{i}" for i in range(30)]


def test_segment_when_empty_words_returns_nothing() -> None:
    cap = _caption(_timed(["a"]))
    empty = cap.segments[0].model_copy(update={"words": []})
    assert segment(cap.model_copy(update={"segments": [empty]}), Limits()) == []


def test_line_when_single_word_over_limit_kept_whole() -> None:
    out = segment(_caption([("x" * 50, 0.0, 1.0)]), Limits())
    assert out[0].lines == ["x" * 50]


def test_reel_when_many_words_groups_at_most_three() -> None:
    cap = _caption(_timed([f"w{i}" for i in range(7)]))
    out = segment_reel(cap, Limits())
    assert [len(x.word_ids) for x in out] == [3, 3, 1]
    assert all(len(x.lines) == 1 for x in out)


def test_reel_when_pause_over_300ms_breaks_group() -> None:
    words = [("a", 0.0, 0.2), ("b", 0.9, 1.1), ("c", 1.2, 1.4)]
    out = segment_reel(_caption(words), Limits())
    assert [x.text for x in out] == ["a", "b c"]
