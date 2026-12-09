"""Diff store and approval gate (ADR 0002). Protocols plus in-memory fakes.

A write tool stores a `Proposal`. Only the user's explicit call creates an Approval.
Both stores are process-local for now; a persistent store is out of scope (spec 07).
"""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.domain.edits import Diff, TimeRange

Decision = Literal["approved", "rejected"]


class ClipAdjust(BaseModel):
    model_config = ConfigDict(frozen=True)

    clip_id: str
    start: float
    end: float


class Proposal(BaseModel):
    """A proposed change. Exactly one of `diff` or `clip` is set."""

    model_config = ConfigDict(frozen=True)

    id: str
    project_id: str
    base_revision: int
    allowed: TimeRange
    summary: str
    diff: Diff | None = None
    clip: ClipAdjust | None = None


class DiffStore(Protocol):
    def put(self, proposal: Proposal) -> None: ...

    def get(self, diff_id: str) -> Proposal | None: ...

    def discard(self, diff_id: str) -> None: ...


class ApprovalGate(Protocol):
    def approve(self, diff_id: str) -> None: ...

    def reject(self, diff_id: str) -> None: ...

    def decision(self, diff_id: str) -> Decision | None: ...


class InMemoryDiffStore:
    def __init__(self) -> None:
        self._items: dict[str, Proposal] = {}

    def put(self, proposal: Proposal) -> None:
        self._items[proposal.id] = proposal

    def get(self, diff_id: str) -> Proposal | None:
        return self._items.get(diff_id)

    def discard(self, diff_id: str) -> None:
        self._items.pop(diff_id, None)


class InMemoryApprovalGate:
    def __init__(self) -> None:
        self._decisions: dict[str, Decision] = {}

    def approve(self, diff_id: str) -> None:
        self._decisions[diff_id] = "approved"

    def reject(self, diff_id: str) -> None:
        self._decisions[diff_id] = "rejected"

    def decision(self, diff_id: str) -> Decision | None:
        return self._decisions.get(diff_id)
