import importlib.util
import json
from itertools import count
from typing import Any

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("fastapi") is None or importlib.util.find_spec("langgraph") is None,
    reason="needs the `api` and `agent` extras",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.adapters.llm import FakeLlm  # noqa: E402
from app.api.routes import AgentDeps, ApiDeps, create_app  # noqa: E402
from app.api.security import RateLimiter  # noqa: E402
from app.config import Settings  # noqa: E402
from app.mcp.gate import InMemoryApprovalGate, InMemoryDiffStore  # noqa: E402
from app.mcp.tools import LocalToolClient, ToolContext  # noqa: E402
from app.services.agent import EditingAgent, InMemoryTracer  # noqa: E402
from app.store.media import LocalMediaStore  # noqa: E402
from tests.fakes import FakeMediaTool  # noqa: E402
from tests.mcp.helpers import PID, Rig  # noqa: E402

EDIT = json.dumps({"tool": "edit_caption", "args": {"segment_id": "s0", "text": "namaste doston"}})


class Setup:
    def __init__(self, tmp_path: Any, replies: list[str], with_agent: bool = True) -> None:
        self.rig = Rig()
        self.diffs = InMemoryDiffStore()
        self.approvals = InMemoryApprovalGate()
        self.llm = FakeLlm(replies)
        ids = count(1)

        def factory(ctx: ToolContext) -> EditingAgent:
            ctx = ToolContext(
                project_id=ctx.project_id,
                store=ctx.store,
                diffs=ctx.diffs,
                approvals=ctx.approvals,
                allowed=ctx.allowed,
                new_id=lambda: f"d{next(ids)}",
            )
            return EditingAgent(self.llm, LocalToolClient(ctx), ctx.approvals, InMemoryTracer())

        deps = ApiDeps(
            settings=Settings(data_dir=tmp_path),
            store=self.rig.store,
            media=LocalMediaStore(tmp_path),
            media_tool=FakeMediaTool(),
            queue=None,  # type: ignore[arg-type]
            limiter=RateLimiter(limit=1000, clock=lambda: 0.0),
            clock=lambda: 0.0,
            agent=AgentDeps(self.diffs, self.approvals, factory) if with_agent else None,
        )
        self.client = TestClient(create_app(deps))

    def chat(self, message: str = "fix s0", **extra: Any) -> Any:
        return self.client.post(f"/projects/{PID}/chat", json={"message": message, **extra})


def test_chat_returns_diff_when_agent_proposes(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    r = s.chat()
    assert r.status_code == 200
    assert r.json()["status"] == "awaiting_approval"
    assert r.json()["diff_ids"] == ["d1"]
    assert s.rig.caption().revision == 0


def test_approve_applies_diff_when_user_calls(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    s.chat()
    r = s.client.post(f"/projects/{PID}/diffs/d1/approve")
    assert r.status_code == 200
    assert r.json() == {"revision": 1}
    assert s.rig.caption().segments[0].text == "namaste doston"


def test_reject_keeps_caption_when_user_calls(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    s.chat()
    assert s.client.post(f"/projects/{PID}/diffs/d1/reject").status_code == 200
    assert s.client.post(f"/projects/{PID}/diffs/d1/approve").status_code == 409
    assert s.rig.caption().revision == 0


def test_approve_returns_409_when_stale(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT, EDIT])
    s.chat()
    s.chat()
    assert s.client.post(f"/projects/{PID}/diffs/d1/approve").status_code == 200
    assert s.client.post(f"/projects/{PID}/diffs/d2/approve").status_code == 409


def test_approve_returns_404_when_diff_unknown(tmp_path: Any) -> None:
    s = Setup(tmp_path, [])
    assert s.client.post(f"/projects/{PID}/diffs/zz/approve").status_code == 404
    assert s.client.post(f"/projects/{PID}/diffs/zz/reject").status_code == 404


def test_chat_range_limits_edit_when_user_sets_range(tmp_path: Any) -> None:
    far = json.dumps({"tool": "edit_caption", "args": {"segment_id": "s2", "text": "a b c d e f"}})
    s = Setup(tmp_path, [far])
    r = s.chat(range={"start": 0, "end": 4})
    assert r.json()["status"] == "error"
    assert r.json()["diff_ids"] == []


def test_chat_returns_501_when_agent_missing(tmp_path: Any) -> None:
    s = Setup(tmp_path, [], with_agent=False)
    assert s.chat().status_code == 501
    assert s.client.post(f"/projects/{PID}/diffs/d1/approve").status_code == 501


def test_get_diff_returns_proposal_when_pending(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    s.chat()
    r = s.client.get(f"/projects/{PID}/diffs/d1")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "d1"
    assert body["decision"] is None
    assert body["base_revision"] == 0
    assert body["diff"]["ops"][0]["kind"] == "edit_word_text"
    assert body["diff"]["touched"]["start"] == 0.0


def test_get_diff_shows_rejected_when_user_rejected(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    s.chat()
    s.client.post(f"/projects/{PID}/diffs/d1/reject")
    assert s.client.get(f"/projects/{PID}/diffs/d1").json()["decision"] == "rejected"


def test_get_diff_returns_404_when_unknown(tmp_path: Any) -> None:
    s = Setup(tmp_path, [])
    assert s.client.get(f"/projects/{PID}/diffs/zz").status_code == 404


def test_undo_reverts_approved_diff_when_user_undoes(tmp_path: Any) -> None:
    s = Setup(tmp_path, [EDIT])
    s.chat()
    s.client.post(f"/projects/{PID}/diffs/d1/approve")
    r = s.client.post(f"/projects/{PID}/captions/undo", json={"base_revision": 1})
    assert r.status_code == 200
    assert s.rig.caption().segments[0].text == "namaste dosto"
    assert s.rig.caption().revision == 2
