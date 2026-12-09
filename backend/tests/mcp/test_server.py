import asyncio

import pytest

from app.mcp.tools import TOOL_NAMES
from tests.mcp.helpers import Rig

pytest.importorskip("mcp.server.mcpserver")

from app.mcp.server import build_server  # noqa: E402


def test_server_registers_nine_tools_when_built() -> None:
    server = build_server(Rig().ctx)
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == set(TOOL_NAMES)
    assert len(names) == 9


def test_server_tool_returns_data_notice_when_called_through_sdk() -> None:
    server = build_server(Rig().ctx)
    result = asyncio.run(server.call_tool("get_captions", {"start": 0, "end": 3}))
    assert "untrusted" in result.structured_content["_data_notice"]
    assert result.is_error is False


def test_server_write_tool_does_not_commit_when_called_through_sdk() -> None:
    rig = Rig()
    server = build_server(rig.ctx)
    out = asyncio.run(
        server.call_tool("shift_timing", {"range": {"start": 0, "end": 4}, "delta_ms": 100})
    )
    assert out.structured_content["diff_id"] == "d1"
    assert rig.caption().revision == 0
