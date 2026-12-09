"""Persistent DiffStore and ApprovalGate on the SQLite Store (ADR 0002).

Proposals and decisions survive a restart. The in-memory versions in `mcp/gate.py`
stay for unit tests. Both adapters share the Store's one connection.
"""

from app.mcp.gate import Decision, Proposal
from app.store.sqlite import SqliteStore


class SqliteDiffStore:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def put(self, proposal: Proposal) -> None:
        self._store.put_diff(proposal.id, proposal.project_id, proposal.model_dump_json())

    def get(self, diff_id: str) -> Proposal | None:
        body = self._store.get_diff(diff_id)
        return None if body is None else Proposal.model_validate_json(body)

    def discard(self, diff_id: str) -> None:
        self._store.discard_diff(diff_id)


class SqliteApprovalGate:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def approve(self, diff_id: str) -> None:
        self._store.set_decision(diff_id, "approved")

    def reject(self, diff_id: str) -> None:
        self._store.set_decision(diff_id, "rejected")

    def decision(self, diff_id: str) -> Decision | None:
        value = self._store.get_decision(diff_id)
        if value == "approved":
            return "approved"
        return "rejected" if value == "rejected" else None
