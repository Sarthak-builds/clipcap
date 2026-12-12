import importlib.util
import json
from typing import Any

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("fastapi") is None or importlib.util.find_spec("langgraph") is None,
    reason="needs the `api` and `agent` extras",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.adapters.llm import LlmConfigError  # noqa: E402
from app.adapters.llm.gemini import HttpReply  # noqa: E402
from app.api.routes import ApiDeps, create_app  # noqa: E402
from app.api.security import RateLimiter  # noqa: E402
from app.api.wiring import build_agent_deps  # noqa: E402
from app.config import Settings  # noqa: E402
from app.store.media import LocalMediaStore  # noqa: E402
from tests.fakes import FakeMediaTool, FakeSdk  # noqa: E402
from tests.mcp.helpers import PID, Rig  # noqa: E402

KEYED = {"ANTHROPIC_API_KEY": "k", "CLIPFORGE_LLM_MODEL_AGENT": "model-x"}  # noqa: S106
EDIT = json.dumps({"tool": "edit_caption", "args": {"segment_id": "s0", "text": "namaste doston"}})


def test_agent_is_none_when_api_key_missing() -> None:
    assert build_agent_deps({}, Settings()) is None


def test_agent_config_error_when_model_missing() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_MODEL_AGENT"):
        build_agent_deps({"ANTHROPIC_API_KEY": "k"}, Settings())


def _client(tmp_path: Any, agent: Any, rig: Rig) -> TestClient:
    deps = ApiDeps(
        settings=Settings(data_dir=tmp_path),
        store=rig.store,
        media=LocalMediaStore(tmp_path),
        media_tool=FakeMediaTool(),
        queue=None,  # type: ignore[arg-type]
        limiter=RateLimiter(limit=1000, clock=lambda: 0.0),
        clock=lambda: 0.0,
        agent=agent,
    )
    return TestClient(create_app(deps))


def test_chat_returns_501_when_agent_not_configured(tmp_path: Any) -> None:
    rig = Rig()
    r = _client(tmp_path, None, rig).post(f"/projects/{PID}/chat", json={"message": "hi"})

    assert r.status_code == 501
    assert "agent" in r.json()["detail"]


def test_agent_wired_when_key_and_model_set(tmp_path: Any) -> None:
    rig = Rig()
    sdk = FakeSdk([EDIT])
    agent = build_agent_deps(KEYED, Settings(agent_token_cap=500), client=sdk)
    assert agent is not None

    r = _client(tmp_path, agent, rig).post(f"/projects/{PID}/chat", json={"message": "fix s0"})

    assert r.status_code == 200
    assert r.json()["status"] == "awaiting_approval"
    assert sdk.models == ["model-x"]
    assert rig.caption().revision == 0


def test_agent_stops_with_cost_cap_when_token_cap_tiny(tmp_path: Any) -> None:
    rig = Rig()
    sdk = FakeSdk([EDIT])
    agent = build_agent_deps(KEYED, Settings(agent_token_cap=1), client=sdk)
    assert agent is not None

    r = _client(tmp_path, agent, rig).post(f"/projects/{PID}/chat", json={"message": "fix s0"})

    assert r.json()["status"] == "cost_cap"


def test_agent_uses_given_gate_when_provided() -> None:
    rig = Rig()
    agent = build_agent_deps(KEYED, Settings(), rig.diffs, rig.approvals, client=FakeSdk([]))

    assert agent is not None
    assert agent.diffs is rig.diffs
    assert agent.approvals is rig.approvals


class _GeminiHttp:
    def __init__(self, text: str) -> None:
        self._text = text
        self.urls: list[str] = []

    def post_json(self, url: str, *, headers: Any, body: Any) -> HttpReply:
        self.urls.append(url)
        reply = {
            "candidates": [{"content": {"parts": [{"text": self._text}]}}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 5},
        }
        return HttpReply(200, {}, reply)


GEMINI = {"GEMINI_API_KEY": "g", "CLIPFORGE_LLM_MODEL_AGENT": "model-g"}  # noqa: S106


def test_agent_wired_when_only_gemini_key_set(tmp_path: Any) -> None:
    rig = Rig()
    http = _GeminiHttp(EDIT)
    agent = build_agent_deps(GEMINI, Settings(agent_token_cap=500), llm_http=http)
    assert agent is not None

    r = _client(tmp_path, agent, rig).post(f"/projects/{PID}/chat", json={"message": "fix s0"})

    assert r.json()["status"] == "awaiting_approval"
    assert http.urls == [
        "https://generativelanguage.googleapis.com/v1beta/models/model-g:generateContent"
    ]


def test_agent_config_error_when_gemini_model_missing() -> None:
    with pytest.raises(LlmConfigError, match="CLIPFORGE_LLM_MODEL_AGENT"):
        build_agent_deps({"GEMINI_API_KEY": "g"}, Settings())
