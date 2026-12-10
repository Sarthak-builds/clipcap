from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.adapters.transcriber.base import FakeTranscriber
from app.api.queue import InlineQueue
from app.api.routes import ApiDeps, create_app
from app.api.security import RateLimiter, sign
from app.config import Settings
from app.services.pipeline import PipelineDeps, run_pipeline
from app.services.render.service import AssRenderService, run_render
from app.store.base import ProjectRecord
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore
from tests.fakes import FakeBurner, FakeMediaTool, make_transcript

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32


class Env:
    def __init__(self, tmp_path: Path) -> None:
        self.now = 1000.0
        self.store = InMemoryStore()
        self.media = LocalMediaStore(tmp_path)
        self.tool = FakeMediaTool(duration_s=30.0)
        self.root = tmp_path
        self.settings = Settings(
            data_dir=tmp_path,
            max_upload_bytes=1000,
            max_duration_s=60.0,
            signing_secret="k",  # noqa: S106
        )
        pipe = PipelineDeps(
            store=self.store,
            media=self.media,
            media_tool=self.tool,
            transcriber=FakeTranscriber(make_transcript()),
            sleep=lambda _s: None,
        )
        self.burner = FakeBurner()
        renderer = AssRenderService(self.store, self.media, self.burner, tmp_path / "fonts")
        self.queue = InlineQueue(
            lambda pid: run_pipeline(pid, pipe),
            lambda pid: run_render(pid, renderer, self.store),
        )
        self.limiter = RateLimiter(limit=1000, clock=lambda: 0.0)
        self.client = self.make_client()

    def make_client(self) -> TestClient:
        deps = ApiDeps(
            settings=self.settings,
            store=self.store,
            media=self.media,
            media_tool=self.tool,
            queue=self.queue,
            limiter=self.limiter,
            clock=lambda: self.now,
        )
        return TestClient(create_app(deps))

    def upload(
        self, data: bytes = MP4, name: str = "a.mp4", **form: str
    ) -> tuple[int, dict[str, object]]:
        r = self.client.post("/projects", files={"file": (name, data)}, data=form)
        return r.status_code, r.json()

    def project_dirs(self) -> list[Path]:
        base = self.root / "projects"
        return list(base.iterdir()) if base.exists() else []


@pytest.fixture
def env(tmp_path: Path) -> Env:
    return Env(tmp_path)


def _pid(env: Env) -> str:
    status, body = env.upload()
    assert status == 202
    return str(body["id"])


def test_health_returns_ok_when_called(env: Env) -> None:
    assert env.client.get("/health").json() == {"status": "ok"}


def test_upload_accepts_project_when_mp4_valid(env: Env) -> None:
    status, body = env.upload()
    assert status == 202
    got = env.client.get(f"/projects/{body['id']}").json()
    assert got["status"] == "done"
    assert got["caption"]["revision"] == 0
    assert got["hosted_asr"] is False


def test_upload_sets_hosted_asr_when_opted_in(env: Env) -> None:
    _, body = env.upload(hosted_asr="true")
    assert env.client.get(f"/projects/{body['id']}").json()["hosted_asr"] is True


def test_upload_rejects_when_extension_not_allowed(env: Env) -> None:
    status, _ = env.upload(name="a.exe")
    assert status == 415
    assert env.project_dirs() == []


def test_upload_rejects_when_magic_bytes_wrong(env: Env) -> None:
    status, _ = env.upload(data=b"MZ" + b"\x00" * 40)
    assert status == 415
    assert env.project_dirs() == []


def test_upload_rejects_when_file_too_large(env: Env) -> None:
    status, _ = env.upload(data=MP4 + b"\x00" * 2000)
    assert status == 413
    assert env.project_dirs() == []


def test_upload_rejects_when_video_too_long(env: Env) -> None:
    env.tool.duration_s = 61.0
    status, _ = env.upload()
    assert status == 413
    assert env.project_dirs() == []


def test_get_project_returns_404_when_unknown(env: Env) -> None:
    assert env.client.get("/projects/nope").status_code == 404


def _edit(word_id: str = "w0_0", text: str = "Namaste") -> dict[str, object]:
    return {"kind": "edit_word_text", "word_id": word_id, "text": text}


def test_patch_applies_edit_when_revision_current(env: Env) -> None:
    pid = _pid(env)
    r = env.client.patch(f"/projects/{pid}/captions", json={"base_revision": 0, "ops": [_edit()]})
    assert r.status_code == 200
    assert r.json()["revision"] == 1
    assert (
        env.client.get(f"/projects/{pid}").json()["caption"]["segments"][0]["words"][0]["text"]
        == "Namaste"
    )


def test_patch_returns_409_when_revision_stale(env: Env) -> None:
    pid = _pid(env)
    ok = env.client.patch(f"/projects/{pid}/captions", json={"base_revision": 0, "ops": [_edit()]})
    assert ok.status_code == 200
    stale = env.client.patch(
        f"/projects/{pid}/captions", json={"base_revision": 0, "ops": [_edit(text="X")]}
    )
    assert stale.status_code == 409
    caption = env.client.get(f"/projects/{pid}").json()["caption"]
    assert caption["revision"] == 1
    assert caption["segments"][0]["words"][0]["text"] == "Namaste"


def test_patch_returns_422_when_edit_outside_allowed_range(env: Env) -> None:
    pid = _pid(env)
    body = {"base_revision": 0, "ops": [_edit()], "allowed": {"start": 5.0, "end": 6.0}}
    assert env.client.patch(f"/projects/{pid}/captions", json=body).status_code == 422


def test_patch_returns_422_when_word_unknown(env: Env) -> None:
    pid = _pid(env)
    body = {"base_revision": 0, "ops": [_edit(word_id="zzz")]}
    assert env.client.patch(f"/projects/{pid}/captions", json=body).status_code == 422


def test_patch_returns_404_when_project_unknown(env: Env) -> None:
    body = {"base_revision": 0, "ops": [_edit()]}
    assert env.client.patch("/projects/nope/captions", json=body).status_code == 404


def test_clips_returns_list_when_project_ready(env: Env) -> None:
    pid = _pid(env)
    assert env.client.get(f"/projects/{pid}/clips").json() == []


def test_render_returns_202_and_runs_job_when_caption_ready(env: Env) -> None:
    pid = _pid(env)

    r = env.client.post(f"/projects/{pid}/render")

    assert r.status_code == 202
    assert r.json() == {"status": "done"}
    assert len(env.burner.calls) == 1


def test_render_returns_409_when_no_caption(env: Env) -> None:
    pid = _pid(env)
    env.store.delete_project(pid)
    env.store.create_project(ProjectRecord(id=pid, filename="a.mp4", created_at=0.0))

    assert env.client.post(f"/projects/{pid}/render").status_code == 409
    assert env.burner.calls == []


def test_render_returns_404_when_project_unknown(env: Env) -> None:
    assert env.client.post("/projects/nope/render").status_code == 404


def _link(env: Env, pid: str, fmt: str) -> str:
    return str(env.client.get(f"/projects/{pid}").json()["export_links"][fmt])


def test_export_returns_srt_when_signature_valid(env: Env) -> None:
    pid = _pid(env)
    r = env.client.get(_link(env, pid, "srt"))
    assert r.status_code == 200
    assert "namaste dosto" in r.text
    assert "-->" in r.text


def test_export_returns_vtt_when_signature_valid(env: Env) -> None:
    pid = _pid(env)
    r = env.client.get(_link(env, pid, "vtt"))
    assert r.status_code == 200
    assert r.text.startswith("WEBVTT")


def test_export_returns_403_when_signature_missing(env: Env) -> None:
    pid = _pid(env)
    assert env.client.get(f"/projects/{pid}/export?format=srt").status_code == 403


def test_export_returns_403_when_signature_tampered(env: Env) -> None:
    pid = _pid(env)
    url = _link(env, pid, "srt")
    assert env.client.get(url[:-1] + ("0" if url[-1] != "0" else "1")).status_code == 403


def test_export_returns_403_when_link_expired(env: Env) -> None:
    pid = _pid(env)
    url = _link(env, pid, "srt")
    env.now += env.settings.link_ttl_s + 1
    assert env.client.get(url).status_code == 403


def test_export_returns_403_when_link_used_for_other_format(env: Env) -> None:
    pid = _pid(env)
    q = parse_qs(urlparse(_link(env, pid, "srt")).query)
    url = f"/projects/{pid}/export?format=vtt&expires={q['expires'][0]}&sig={q['sig'][0]}"
    assert env.client.get(url).status_code == 403


def test_project_has_no_mp4_link_when_not_rendered(env: Env) -> None:
    pid = _pid(env)
    got = env.client.get(f"/projects/{pid}").json()
    assert "mp4" not in got["export_links"]
    assert got["render_status"] is None


def test_export_mp4_returns_file_when_signature_valid(env: Env) -> None:
    pid = _pid(env)
    env.client.post(f"/projects/{pid}/render")

    r = env.client.get(_link(env, pid, "mp4"))

    assert r.status_code == 200
    assert r.content == b"mp4"
    assert r.headers["content-type"] == "video/mp4"
    assert env.client.get(f"/projects/{pid}").json()["render_status"] == "done"


def test_export_mp4_returns_403_when_signature_bad(env: Env) -> None:
    pid = _pid(env)
    env.client.post(f"/projects/{pid}/render")
    url = _link(env, pid, "mp4")

    assert env.client.get(url[:-1] + ("0" if url[-1] != "0" else "1")).status_code == 403
    assert env.client.get(f"/projects/{pid}/export?format=mp4").status_code == 403


def test_export_mp4_returns_409_when_render_not_done(env: Env) -> None:
    pid = _pid(env)
    srt = parse_qs(urlparse(_link(env, pid, "srt")).query)
    expires = srt["expires"][0]
    sig = sign("k", pid, "mp4", int(expires))

    r = env.client.get(f"/projects/{pid}/export?format=mp4&expires={expires}&sig={sig}")

    assert r.status_code == 409


def test_render_status_failed_when_burner_raises(env: Env) -> None:
    pid = _pid(env)
    env.burner.fail = True

    r = env.client.post(f"/projects/{pid}/render")

    assert r.json() == {"status": "failed"}
    got = env.client.get(f"/projects/{pid}").json()
    assert got["render_status"] == "failed"
    assert "mp4" not in got["export_links"]


def test_delete_removes_upload_and_data_when_requested(env: Env) -> None:
    pid = _pid(env)
    assert env.project_dirs() != []
    assert env.client.delete(f"/projects/{pid}").status_code == 204
    assert env.client.get(f"/projects/{pid}").status_code == 404
    assert env.project_dirs() == []
    assert env.store.get_caption(pid) is None


def test_delete_returns_404_when_project_unknown(env: Env) -> None:
    assert env.client.delete("/projects/nope").status_code == 404


def test_rate_limit_returns_429_when_over_limit(env: Env) -> None:
    env.limiter = RateLimiter(limit=2, clock=lambda: 0.0)
    client = env.make_client()
    codes = [client.get("/projects/nope").status_code for _ in range(3)]
    assert codes == [404, 404, 429]


def test_rate_limit_skips_health_when_over_limit(env: Env) -> None:
    env.limiter = RateLimiter(limit=1, clock=lambda: 0.0)
    client = env.make_client()
    assert [client.get("/health").status_code for _ in range(3)] == [200, 200, 200]


# --- video stream -----------------------------------------------------------------------


def test_video_streams_upload_when_project_exists(env: Env) -> None:
    pid = _pid(env)
    r = env.client.get(f"/projects/{pid}/video")
    assert r.status_code == 200
    assert r.content == MP4
    assert r.headers["content-type"] == "video/mp4"
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_video_returns_206_when_range_requested(env: Env) -> None:
    pid = _pid(env)
    r = env.client.get(f"/projects/{pid}/video", headers={"Range": "bytes=4-11"})
    assert r.status_code == 206
    assert r.content == MP4[4:12]
    assert r.headers["content-range"] == f"bytes 4-11/{len(MP4)}"


def test_video_returns_404_when_project_unknown(env: Env) -> None:
    assert env.client.get("/projects/nope/video").status_code == 404


def test_video_returns_404_when_upload_file_gone(env: Env) -> None:
    pid = _pid(env)
    env.media.delete(pid)
    assert env.client.get(f"/projects/{pid}/video").status_code == 404


def test_video_serves_mov_with_quicktime_type_when_mov_uploaded(env: Env) -> None:
    mov = b"\x00\x00\x00\x14ftypqt  " + b"\x00" * 32
    status, body = env.upload(data=mov, name="a.mov")
    assert status == 202
    r = env.client.get(f"/projects/{body['id']}/video")
    assert r.headers["content-type"] == "video/quicktime"


# --- presets and undo -------------------------------------------------------------------


def test_new_caption_offers_both_presets_when_pipeline_done(env: Env) -> None:
    pid = _pid(env)
    styles = env.client.get(f"/projects/{pid}").json()["caption"]["styles"]
    assert {"default", "alternate"} <= set(styles)
    assert styles["alternate"]["position"] == "middle"


def _patch(env: Env, pid: str, rev: int, **edit: str) -> dict[str, object]:
    r = env.client.patch(
        f"/projects/{pid}/captions", json={"base_revision": rev, "ops": [_edit(**edit)]}
    )
    assert r.status_code == 200
    return dict(r.json())


def _first_word(env: Env, pid: str) -> str:
    cap = env.client.get(f"/projects/{pid}").json()["caption"]
    return str(cap["segments"][0]["words"][0]["text"])


def test_undo_restores_text_when_edit_was_saved(env: Env) -> None:
    pid = _pid(env)
    original = _first_word(env, pid)
    _patch(env, pid, 0, text="Namaste")
    r = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 1})
    assert r.status_code == 200
    assert r.json()["revision"] == 2
    assert _first_word(env, pid) == original


def test_undo_walks_back_two_edits_when_called_twice(env: Env) -> None:
    pid = _pid(env)
    original = _first_word(env, pid)
    _patch(env, pid, 0, text="One")
    _patch(env, pid, 1, text="Two")
    first = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 2})
    assert first.status_code == 200
    assert _first_word(env, pid) == "One"
    second = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 3})
    assert second.status_code == 200
    assert _first_word(env, pid) == original


def test_undo_restores_segments_when_merge_was_saved(env: Env) -> None:
    pid = _pid(env)
    first = env.client.get(f"/projects/{pid}").json()["caption"]["segments"][0]
    split = {
        "kind": "split_segment",
        "segment_id": first["id"],
        "before_word_id": first["words"][1]["id"],
    }
    r = env.client.patch(f"/projects/{pid}/captions", json={"base_revision": 0, "ops": [split]})
    assert r.status_code == 200
    after_split = r.json()["segments"]
    merge = {"kind": "merge_segments", "segment_id": first["id"]}
    merged = env.client.patch(
        f"/projects/{pid}/captions", json={"base_revision": 1, "ops": [merge]}
    )
    assert len(merged.json()["segments"]) == len(after_split) - 1
    undone = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 2})
    assert undone.json()["segments"] == after_split


def test_undo_returns_409_when_revision_stale(env: Env) -> None:
    pid = _pid(env)
    _patch(env, pid, 0, text="Namaste")
    r = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 0})
    assert r.status_code == 409
    assert _first_word(env, pid) == "Namaste"


def test_undo_returns_409_when_nothing_to_undo(env: Env) -> None:
    pid = _pid(env)
    r = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 0})
    assert r.status_code == 409


def test_undo_returns_409_when_history_used_up(env: Env) -> None:
    pid = _pid(env)
    _patch(env, pid, 0, text="Namaste")
    assert (
        env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 1}).status_code
        == 200
    )
    r = env.client.post(f"/projects/{pid}/captions/undo", json={"base_revision": 2})
    assert r.status_code == 409


def test_undo_returns_404_when_project_unknown(env: Env) -> None:
    r = env.client.post("/projects/nope/captions/undo", json={"base_revision": 0})
    assert r.status_code == 404


def test_cors_preflight_allowed_when_origin_is_the_frontend(env: Env) -> None:
    r = env.client.options(
        "/projects",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_cors_preflight_refused_when_origin_is_unknown(env: Env) -> None:
    r = env.client.options(
        "/projects",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert "access-control-allow-origin" not in r.headers
