"""ASGI entry: `uv run fastapi dev app/main.py`. Wires real dependencies from the environment."""

import os
import time

from fastapi import FastAPI

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.api.jsonlog import configure_logging
from app.api.queue import RqQueue
from app.api.routes import ApiDeps, create_app
from app.api.security import RateLimiter
from app.api.worker import open_store
from app.config import Settings
from app.store.media import LocalMediaStore


def build_app() -> FastAPI:
    configure_logging()
    settings = Settings.from_env(os.environ)
    deps = ApiDeps(
        settings=settings,
        store=open_store(settings),
        media=LocalMediaStore(settings.data_dir),
        media_tool=FfmpegMediaTool(SubprocessRunner()),
        queue=RqQueue.from_url(settings.redis_url),
        limiter=RateLimiter(settings.rate_limit_per_min),
        clock=time.time,
    )
    return create_app(deps)


app = build_app()
