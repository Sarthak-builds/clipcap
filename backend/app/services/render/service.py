"""RenderService: Caption JSON -> ASS -> burned MP4 (architecture §7.7).

The API only enqueues. `run_render` is the job body: it records status and error as
project artifacts so the API can answer without touching FFmpeg.
"""

import logging
from pathlib import Path
from typing import Protocol

from app.domain.segmentation import Limits, segment
from app.services.render.ass import to_ass
from app.services.render.resolution import VERTICAL, Fit, Resolution
from app.store.base import Store
from app.store.media import MediaStore

log = logging.getLogger("clipforge.render")

RENDER_STATUS = "render_status"  # queued | running | done | failed
RENDER_PATH = "render_path"
RENDER_ERROR = "render_error"
OUTPUT_NAME = "captioned.mp4"
_MAX_ERROR_CHARS = 300


class Burner(Protocol):
    def burn(
        self, src: Path, ass: Path, dst: Path, res: Resolution, fit: Fit, fonts_dir: Path
    ) -> Path: ...


class RenderService(Protocol):
    def render(self, project_id: str) -> Path: ...


class AssRenderService:
    def __init__(self, store: Store, media: MediaStore, burner: Burner, fonts_dir: Path) -> None:
        self._store = store
        self._media = media
        self._burner = burner
        self._fonts_dir = fonts_dir

    def render(self, project_id: str) -> Path:
        caption = self._store.get_caption(project_id)
        if caption is None:
            raise RuntimeError("captions are not ready")
        src = self._media.upload_path(project_id)
        if src is None:
            raise RuntimeError("upload file is missing")
        ass = self._media.work_dir(project_id) / "captions.ass"
        ass.write_text(to_ass(caption, segment(caption, Limits()), VERTICAL), encoding="utf-8")
        dst = self._media.outputs_dir(project_id) / OUTPUT_NAME
        return self._burner.burn(src, ass, dst, VERTICAL, "pad", self._fonts_dir)


def run_render(project_id: str, service: RenderService, store: Store) -> str:
    """Job body. Never raises: a failed render is a stored status, not a crashed worker."""
    store.put_artifact(project_id, RENDER_STATUS, "running")
    try:
        path = service.render(project_id)
    except Exception as exc:  # noqa: BLE001  # burner and media tool raise arbitrary errors
        error = f"{type(exc).__name__}: {exc}"[:_MAX_ERROR_CHARS]
        log.warning("render failed", extra={"project_id": project_id})
        store.put_artifact(project_id, RENDER_ERROR, error)
        store.put_artifact(project_id, RENDER_STATUS, "failed")
        return "failed"
    store.put_artifact(project_id, RENDER_PATH, str(path))
    store.put_artifact(project_id, RENDER_STATUS, "done")
    return "done"
