from pathlib import Path

from app.adapters.transcriber.base import FakeTranscriber, Transcriber
from app.domain.transcript import Transcript, TranscriptSegment, TranscriptWord


def make_transcript() -> Transcript:
    word = TranscriptWord(text="namaste", start=0.0, end=0.5, conf=0.9)
    return Transcript(language="hi", segments=[TranscriptSegment(start=0.0, end=0.5, words=[word])])


def test_fake_transcribe_when_called_returns_canned_transcript_and_records_call() -> None:
    fake = FakeTranscriber(make_transcript())
    transcriber: Transcriber = fake

    result = transcriber.transcribe(Path("a.wav"), "hi")

    assert result == make_transcript()
    assert fake.calls == [(Path("a.wav"), "hi")]
