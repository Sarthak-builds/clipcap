"""Transcriber Protocol (ADR 0004): every ASR backend implements this one interface."""

from pathlib import Path
from typing import Protocol

from app.domain.transcript import Lang, Transcript


class Transcriber(Protocol):
    def transcribe(self, wav: Path, language: Lang) -> Transcript: ...


class HostedAsrNotEnabledError(RuntimeError):
    """Raised when a hosted adapter is used without the per-project opt-in (ADR 0004)."""


class FakeTranscriber:
    """Returns a canned Transcript and records calls. For tests only."""

    def __init__(self, transcript: Transcript) -> None:
        self._transcript = transcript
        self.calls: list[tuple[Path, Lang]] = []

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        self.calls.append((wav, language))
        return self._transcript
