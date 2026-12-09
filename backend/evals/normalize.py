"""Text normalization for WER (architecture §11)."""

import re

# Apostrophes join the word ("don't" -> "dont"); other punctuation splits words.
_APOSTROPHES = re.compile(r"['’`]")
_NON_WORD = re.compile(r"[^\w]+")


def normalize(text: str) -> list[str]:
    """Lowercase, drop punctuation, return the word list."""
    cleaned = _APOSTROPHES.sub("", text.lower())
    cleaned = _NON_WORD.sub(" ", cleaned.replace("_", " "))
    return cleaned.split()
