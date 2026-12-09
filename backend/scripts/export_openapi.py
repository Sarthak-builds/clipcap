"""Write the OpenAPI schema to frontend/openapi.json (input of the generated TS client).

Run from `backend/`: `uv run python scripts/export_openapi.py`. Routes are never called, so
inert dependencies are enough: no Redis, FFmpeg or data on disk is touched.
"""

import json
import sys
import time
from pathlib import Path

from app.adapters.media import FfmpegMediaTool, SubprocessRunner
from app.api.queue import InlineQueue
from app.api.routes import ApiDeps, create_app
from app.api.security import RateLimiter
from app.config import Settings
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore

DEFAULT_OUT = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"


def build_schema() -> dict[str, object]:
    settings = Settings.from_env({})
    deps = ApiDeps(
        settings=settings,
        store=InMemoryStore(),
        media=LocalMediaStore(settings.data_dir),
        media_tool=FfmpegMediaTool(SubprocessRunner()),
        queue=InlineQueue(lambda _pid: None),
        limiter=RateLimiter(settings.rate_limit_per_min),
        clock=time.time,
    )
    return create_app(deps).openapi()


def main(argv: list[str]) -> None:
    out = Path(argv[1]) if len(argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build_schema(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv)
