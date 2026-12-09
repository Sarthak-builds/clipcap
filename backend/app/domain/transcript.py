"""Transcript: raw ASR output shared by adapters, cleanup and Caption JSON builders."""

from typing import Literal

from pydantic import BaseModel, model_validator

Lang = Literal["hi", "en", "auto-hinglish"]


class TranscriptWord(BaseModel):
    text: str
    start: float
    end: float
    conf: float = 1.0
    lang: str | None = None

    @model_validator(mode="after")
    def _start_before_end(self) -> "TranscriptWord":
        if not self.start < self.end:
            raise ValueError("word start must be before end")
        return self


class TranscriptSegment(BaseModel):
    start: float
    end: float
    words: list[TranscriptWord]

    @model_validator(mode="after")
    def _words_monotonic_and_inside(self) -> "TranscriptSegment":
        prev_end = self.start
        for w in self.words:
            if w.start < prev_end or w.end > self.end:
                raise ValueError("words must be monotonic and inside the segment")
            prev_end = w.end
        return self


class Transcript(BaseModel):
    language: Lang
    segments: list[TranscriptSegment]
