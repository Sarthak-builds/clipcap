"""Fakes shared by pipeline and API tests. No mocks (CLAUDE.md §8)."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.adapters.media import AudioChunk
from app.domain.transcript import Lang, Transcript, TranscriptSegment, TranscriptWord
from app.services.render.resolution import Fit, Resolution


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


class FakeBurner:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[tuple[Path, str, Path, Resolution, Fit, Path]] = []

    def burn(
        self, src: Path, ass: Path, dst: Path, res: Resolution, fit: Fit, fonts_dir: Path
    ) -> Path:
        if self.fail:
            raise RuntimeError("ffmpeg failed: boom")
        self.calls.append((src, ass.read_text(encoding="utf-8"), dst, res, fit, fonts_dir))
        dst.write_bytes(b"mp4")
        return dst


class FakeSdk:
    """Stands in for the Anthropic SDK client. Replies come from a script."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.models: list[str] = []
        self.messages = self

    def create(self, **kw: Any) -> Any:
        self.models.append(kw["model"])
        block = SimpleNamespace(type="text", text=self.replies.pop(0))
        usage = SimpleNamespace(input_tokens=10, output_tokens=5)
        return SimpleNamespace(content=[block], usage=usage)
