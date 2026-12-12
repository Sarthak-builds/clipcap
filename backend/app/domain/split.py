"""Split a long ASR segment into caption-sized pieces. Words and times never change.

Whisper with a silence filter returns long segments (30 s windows). One editor row with
80 words is unusable, and per-segment cleanup works better on short text.
"""

from app.domain.transcript import TranscriptSegment, TranscriptWord

SENTENCE_END = (".", "?", "!", "।")  # the last one is the Devanagari danda


def _piece(words: list[TranscriptWord]) -> TranscriptSegment:
    return TranscriptSegment(start=words[0].start, end=words[-1].end, words=list(words))


def _breaks_before(
    chunk: list[TranscriptWord],
    word: TranscriptWord,
    *,
    max_words: int,
    max_seconds: float,
    pause_s: float,
    min_words: int,
) -> bool:
    if not chunk:
        return False
    if len(chunk) >= max_words or word.end - chunk[0].start > max_seconds:
        return True
    if len(chunk) < min_words:
        return False
    return chunk[-1].text.endswith(SENTENCE_END) or word.start - chunk[-1].end >= pause_s


def split_segment(
    seg: TranscriptSegment,
    *,
    max_words: int = 12,
    max_seconds: float = 6.0,
    pause_s: float = 0.4,
    min_words: int = 3,
) -> list[TranscriptSegment]:
    """Break at sentence ends and pauses, and cap length by words and seconds."""
    pieces: list[list[TranscriptWord]] = []
    chunk: list[TranscriptWord] = []
    for word in seg.words:
        if _breaks_before(
            chunk,
            word,
            max_words=max_words,
            max_seconds=max_seconds,
            pause_s=pause_s,
            min_words=min_words,
        ):
            pieces.append(chunk)
            chunk = []
        chunk.append(word)
    if chunk:
        pieces.append(chunk)
    if len(pieces) <= 1:
        return [seg]
    return [_piece(p) for p in pieces]


def _norm(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def collapse_repeats(seg: TranscriptSegment, *, max_run: int = 2) -> TranscriptSegment:
    """Collapse a run of the same word longer than max_run to one word (Whisper loop glitch).

    Two in a row is normal speech ("bahut bahut"). Segment bounds stay the same.
    """
    runs: list[list[TranscriptWord]] = []
    for word in seg.words:
        key = _norm(word.text)
        if runs and key and _norm(runs[-1][0].text) == key:
            runs[-1].append(word)
        else:
            runs.append([word])
    kept = [w for run in runs for w in (run[:1] if len(run) > max_run else run)]
    return TranscriptSegment(start=seg.start, end=seg.end, words=kept)
