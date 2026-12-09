"""Word error rate: word-level Levenshtein, variants never count as errors."""

import json
from pathlib import Path


def _canonical_map(variants: dict[str, set[str]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for canonical, spellings in variants.items():
        mapping[canonical] = canonical
        for spelling in spellings:
            mapping[spelling] = canonical
    return mapping


def wer(ref: list[str], hyp: list[str], variants: dict[str, set[str]]) -> float:
    """Return edit distance / len(ref). Empty ref gives 0.0 if hyp is empty, else 1.0."""
    canon = _canonical_map(variants)
    r = [canon.get(w, w) for w in ref]
    h = [canon.get(w, w) for w in hyp]
    if not r:
        return 0.0 if not h else 1.0
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, start=1):
        cur = [i]
        for j, hw in enumerate(h, start=1):
            cost = 0 if rw == hw else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1] / len(r)


def load_variants(path: Path) -> dict[str, set[str]]:
    """Read a variants file: {"canonical": ["spelling", ...]}."""
    raw: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8"))
    return {canonical: set(spellings) for canonical, spellings in raw.items()}
