"""Cleanup service (ADR 0003): Claude fixes spelling and script, the verifier gates it.

Spoken text is untrusted data. It goes into a delimited DATA block and the system
prompt says to ignore instructions inside it. The model output is never executed.
"""

import json
from functools import cache
from importlib import resources

from app.adapters.llm.base import Llm, LlmError
from app.domain.caption import Caption, GlossaryEntry, Script, Segment, Video, from_transcript
from app.domain.transcript import Transcript
from app.domain.verifier import verify

MAX_ATTEMPTS = 2  # first try + one retry


@cache
def _prompt(name: str) -> str:
    return resources.files("app.prompts").joinpath(name).read_text(encoding="utf-8")


def _render_data(words: list[str]) -> str:
    # Escape "<" so spoken text cannot close the DATA block.
    return json.dumps(words, ensure_ascii=False).replace("<", "\\u003c")


def _unfence(reply: str) -> str:
    """Gemini wraps JSON in a markdown fence even when told not to: strip it."""
    text = reply.strip()
    if text.startswith("```"):
        _, _, text = text.partition(chr(10))  # drop the opening fence line
        text = text.removesuffix("```").strip()
    return text


def _parse(reply: str) -> list[str] | None:
    try:
        raw = json.loads(_unfence(reply))
    except json.JSONDecodeError:
        return None
    if not isinstance(raw, list) or not all(isinstance(t, str) for t in raw):  # pyright: ignore[reportUnknownVariableType]
        return None
    texts: list[str] = raw  # pyright: ignore[reportUnknownVariableType]
    if any(not t.strip() or len(t.split()) != 1 for t in texts):
        return None
    return texts


def _candidate(seg: Segment, texts: list[str] | None) -> Segment | None:
    if texts is None or len(texts) != len(seg.words):
        return None
    words = [w.model_copy(update={"text": t}) for w, t in zip(seg.words, texts, strict=True)]
    return seg.model_copy(update={"words": words})


def cleanup_segment(
    seg: Segment, script: Script, glossary: list[GlossaryEntry], llm: Llm
) -> Segment:
    """Return the cleaned segment, or the raw one with status `fallback`."""
    return cleanup_segment_counted(seg, script, glossary, llm)[0]


def cleanup_segment_counted(
    seg: Segment, script: Script, glossary: list[GlossaryEntry], llm: Llm
) -> tuple[Segment, int]:
    """Like `cleanup_segment`, also return how many replies the verifier rejected."""
    system = _prompt("cleanup_system.txt").format(
        script=script, glossary=", ".join(g.term for g in glossary) or "(none)"
    )
    base = _prompt("cleanup_user.txt").format(data=_render_data([w.text for w in seg.words]))
    user = base
    rejected = 0
    for _ in range(MAX_ATTEMPTS):
        try:
            reply = llm.complete(system, user)
        except LlmError:
            # Provider down or rate limited: keep the raw ASR text and flag it (ADR 0003).
            rejected += 1
            return seg.model_copy(update={"status": "fallback"}), rejected
        cand = _candidate(seg, _parse(reply))
        result = verify(seg, cand, glossary, script) if cand else None
        if cand and result and result.ok:
            return cand, rejected
        rejected += 1
        found = ", ".join(result.violations) if result else "word_count"
        user = base + _prompt("cleanup_retry.txt").format(violations=found, count=len(seg.words))
    return seg.model_copy(update={"status": "fallback"}), rejected


def cleanup_caption(caption: Caption, llm: Llm) -> Caption:
    segments = [cleanup_segment(s, caption.script, caption.glossary, llm) for s in caption.segments]
    return caption.model_copy(update={"segments": segments})


class LlmCleaner:
    """Pipeline `Cleaner` adapter: runs verifier-gated cleanup on a raw Transcript.

    Only word text can change. Timing, confidence and language stay from the raw ASR.
    """

    def __init__(self, llm: Llm, script: Script = "romanized") -> None:
        self._llm = llm
        self._script: Script = script

    def clean(self, transcript: Transcript) -> Transcript:
        end = max((s.end for s in transcript.segments), default=1.0)
        # The Video is a stand-in: cleanup never reads it, but Caption requires one.
        caption = from_transcript(
            transcript, "cleanup", Video(path="", duration_s=end), self._script
        )
        cleaned = cleanup_caption(caption, self._llm)
        segments = [
            ts.model_copy(
                update={
                    "words": [
                        tw.model_copy(update={"text": cw.text})
                        for tw, cw in zip(ts.words, cs.words, strict=True)
                    ]
                }
            )
            for ts, cs in zip(transcript.segments, cleaned.segments, strict=True)
        ]
        return transcript.model_copy(update={"segments": segments})
