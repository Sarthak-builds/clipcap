"""Pipeline job: ordered, idempotent, resumable steps with retry and backoff (architecture §7).

Each step stores its status. A re-run skips steps marked `done`, so a crash or a retry
never repeats finished work (and never repeats paid ASR calls).
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.adapters.media import MediaTool
from app.adapters.transcriber.base import HostedAsrNotEnabledError, Transcriber
from app.domain.caption import Caption, Video, from_transcript
from app.domain.segmentation import Limits, segment
from app.domain.transcript import Transcript
from app.services.quality_loop import Tracer
from app.services.render.presets import PRESETS
from app.store.base import ProjectRecord, ProjectStatus, StepState, Store
from app.store.media import MediaStore

log = logging.getLogger("clipforge.pipeline")

STEPS = ("extract_audio", "transcribe", "cleanup", "build_caption", "segment")
_MAX_ERROR_CHARS = 300


class Cleaner(Protocol):
    """Optional cleanup hook (phase 03 plugs in here). Must keep word count and timing."""

    def clean(self, transcript: Transcript) -> Transcript: ...


class QualityStep(Protocol):
    """Optional quality loop (spec 08). It replaces cleanup and builds the Caption itself."""

    def build(
        self, transcript: Transcript, wav: Path, rec: ProjectRecord, video: Video
    ) -> Caption: ...


@dataclass(frozen=True)
class PipelineDeps:
    store: Store
    media: MediaStore
    media_tool: MediaTool
    transcriber: Transcriber
    cleaner: Cleaner | None = None
    quality: QualityStep | None = None
    max_attempts: int = 3
    backoff_base_s: float = 1.0
    sleep: Callable[[float], None] = time.sleep
    tracer: Tracer | None = None
    clock: Callable[[], float] = time.monotonic


def _need(value: str | None, what: str) -> str:
    if value is None:
        raise RuntimeError(f"missing {what}: an earlier step did not finish")
    return value


def _extract_audio(pid: str, d: PipelineDeps) -> None:
    upload = d.media.upload_path(pid)
    if upload is None:
        raise RuntimeError("upload file is missing")
    wav = d.media_tool.extract_audio(upload, d.media.work_dir(pid) / "audio.wav")
    d.store.put_artifact(pid, "audio_path", str(wav))
    d.store.put_artifact(pid, "duration_s", str(d.media_tool.probe_duration(wav)))


def _transcribe(pid: str, d: PipelineDeps, rec: ProjectRecord) -> None:
    wav = Path(_need(d.store.get_artifact(pid, "audio_path"), "audio"))
    transcript = d.transcriber.transcribe(wav, rec.language)
    d.store.put_artifact(pid, "transcript", transcript.model_dump_json())


def _cleanup(pid: str, d: PipelineDeps) -> None:
    # The quality loop cleans on its own, so the plain cleanup step is skipped.
    if d.cleaner is None or d.quality is not None:
        return
    raw = Transcript.model_validate_json(_need(d.store.get_artifact(pid, "transcript"), "ASR"))
    d.store.put_artifact(pid, "transcript_clean", d.cleaner.clean(raw).model_dump_json())


def _build_caption(pid: str, d: PipelineDeps, rec: ProjectRecord) -> None:
    if d.store.get_caption(pid) is not None:
        return  # Saved before a crash. Revision 0 must not be written twice.
    text = d.store.get_artifact(pid, "transcript_clean") or d.store.get_artifact(pid, "transcript")
    transcript = Transcript.model_validate_json(_need(text, "transcript"))
    upload = d.media.upload_path(pid)
    duration = float(_need(d.store.get_artifact(pid, "duration_s"), "duration"))
    video = Video(path=upload.name if upload else "", duration_s=duration)
    if d.quality is not None:
        wav = Path(_need(d.store.get_artifact(pid, "audio_path"), "audio"))
        caption = d.quality.build(transcript, wav, rec, video)
    else:
        caption = from_transcript(transcript, pid, video)
    # Offer every preset up front: `set_style` only accepts ids that exist in `styles`.
    caption = caption.model_copy(update={"styles": {**PRESETS, **caption.styles}})
    d.store.save_caption(pid, caption, expected_revision=None)


def _segment(pid: str, d: PipelineDeps) -> None:
    caption: Caption | None = d.store.get_caption(pid)
    if caption is None:
        raise RuntimeError("caption is missing")
    lines = segment(caption, Limits())
    d.store.put_artifact(pid, "lines", "\n".join(line.model_dump_json() for line in lines))


def _run_step(name: str, pid: str, d: PipelineDeps, rec: ProjectRecord) -> None:
    match name:
        case "extract_audio":
            _extract_audio(pid, d)
        case "transcribe":
            _transcribe(pid, d, rec)
        case "cleanup":
            _cleanup(pid, d)
        case "build_caption":
            _build_caption(pid, d, rec)
        case "segment":
            _segment(pid, d)
        case _:
            raise ValueError(f"unknown step {name!r}")


def _attempt_loop(name: str, pid: str, d: PipelineDeps, rec: ProjectRecord) -> str | None:
    """Run one step with retries. Returns an error text when attempts run out."""
    error = ""
    for attempt in range(1, d.max_attempts + 1):
        d.store.set_step(pid, StepState(step=name, status="running", attempts=attempt))
        try:
            _run_step(name, pid, d, rec)
        except HostedAsrNotEnabledError as exc:
            # Not a transient fault: retrying cannot add the opt-in (ADR 0004).
            error = f"{type(exc).__name__}: {exc}"[:_MAX_ERROR_CHARS]
            d.store.set_step(
                pid, StepState(step=name, status="failed", attempts=attempt, error=error)
            )
            return error
        except Exception as exc:  # noqa: BLE001  # steps call arbitrary adapters
            error = f"{type(exc).__name__}: {exc}"[:_MAX_ERROR_CHARS]
            log.warning("step failed", extra={"project_id": pid, "step": name, "attempt": attempt})
            d.store.set_step(
                pid, StepState(step=name, status="failed", attempts=attempt, error=error)
            )
            if attempt < d.max_attempts:
                d.sleep(d.backoff_base_s * 2 ** (attempt - 1))
            continue
        d.store.set_step(pid, StepState(step=name, status="done", attempts=attempt))
        return None
    return error


def _trace(d: PipelineDeps, name: str, attrs: dict[str, object]) -> None:
    """Send one event. Tracing never breaks a job."""
    if d.tracer is None:
        return
    try:
        d.tracer.event(name, attrs)
    except Exception:  # noqa: BLE001  # any tracer backend may fail
        log.warning("trace failed", extra={"event": name})


def _trace_step(d: PipelineDeps, pid: str, name: str, started: float, error: str | None) -> None:
    state = d.store.get_step(pid, name)
    _trace(
        d,
        "step",
        {
            "project_id": pid,
            "step": name,
            "status": "failed" if error else "done",
            "attempts": state.attempts if state else 0,
            "latency_ms": (d.clock() - started) * 1000,
            "error": error,
        },
    )


def run_pipeline(project_id: str, deps: PipelineDeps) -> ProjectStatus:
    rec = deps.store.get_project(project_id)
    if rec is None:
        raise KeyError(project_id)
    deps.store.set_project_status(project_id, "running")
    job_start = deps.clock()
    status: ProjectStatus = "done"
    failed_step: str | None = None
    for name in STEPS:
        state = deps.store.get_step(project_id, name)
        if state is not None and state.status == "done":
            continue
        started = deps.clock()
        error = _attempt_loop(name, project_id, deps, rec)
        _trace_step(deps, project_id, name, started, error)
        if error is not None:
            deps.store.set_project_status(project_id, "failed", error)
            status, failed_step = "failed", name
            break
    if status == "done":
        deps.store.set_project_status(project_id, "done")
    _trace(
        deps,
        "job",
        {
            "project_id": project_id,
            "status": status,
            "failed_step": failed_step,
            "latency_ms": (deps.clock() - job_start) * 1000,
        },
    )
    return status
