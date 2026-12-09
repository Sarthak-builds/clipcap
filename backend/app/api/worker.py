"""RQ worker entry: builds real dependencies from the environment. Not unit tested (wiring only)."""

import os

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.adapters.tracing.cost import Prices
from app.adapters.tracing.langfuse import LangfuseTracer, build_tracer
from app.config import Settings
from app.services.jobs import run_job
from app.services.render.burn import FfmpegBurner
from app.services.render.service import AssRenderService, run_render
from app.store.media import LocalMediaStore
from app.store.sqlite import SqliteStore


def open_store(settings: Settings) -> SqliteStore:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return SqliteStore(settings.data_dir / "clipforge.sqlite")


def _prices(settings: Settings) -> Prices | None:
    if settings.price_in_per_mtok is None or settings.price_out_per_mtok is None:
        return None
    return Prices(
        input_per_mtok=settings.price_in_per_mtok, output_per_mtok=settings.price_out_per_mtok
    )


def run_project_job(project_id: str) -> str:
    settings = Settings.from_env(os.environ)
    store = open_store(settings)
    tracer = build_tracer(os.environ, _prices(settings), trace_id=project_id)
    try:
        return run_job(
            project_id,
            os.environ,
            settings,
            store,
            LocalMediaStore(settings.data_dir),
            FfmpegMediaTool(SubprocessRunner()),
            tracer=tracer,
        )
    finally:
        if isinstance(tracer, LangfuseTracer):
            tracer.flush()  # the worker exits soon: send buffered events first
        store.close()


def run_render_job(project_id: str) -> str:
    settings = Settings.from_env(os.environ)
    store = open_store(settings)
    try:
        media = LocalMediaStore(settings.data_dir)
        burner = FfmpegBurner(SubprocessRunner())
        service = AssRenderService(store, media, burner, settings.resolved_fonts_dir)
        return run_render(project_id, service, store)
    finally:
        store.close()
