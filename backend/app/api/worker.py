"""RQ worker entry: builds real dependencies from the environment. Not unit tested (wiring only)."""

import os

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.config import Settings
from app.services.jobs import run_job
from app.services.render.burn import FfmpegBurner
from app.services.render.service import AssRenderService, run_render
from app.store.media import LocalMediaStore
from app.store.sqlite import SqliteStore


def open_store(settings: Settings) -> SqliteStore:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return SqliteStore(settings.data_dir / "clipforge.sqlite")


def run_project_job(project_id: str) -> str:
    settings = Settings.from_env(os.environ)
    store = open_store(settings)
    try:
        return run_job(
            project_id,
            os.environ,
            settings,
            store,
            LocalMediaStore(settings.data_dir),
            FfmpegMediaTool(SubprocessRunner()),
        )
    finally:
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
