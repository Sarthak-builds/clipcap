"""ASGI entry: `uv run fastapi dev app/main.py`. Wires real dependencies from the environment."""

import os
import time

from fastapi import FastAPI

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.api.jsonlog import configure_logging
from app.api.queue import RqQueue
from app.api.routes import ApiDeps, create_app
from app.api.security import RateLimiter
from app.api.wiring import build_agent_deps
from app.api.worker import open_store
from app.config import Settings
from app.store.media import LocalMediaStore
from app.store.sqlite_gate import SqliteApprovalGate, SqliteDiffStore


def build_app() -> FastAPI:
    configure_logging()
    settings = Settings.from_env(os.environ)
    store = open_store(settings)
    deps = ApiDeps(
        settings=settings,
        store=store,
        media=LocalMediaStore(settings.data_dir),
        media_tool=FfmpegMediaTool(SubprocessRunner()),
        queue=RqQueue.from_url(settings.redis_url),
        limiter=RateLimiter(settings.rate_limit_per_min),
        clock=time.time,
        # Diffs and Approvals live in SQLite, so they survive a restart (ADR 0002).
        agent=build_agent_deps(
            os.environ, settings, SqliteDiffStore(store), SqliteApprovalGate(store)
        ),
    )
    return create_app(deps)


app = build_app()
