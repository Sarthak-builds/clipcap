"""Caption JSON: the single source of truth for captions (ADR 0001).

Models are frozen. Every change builds a new Caption (see `edits.py`).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.transcript import Lang, Transcript

Script = Literal["romanized", "devanagari"]
Status = Literal["ok", "flagged", "fallback"]

DEFAULT_STYLE_ID = "default"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Video(_Frozen):
    path: str
    duration_s: float = Field(gt=0)


class Word(_Frozen):
    id: str
    text: str
    start: float
    end: float
    conf: float = 1.0
    lang: str | None = None

    @model_validator(mode="after")
    def _start_before_end(self) -> "Word":
        if not self.start < self.end:
            raise ValueError("word start must be before end")
        return self


class Segment(_Frozen):
    id: str
    start: float
    end: float
    confidence: float = 1.0
    status: Status = "ok"
    style_id: str = DEFAULT_STYLE_ID
    words: list[Word]

    @model_validator(mode="after")
    def _words_monotonic_and_inside(self) -> "Segment":
        if not self.start < self.end:
            raise ValueError("segment start must be before end")
        prev_end = self.start
        for w in self.words:
            if w.start < prev_end or w.end > self.end:
                raise ValueError("words must be monotonic and inside the segment")
            prev_end = w.end
        return self

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


class Style(_Frozen):
    font: str = "Inter"
    size: int = 64
    color: str = "#FFFFFF"
    outline: str = "#000000"
    background: str | None = None
    position: Literal["top", "middle", "bottom"] = "bottom"
    highlight: str | None = None
    # With a background box, `outline_width` is the padding of the box (ASS BorderStyle 3).
    outline_width: int = Field(default=4, ge=0)
    shadow: int = Field(default=0, ge=0)


class Clip(_Frozen):
    id: str
    start: float
    end: float
    score: float
    reason: str


class GlossaryEntry(_Frozen):
    term: str
    variants: list[str] = Field(default_factory=lambda: list[str]())


def _default_styles() -> dict[str, Style]:
    return {DEFAULT_STYLE_ID: Style()}


class Caption(_Frozen):
    project_id: str
    video: Video
    language: Lang
    script: Script
    segments: list[Segment]
    styles: dict[str, Style] = Field(default_factory=_default_styles)
    clips: list[Clip] = Field(default_factory=lambda: list[Clip]())
    glossary: list[GlossaryEntry] = Field(default_factory=lambda: list[GlossaryEntry]())
    revision: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _segments_ordered_and_ids_unique(self) -> "Caption":
        prev_end = 0.0
        for s in self.segments:
            if s.start < prev_end:
                raise ValueError("segments must be ordered and not overlap")
            prev_end = s.end
        ids = [s.id for s in self.segments] + [w.id for s in self.segments for w in s.words]
        if len(ids) != len(set(ids)):
            raise ValueError("segment and word ids must be unique")
        for s in self.segments:
            if s.style_id not in self.styles:
                raise ValueError(f"unknown style_id {s.style_id!r}")
        return self


def from_transcript(
    transcript: Transcript,
    project_id: str,
    video: Video,
    script: Script = "romanized",
) -> Caption:
    """Build revision 0 of a Caption. IDs are positional, so output is deterministic."""
    segments: list[Segment] = []
    for si, ts in enumerate(transcript.segments):
        words = [
            Word(id=f"w{si}_{wi}", text=w.text, start=w.start, end=w.end, conf=w.conf, lang=w.lang)
            for wi, w in enumerate(ts.words)
        ]
        confidence = sum(w.conf for w in words) / len(words) if words else 1.0
        segments.append(
            Segment(id=f"s{si}", start=ts.start, end=ts.end, confidence=confidence, words=words)
        )
    return Caption(
        project_id=project_id,
        video=video,
        language=transcript.language,
        script=script,
        segments=segments,
    )
