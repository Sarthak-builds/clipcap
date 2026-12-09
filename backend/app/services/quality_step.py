"""Quality loop as a pipeline step (spec 08 inside spec 05b).

The pipeline already paid for ASR in the `transcribe` step. The loop gets that stored
transcript as its primary result, so a run never pays twice for the same audio.
Retry transcribers are chosen by the caller, so the hosted opt-in rule still holds.
"""

from collections.abc import Callable
from pathlib import Path

from app.adapters.llm import Llm, TokenBudget
from app.domain.caption import Caption, Video
from app.domain.transcript import Lang, Transcript
from app.services.quality_loop import (
    InMemoryTracer,
    LoopConfig,
    LoopDeps,
    RetryPlan,
    Tracer,
    run_quality_loop,
)
from app.store.base import ProjectRecord


class _StoredTranscript:
    def __init__(self, transcript: Transcript) -> None:
        self._transcript = transcript

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        return self._transcript


class LoopQualityStep:
    def __init__(
        self,
        llm_for: Callable[[TokenBudget], Llm],
        retries: Callable[[ProjectRecord], list[RetryPlan]],
        token_cap: int,
        tracer: Tracer | None = None,
        cfg: LoopConfig | None = None,
    ) -> None:
        self._llm_for = llm_for
        self._retries = retries
        self._token_cap = token_cap
        self._tracer: Tracer = tracer or InMemoryTracer()
        self._cfg = cfg or LoopConfig()

    def build(self, transcript: Transcript, wav: Path, rec: ProjectRecord, video: Video) -> Caption:
        budget = TokenBudget(self._token_cap)
        deps = LoopDeps(
            primary=_StoredTranscript(transcript),
            retries=self._retries(rec),
            llm=self._llm_for(budget),
            budget=budget,
            tracer=self._tracer,
            wav=wav,
            language=rec.language,
            project_id=rec.id,
            video=video,
            script="romanized",
            cfg=self._cfg,
        )
        return run_quality_loop(deps).caption
