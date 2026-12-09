import pytest
from pydantic import ValidationError

from app.domain.transcript import TranscriptSegment, TranscriptWord


def test_word_rejected_when_start_not_before_end() -> None:
    with pytest.raises(ValidationError):
        TranscriptWord(text="hai", start=1.0, end=1.0)


def test_segment_rejected_when_words_not_monotonic() -> None:
    a = TranscriptWord(text="kya", start=0.5, end=0.9)
    b = TranscriptWord(text="haal", start=0.4, end=0.8)
    with pytest.raises(ValidationError):
        TranscriptSegment(start=0.0, end=2.0, words=[a, b])
