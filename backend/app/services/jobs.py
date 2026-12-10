"""Pipeline job assembly: config flags choose the optional steps (spec 05b).

Default is off for cleanup and quality loop, because both call a paid LLM.
Hosted ASR needs the per-project opt-in; the check runs before the job does any work.
"""

import logging
import time
from collections.abc import Callable, Mapping
from typing import Any

from app.adapters.llm import (
    Llm,
    LlmConfigError,
    TokenBudget,
    build_llm,
    model_for,
    resolve_provider,
)
from app.adapters.media import MediaTool
from app.adapters.transcriber.base import HostedAsrNotEnabledError, Transcriber
from app.adapters.transcriber.factory import build_transcriber
from app.adapters.transcriber.hosted import HttpClient
from app.config import Settings
from app.services.cleanup import LlmCleaner
from app.services.pipeline import PipelineDeps, run_pipeline
from app.services.quality_loop import RetryPlan, Tracer
from app.services.quality_step import LoopQualityStep
from app.store.base import ProjectRecord, ProjectStatus, Store
from app.store.media import MediaStore

log = logging.getLogger("clipforge.jobs")
_MAX_ERROR_CHARS = 300


def _retry_plans(transcriber: Transcriber) -> Callable[[ProjectRecord], list[RetryPlan]]:
    def plans(rec: ProjectRecord) -> list[RetryPlan]:
        # One retry with the language hint left open. Same transcriber: it passed the opt-in check.
        return [] if rec.language == "auto-hinglish" else [RetryPlan(transcriber, "auto-hinglish")]

    return plans


def _llm_factory(env: Mapping[str, str], client: Any) -> Callable[[TokenBudget], Llm]:
    if resolve_provider(env) is None:
        raise LlmConfigError("no LLM API key: set GEMINI_API_KEY or ANTHROPIC_API_KEY")
    model_for("cleanup", env)  # fail at start when the model is missing
    return lambda budget: build_llm("cleanup", env, budget, client=client)


def build_pipeline_deps(
    env: Mapping[str, str],
    settings: Settings,
    store: Store,
    media: MediaStore,
    media_tool: MediaTool,
    rec: ProjectRecord,
    client: Any = None,
    http: HttpClient | None = None,
    tracer: Tracer | None = None,
) -> PipelineDeps:
    transcriber = build_transcriber(env, rec.hosted_asr, http)
    cleaner: LlmCleaner | None = None
    quality: LoopQualityStep | None = None
    if settings.cleanup_enabled or settings.quality_loop_enabled:
        llm_for = _llm_factory(env, client)
        cap = settings.cleanup_token_cap
        if settings.quality_loop_enabled:
            quality = LoopQualityStep(llm_for, _retry_plans(transcriber), cap)
        else:
            # One budget for the whole job, also across step retries.
            cleaner = LlmCleaner(llm_for(TokenBudget(cap)))
    return PipelineDeps(
        store=store,
        media=media,
        media_tool=media_tool,
        transcriber=transcriber,
        cleaner=cleaner,
        quality=quality,
        max_attempts=settings.max_attempts,
        backoff_base_s=settings.backoff_base_s,
        sleep=time.sleep,
        tracer=tracer,
    )


def run_job(
    project_id: str,
    env: Mapping[str, str],
    settings: Settings,
    store: Store,
    media: MediaStore,
    media_tool: MediaTool,
    client: Any = None,
    http: HttpClient | None = None,
    tracer: Tracer | None = None,
) -> ProjectStatus:
    rec = store.get_project(project_id)
    if rec is None:
        raise KeyError(project_id)
    try:
        deps = build_pipeline_deps(
            env, settings, store, media, media_tool, rec, client, http, tracer
        )
    except (HostedAsrNotEnabledError, LlmConfigError, ValueError) as exc:
        # A config or opt-in fault is final: retrying the job cannot fix it.
        error = f"{type(exc).__name__}: {exc}"[:_MAX_ERROR_CHARS]
        log.warning("job refused", extra={"project_id": project_id})
        store.set_project_status(project_id, "failed", error)
        return "failed"
    return run_pipeline(project_id, deps)
