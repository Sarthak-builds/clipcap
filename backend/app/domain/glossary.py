"""Per-creator glossary matching (FR-15). Pure functions."""

import re

from app.domain.caption import GlossaryEntry

_EDGE = re.compile(r"^\W+|\W+$")


def norm(text: str) -> str:
    """Lowercase and strip edge punctuation, so 'ClipForge,' matches 'clipforge'."""
    return _EDGE.sub("", text).casefold()


def match_term(word: str, glossary: list[GlossaryEntry]) -> GlossaryEntry | None:
    """Return the entry whose term or variant equals `word`, else None."""
    key = norm(word)
    for entry in glossary:
        if key == norm(entry.term) or key in {norm(v) for v in entry.variants}:
            return entry
    return None
