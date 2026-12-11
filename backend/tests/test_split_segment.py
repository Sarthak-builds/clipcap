from app.domain.split import split_segment
from app.domain.transcript import TranscriptSegment, TranscriptWord


def _seg(words: list[tuple[str, float, float]]) -> TranscriptSegment:
    ws = [TranscriptWord(text=t, start=s, end=e) for t, s, e in words]
    return TranscriptSegment(start=ws[0].start, end=ws[-1].end, words=ws)


def test_split_segment_returns_same_segment_when_short() -> None:
    seg = _seg([("kya", 0.0, 0.3), ("haal", 0.3, 0.6), ("hai", 0.6, 0.9)])

    assert split_segment(seg) == [seg]


def test_split_segment_breaks_after_sentence_end_when_enough_words_before_it() -> None:
    seg = _seg(
        [
            ("Aap", 0.0, 0.2),
            ("kaise", 0.2, 0.4),
            ("hain?", 0.4, 0.6),
            ("Main", 0.6, 0.8),
            ("theek", 0.8, 1.0),
            ("hoon.", 1.0, 1.2),
        ]
    )

    parts = split_segment(seg)

    assert [[w.text for w in p.words] for p in parts] == [
        ["Aap", "kaise", "hain?"],
        ["Main", "theek", "hoon."],
    ]


def test_split_segment_breaks_at_a_long_pause_when_chunk_is_big_enough() -> None:
    seg = _seg(
        [("ek", 0.0, 0.2), ("do", 0.2, 0.4), ("teen", 0.4, 0.6), ("char", 0.6, 0.8)]
        + [("paanch", 2.0, 2.2), ("chhe", 2.2, 2.4)]
    )

    parts = split_segment(seg, pause_s=0.5, min_words=3)

    assert [len(p.words) for p in parts] == [4, 2]


def test_split_segment_breaks_when_chunk_exceeds_max_words() -> None:
    seg = _seg([(f"w{i}", round(i * 0.2, 2), round(i * 0.2 + 0.2, 2)) for i in range(30)])

    parts = split_segment(seg, max_words=12)

    assert all(len(p.words) <= 12 for p in parts)
    assert sum(len(p.words) for p in parts) == 30


def test_split_segment_keeps_every_word_and_timing_unchanged() -> None:
    seg = _seg([(f"w{i}.", round(i * 0.3, 2), round(i * 0.3 + 0.25, 2)) for i in range(20)])

    parts = split_segment(seg)

    flat = [w for p in parts for w in p.words]
    assert flat == seg.words
    assert all(p.start == p.words[0].start and p.end == p.words[-1].end for p in parts)
