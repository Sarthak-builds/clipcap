from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.adapters.transcriber.base import FakeTranscriber
from app.api.queue import InlineQueue
from app.api.routes import ApiDeps, create_app
from app.api.security import RateLimiter
from app.config import Settings
from app.services.pipeline import PipelineDeps, run_pipeline
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore
from tests.fakes import FakeMediaTool, make_transcript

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
        self.queue = InlineQueue(lambda pid: run_pipeline(pid, pipe))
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


def test_render_returns_501_when_not_wired(env: Env) -> None:
    pid = _pid(env)
    assert env.client.post(f"/projects/{pid}/render").status_code == 501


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


def test_export_returns_501_when_format_mp4(env: Env) -> None:
    pid = _pid(env)
    assert env.client.get(f"/projects/{pid}/export?format=mp4").status_code == 501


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
