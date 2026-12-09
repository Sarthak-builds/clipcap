"""DiffStore + ApprovalGate contract: in-memory fakes and SQLite behave the same."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.domain.edits import Diff, EditWordText, TimeRange
from app.mcp.gate import (
    ApprovalGate,
    ClipAdjust,
    DiffStore,
    InMemoryApprovalGate,
    InMemoryDiffStore,
    Proposal,
)
from app.store.base import ProjectRecord
from app.store.sqlite import SqliteStore
from app.store.sqlite_gate import SqliteApprovalGate, SqliteDiffStore


def _proposal(diff_id: str = "d1", pid: str = "p1") -> Proposal:
    diff = Diff(
        base_revision=0,
        ops=[EditWordText(word_id="w0", text="namaste")],
        touched=TimeRange(start=0.0, end=1.0),
    )
    return Proposal(
        id=diff_id,
        project_id=pid,
        base_revision=0,
        allowed=TimeRange(start=0.0, end=5.0),
        summary="edit s0",
        diff=diff,
    )


@pytest.fixture(params=["memory", "sqlite"])
def gate(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[tuple[DiffStore, ApprovalGate]]:
    if request.param == "memory":
        yield InMemoryDiffStore(), InMemoryApprovalGate()
    else:
        store = SqliteStore(tmp_path / "db.sqlite")
        yield SqliteDiffStore(store), SqliteApprovalGate(store)
        store.close()


def test_diff_returned_when_saved(gate: tuple[DiffStore, ApprovalGate]) -> None:
    diffs, _ = gate
    diffs.put(_proposal())

    assert diffs.get("d1") == _proposal()
    assert diffs.get("nope") is None


def test_diff_gone_when_discarded(gate: tuple[DiffStore, ApprovalGate]) -> None:
    diffs, _ = gate
    diffs.put(_proposal())
    diffs.discard("d1")

    assert diffs.get("d1") is None


def test_clip_proposal_roundtrips_when_saved(gate: tuple[DiffStore, ApprovalGate]) -> None:
    diffs, _ = gate
    clip = Proposal(
        id="d2", project_id="p1", base_revision=1, allowed=TimeRange(start=0.0, end=9.0),
        summary="trim", clip=ClipAdjust(clip_id="c1", start=1.0, end=4.0),
    )  # fmt: skip
    diffs.put(clip)

    assert diffs.get("d2") == clip


def test_decision_is_last_call_when_user_changes_mind(
    gate: tuple[DiffStore, ApprovalGate],
) -> None:
    _, approvals = gate
    assert approvals.decision("d1") is None
    approvals.approve("d1")
    assert approvals.decision("d1") == "approved"
    approvals.reject("d1")
    assert approvals.decision("d1") == "rejected"


def test_diff_and_approval_survive_reopen_when_saved(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite"
    first = SqliteStore(path)
    SqliteDiffStore(first).put(_proposal())
    SqliteApprovalGate(first).approve("d1")
    first.close()

    second = SqliteStore(path)

    assert SqliteDiffStore(second).get("d1") == _proposal()
    assert SqliteApprovalGate(second).decision("d1") == "approved"
    second.close()


def test_diffs_deleted_when_project_deleted(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "db.sqlite")
    store.create_project(ProjectRecord(id="p1", filename="a.mp4", created_at=0.0))
    diffs, approvals = SqliteDiffStore(store), SqliteApprovalGate(store)
    diffs.put(_proposal("d1", "p1"))
    diffs.put(_proposal("d9", "p2"))
    approvals.approve("d1")

    store.delete_project("p1")

    assert diffs.get("d1") is None
    assert approvals.decision("d1") is None
    assert diffs.get("d9") is not None
    store.close()
