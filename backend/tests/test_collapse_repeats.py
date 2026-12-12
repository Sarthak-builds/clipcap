from app.domain.split import collapse_repeats
from app.domain.transcript import TranscriptSegment, TranscriptWord


def _seg(texts: list[str]) -> TranscriptSegment:
    ws = [TranscriptWord(text=t, start=i * 0.5, end=i * 0.5 + 0.5) for i, t in enumerate(texts)]
    return TranscriptSegment(start=0.0, end=len(texts) * 0.5, words=ws)


def test_collapse_repeats_keeps_one_word_when_run_is_long() -> None:
    out = collapse_repeats(_seg(["Ye", "Pishkya,", "pishkya", "Pishkya.", "PISHKYA", "hai"]))

    assert [w.text for w in out.words] == ["Ye", "Pishkya,", "hai"]


def test_collapse_repeats_keeps_two_when_run_is_short() -> None:
    out = collapse_repeats(_seg(["bahut", "bahut", "accha"]))

    assert [w.text for w in out.words] == ["bahut", "bahut", "accha"]


def test_collapse_repeats_keeps_segment_bounds() -> None:
    seg = _seg(["a", "a", "a", "a"])

    out = collapse_repeats(seg)

    assert (out.start, out.end) == (seg.start, seg.end)
