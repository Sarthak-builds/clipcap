"""Cleanup verifier (ADR 0003): the LLM may change spelling and script only."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domain.caption import GlossaryEntry, Segment
from app.domain.glossary import match_term, norm

Violation = Literal["word_count", "timing", "glossary"]


class VerifyResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    ok: bool
    violations: tuple[Violation, ...] = ()


def verify(before: Segment, after: Segment, glossary: list[GlossaryEntry]) -> VerifyResult:
    """Reject a changed word count, any moved timestamp, or a lost glossary term."""
    violations: list[Violation] = []
    if len(before.words) != len(after.words):
        violations.append("word_count")
    elif _timing_changed(before, after):
        violations.append("timing")
    elif _glossary_lost(before, after, glossary):
        violations.append("glossary")
    return VerifyResult(ok=not violations, violations=tuple(violations))


def _timing_changed(before: Segment, after: Segment) -> bool:
    if (before.id, before.start, before.end) != (after.id, after.start, after.end):
        return True
    return any(
        (b.id, b.start, b.end) != (a.id, a.start, a.end)
        for b, a in zip(before.words, after.words, strict=True)
    )


def _glossary_lost(before: Segment, after: Segment, glossary: list[GlossaryEntry]) -> bool:
    for b, a in zip(before.words, after.words, strict=True):
        entry = match_term(b.text, glossary)
        if entry is None:
            continue
        # Kept as spoken, or normalised to the canonical term: both are fine.
        if norm(a.text) not in {norm(b.text), norm(entry.term)}:
            return True
    return False
