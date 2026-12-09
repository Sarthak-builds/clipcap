"""Fakes shared by pipeline and API tests. No mocks (CLAUDE.md §8)."""

from pathlib import Path

from app.adapters.media import AudioChunk
from app.domain.transcript import Lang, Transcript, TranscriptSegment, TranscriptWord


class FakeMediaTool:
    def __init__(self, duration_s: float = 10.0) -> None:
        self.duration_s = duration_s
        self.extract_calls = 0

    def extract_audio(self, src: Path, dst: Path) -> Path:
        self.extract_calls += 1
        dst.write_bytes(b"RIFFfake")
        return dst

    def probe_duration(self, path: Path) -> float:
        return self.duration_s

    def chunk_audio(
        self, wav: Path, out_dir: Path, max_s: float, overlap_s: float
    ) -> list[AudioChunk]:
        return []


def make_transcript(language: Lang = "hi") -> Transcript:
    words = [
        TranscriptWord(text="namaste", start=0.0, end=0.5),
        TranscriptWord(text="dosto", start=0.6, end=1.0),
    ]
    return Transcript(
        language=language, segments=[TranscriptSegment(start=0.0, end=1.0, words=words)]
    )


class FlakyTranscriber:
    """Fails `failures` times, then returns a canned transcript."""

    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        self.calls += 1
        if self.calls <= self.failures:
            raise RuntimeError("asr down")
        return make_transcript(language)
