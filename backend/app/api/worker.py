"""RQ worker entry: builds real dependencies from the environment. Not unit tested (wiring only)."""

import os
import time

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.adapters.transcriber.faster_whisper import FasterWhisperTranscriber
from app.config import Settings
from app.services.pipeline import PipelineDeps, run_pipeline
from app.store.media import LocalMediaStore
from app.store.sqlite import SqliteStore


def open_store(settings: Settings) -> SqliteStore:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return SqliteStore(settings.data_dir / "clipforge.sqlite")


def run_project_job(project_id: str) -> str:
    settings = Settings.from_env(os.environ)
    store = open_store(settings)
    try:
        deps = PipelineDeps(
            store=store,
            media=LocalMediaStore(settings.data_dir),
            media_tool=FfmpegMediaTool(SubprocessRunner()),
            # Local ASR only. Hosted ASR wiring needs the per-project opt-in check (ADR 0004).
            transcriber=FasterWhisperTranscriber.from_env(),
            max_attempts=settings.max_attempts,
            backoff_base_s=settings.backoff_base_s,
            sleep=time.sleep,
        )
        return run_pipeline(project_id, deps)
    finally:
        store.close()
