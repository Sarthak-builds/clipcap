"""FastAPI app factory and routes (architecture §5). Dependencies are injected, never global."""

import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from app.adapters.media import MediaTool
from app.api.queue import JobQueue
from app.api.security import RateLimiter, sign, sniff_video, verify
from app.config import Settings
from app.domain.caption import Caption, Clip
from app.domain.edits import Edit, EditError, StaleRevisionError, TimeRange, apply_diff, make_diff
from app.domain.segmentation import Limits, segment
from app.domain.transcript import Lang
from app.mcp.gate import ApprovalGate, DiffStore
from app.mcp.tools import ToolContext, call_tool
from app.services.agent import EditingAgent
from app.services.export import to_srt, to_vtt
from app.services.render.service import RENDER_PATH, RENDER_STATUS
from app.store.base import ProjectRecord, Store
from app.store.media import MediaStore, UploadTooLargeError

log = logging.getLogger("clipforge.api")
_HEAD_BYTES = 16
_MAX_NAME = 100


@dataclass(frozen=True)
class AgentDeps:
    """Editing agent wiring (spec 07). The factory gets one project's tool context."""

    diffs: DiffStore
    approvals: ApprovalGate
    factory: Callable[[ToolContext], EditingAgent]


@dataclass(frozen=True)
class ApiDeps:
    settings: Settings
    store: Store
    media: MediaStore
    media_tool: MediaTool
    queue: JobQueue
    limiter: RateLimiter
    clock: Callable[[], float]
    agent: AgentDeps | None = None


class ProjectOut(BaseModel):
    id: str
    filename: str
    status: str
    hosted_asr: bool
    language: Lang
    error: str | None
    render_status: str | None
    caption: Caption | None
    export_links: dict[str, str]


class PatchRequest(BaseModel):
    base_revision: int
    ops: list[Edit]
    # Edits outside this range are rejected (CLAUDE.md §10).
    allowed: TimeRange | None = None


class ChatRequest(BaseModel):
    message: str
    # The range the user wants edited. Set by the user, never by the model (CLAUDE.md section 10).
    range: TimeRange | None = None


class ChatOut(BaseModel):
    status: str
    reply: str
    diff_ids: list[str]


_APPLY_STATUS = {"stale_revision": 409, "unknown_diff": 404}


def _project_or_404(deps: ApiDeps, project_id: str) -> ProjectRecord:
    rec = deps.store.get_project(project_id)
    if rec is None:
        raise HTTPException(404, "project not found")
    return rec


def _caption_or_409(deps: ApiDeps, project_id: str) -> Caption:
    _project_or_404(deps, project_id)
    caption = deps.store.get_caption(project_id)
    if caption is None:
        raise HTTPException(409, "captions are not ready")
    return caption


def _links(deps: ApiDeps, project_id: str) -> dict[str, str]:
    expires = int(deps.clock()) + deps.settings.link_ttl_s
    secret = deps.settings.signing_secret
    formats = ["srt", "vtt"]
    # The mp4 link exists only after a render finished.
    if deps.store.get_artifact(project_id, RENDER_STATUS) == "done":
        formats.append("mp4")
    return {
        fmt: f"/projects/{project_id}/export?format={fmt}&expires={expires}"
        f"&sig={sign(secret, project_id, fmt, expires)}"
        for fmt in formats
    }


def _check_upload(deps: ApiDeps, file: UploadFile) -> str:
    ext = Path(file.filename or "").suffix.lower()
    head = file.file.read(_HEAD_BYTES)
    file.file.seek(0)
    if not sniff_video(ext, head):
        raise HTTPException(415, "only mp4 and mov video files are accepted")
    return ext


def _store_upload(deps: ApiDeps, pid: str, ext: str, file: UploadFile) -> Path:
    try:
        path = deps.media.save_upload(pid, ext, file.file, deps.settings.max_upload_bytes)
    except UploadTooLargeError as exc:
        raise HTTPException(413, "file is too large") from exc
    try:
        duration = deps.media_tool.probe_duration(path)
    except Exception as exc:  # noqa: BLE001  # ffprobe failure means the file is not valid media
        deps.media.delete(pid)
        raise HTTPException(422, "file is not readable media") from exc
    if duration > deps.settings.max_duration_s:
        deps.media.delete(pid)
        raise HTTPException(413, "video is too long")
    return path


def _add_middleware(app: FastAPI, deps: ApiDeps) -> None:
    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        ip = request.client.host if request.client else "unknown"
        if request.url.path != "/health" and not deps.limiter.allow(ip):
            return JSONResponse({"detail": "rate limit exceeded"}, status_code=429)
        response = await call_next(request)
        # Path only: the query string holds the link signature.
        log.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
            },
        )
        return response


def _add_project_routes(app: FastAPI, deps: ApiDeps) -> None:
    @app.post("/projects", status_code=202)
    def upload(
        file: Annotated[UploadFile, File()],
        language: Annotated[Lang, Form()] = "auto-hinglish",
        hosted_asr: Annotated[bool, Form()] = False,
    ) -> dict[str, str]:
        ext = _check_upload(deps, file)
        pid = uuid.uuid4().hex
        _store_upload(deps, pid, ext, file)
        name = Path(file.filename or "upload").name[:_MAX_NAME]
        deps.store.create_project(
            ProjectRecord(
                id=pid,
                filename=name,
                created_at=deps.clock(),
                language=language,
                hosted_asr=hosted_asr,
            )
        )
        deps.queue.enqueue(pid)
        return {"id": pid, "status": "queued"}

    @app.get("/projects/{project_id}")
    def get_project(project_id: str) -> ProjectOut:
        rec = _project_or_404(deps, project_id)
        return ProjectOut(
            **rec.model_dump(exclude={"created_at"}),
            render_status=deps.store.get_artifact(project_id, RENDER_STATUS),
            caption=deps.store.get_caption(project_id),
            export_links=_links(deps, project_id),
        )

    @app.delete("/projects/{project_id}", status_code=204)
    def delete_project(project_id: str) -> Response:
        _project_or_404(deps, project_id)
        deps.media.delete(project_id)
        deps.store.delete_project(project_id)
        log.info("project deleted", extra={"project_id": project_id})
        return Response(status_code=204)


def _mp4_response(deps: ApiDeps, project_id: str) -> Response:
    _project_or_404(deps, project_id)
    path = deps.store.get_artifact(project_id, RENDER_PATH)
    if deps.store.get_artifact(project_id, RENDER_STATUS) != "done" or path is None:
        raise HTTPException(409, "render is not ready")
    if not Path(path).is_file():
        raise HTTPException(409, "render file is gone: render again")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename="captioned.mp4",
        headers={"X-Content-Type-Options": "nosniff"},
    )


def _add_caption_routes(app: FastAPI, deps: ApiDeps) -> None:
    @app.patch("/projects/{project_id}/captions")
    def patch_captions(project_id: str, body: PatchRequest) -> Caption:
        caption = _caption_or_409(deps, project_id)
        try:
            if body.base_revision != caption.revision:
                raise StaleRevisionError(f"current revision is {caption.revision}")
            diff = make_diff(caption, body.ops)
            new = apply_diff(caption, diff, body.allowed)
            deps.store.save_caption(project_id, new, expected_revision=caption.revision)
        except StaleRevisionError as exc:
            raise HTTPException(409, str(exc)) from exc
        except EditError as exc:
            raise HTTPException(422, str(exc)) from exc
        return new

    @app.get("/projects/{project_id}/clips")
    def get_clips(project_id: str) -> list[Clip]:
        return _caption_or_409(deps, project_id).clips

    @app.post("/projects/{project_id}/render", status_code=202)
    def render(project_id: str) -> dict[str, str]:
        _caption_or_409(deps, project_id)
        deps.store.put_artifact(project_id, RENDER_STATUS, "queued")
        deps.queue.enqueue_render(project_id)
        return {"status": deps.store.get_artifact(project_id, RENDER_STATUS) or "queued"}

    @app.get("/projects/{project_id}/export")
    def export(
        project_id: str,
        format: Annotated[Literal["srt", "vtt", "mp4"], Query()],  # noqa: A002  # API contract
        expires: int = 0,
        sig: str = "",
    ) -> Response:
        ok = verify(deps.settings.signing_secret, project_id, format, expires, sig, deps.clock())
        if not ok:
            raise HTTPException(403, "invalid or expired link")
        if format == "mp4":
            return _mp4_response(deps, project_id)
        lines = segment(_caption_or_409(deps, project_id), Limits())
        text, mime = (
            (to_srt(lines), "application/x-subrip")
            if format == "srt"
            else (
                to_vtt(lines),
                "text/vtt",
            )
        )
        return PlainTextResponse(
            text,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="captions.{format}"',
                "X-Content-Type-Options": "nosniff",
            },
        )


def _agent_or_501(deps: ApiDeps) -> AgentDeps:
    if deps.agent is None:
        raise HTTPException(501, "editing agent is not configured")
    return deps.agent


def _add_agent_routes(app: FastAPI, deps: ApiDeps) -> None:
    def ctx_for(agent: AgentDeps, project_id: str, allowed: TimeRange | None) -> ToolContext:
        return ToolContext(
            project_id=project_id,
            store=deps.store,
            diffs=agent.diffs,
            approvals=agent.approvals,
            allowed=allowed,
        )

    def known_diff(agent: AgentDeps, project_id: str, diff_id: str) -> None:
        _project_or_404(deps, project_id)
        proposal = agent.diffs.get(diff_id)
        if proposal is None or proposal.project_id != project_id:
            raise HTTPException(404, "diff not found")

    @app.post("/projects/{project_id}/chat")
    def chat(project_id: str, body: ChatRequest) -> ChatOut:
        agent = _agent_or_501(deps)
        _caption_or_409(deps, project_id)
        result = agent.factory(ctx_for(agent, project_id, body.range)).run(project_id, body.message)
        return ChatOut(status=result.status, reply=result.reply, diff_ids=result.diff_ids)

    @app.post("/projects/{project_id}/diffs/{diff_id}/approve")
    def approve(project_id: str, diff_id: str) -> dict[str, int]:
        agent = _agent_or_501(deps)
        known_diff(agent, project_id, diff_id)
        if agent.approvals.decision(diff_id) == "rejected":
            raise HTTPException(409, "diff was rejected")
        # The only place an Approval is created: an explicit user call.
        agent.approvals.approve(diff_id)
        out = call_tool(ctx_for(agent, project_id, None), "apply_diff", {"diff_id": diff_id})
        if "error" in out:
            err = out["error"]
            raise HTTPException(_APPLY_STATUS.get(err["code"], 422), err["message"])
        return {"revision": out["revision"]}

    @app.post("/projects/{project_id}/diffs/{diff_id}/reject")
    def reject(project_id: str, diff_id: str) -> dict[str, str]:
        agent = _agent_or_501(deps)
        known_diff(agent, project_id, diff_id)
        agent.approvals.reject(diff_id)
        return {"status": "rejected"}


def create_app(deps: ApiDeps) -> FastAPI:
    app = FastAPI(title="ClipForge")
    _add_middleware(app, deps)
    _add_project_routes(app, deps)
    _add_caption_routes(app, deps)
    _add_agent_routes(app, deps)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
