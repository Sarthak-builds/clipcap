import pytest
from pydantic import ValidationError

from app.domain.caption import Caption, Segment, Video, Word, from_transcript
from app.domain.transcript import Transcript, TranscriptSegment, TranscriptWord

VIDEO = Video(path="in.mp4", duration_s=10.0)


def _transcript() -> Transcript:
    words = [
        TranscriptWord(text="namaste", start=0.0, end=0.5, conf=0.9, lang="hi"),
        TranscriptWord(text="dosto", start=0.6, end=1.0, conf=0.7),
    ]
    return Transcript(
        language="auto-hinglish", segments=[TranscriptSegment(start=0.0, end=1.2, words=words)]
    )


def test_caption_when_word_outside_segment_rejected() -> None:
    word = Word(id="w1", text="hi", start=0.0, end=3.0)
    with pytest.raises(ValidationError):
        Segment(id="s1", start=0.0, end=2.0, words=[word])


def test_caption_when_words_overlap_rejected() -> None:
    words = [
        Word(id="w1", text="a", start=0.0, end=1.0),
        Word(id="w2", text="b", start=0.5, end=1.5),
    ]
    with pytest.raises(ValidationError):
        Segment(id="s1", start=0.0, end=2.0, words=words)


def test_caption_when_segments_out_of_order_rejected() -> None:
    a = Segment(id="s1", start=2.0, end=3.0, words=[])
    b = Segment(id="s2", start=0.0, end=1.0, words=[])
    with pytest.raises(ValidationError):
        Caption(project_id="p", video=VIDEO, language="hi", script="romanized", segments=[a, b])


def test_caption_when_duplicate_ids_rejected() -> None:
    a = Segment(id="s1", start=0.0, end=1.0, words=[])
    b = Segment(id="s1", start=1.0, end=2.0, words=[])
    with pytest.raises(ValidationError):
        Caption(project_id="p", video=VIDEO, language="hi", script="romanized", segments=[a, b])


def test_from_transcript_when_valid_keeps_text_times_and_starts_at_revision_zero() -> None:
    cap = from_transcript(_transcript(), project_id="p1", video=VIDEO)
    assert cap.revision == 0
    assert cap.script == "romanized"
    assert cap.language == "auto-hinglish"
    seg = cap.segments[0]
    assert [w.text for w in seg.words] == ["namaste", "dosto"]
    assert [(w.start, w.end) for w in seg.words] == [(0.0, 0.5), (0.6, 1.0)]
    assert seg.confidence == pytest.approx(0.8)
    assert seg.status == "ok"
    assert "default" in cap.styles and seg.style_id == "default"


def test_from_transcript_when_called_twice_gives_same_ids() -> None:
    a = from_transcript(_transcript(), project_id="p1", video=VIDEO)
    b = from_transcript(_transcript(), project_id="p1", video=VIDEO)
    assert a == b
    assert len({w.id for s in a.segments for w in s.words}) == 2
