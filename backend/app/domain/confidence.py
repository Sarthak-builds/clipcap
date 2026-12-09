"""Low-confidence marking (FR-11). Pure functions.

A segment under the threshold gets status `flagged`, so the editor can show it.
The default is a tunable setting, not a measured result.
"""

from app.domain.caption import Segment

DEFAULT_THRESHOLD = 0.6


def is_low(segment: Segment, threshold: float = DEFAULT_THRESHOLD) -> bool:
    return segment.confidence < threshold


def mark_low_confidence(
    segments: list[Segment], threshold: float = DEFAULT_THRESHOLD
) -> list[Segment]:
    """Flag `ok` segments under `threshold`. `fallback` stays: raw text is the stronger signal."""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")
    return [
        s.model_copy(update={"status": "flagged"})
        if s.status == "ok" and is_low(s, threshold)
        else s
        for s in segments
    ]
