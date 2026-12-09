"""Undo history for Caption JSON. One stack per project, kept as a Store artifact.

Each entry holds the Caption as it was before one saved edit, and the revision that edit
produced. Undo is valid only while the current revision equals the top entry's
`after_revision`: if the Caption changed any other way, the entry no longer matches.
"""

from pydantic import BaseModel, ConfigDict

from app.domain.caption import Caption
from app.store.base import Store

ARTIFACT = "undo_stack"
MAX_ENTRIES = 20


class HistoryEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    after_revision: int
    before: Caption


class HistoryStack(BaseModel):
    model_config = ConfigDict(frozen=True)

    entries: list[HistoryEntry] = []


def load(store: Store, project_id: str) -> list[HistoryEntry]:
    text = store.get_artifact(project_id, ARTIFACT)
    return HistoryStack.model_validate_json(text).entries if text else []


def _save(store: Store, project_id: str, entries: list[HistoryEntry]) -> None:
    store.put_artifact(project_id, ARTIFACT, HistoryStack(entries=entries).model_dump_json())


def push(store: Store, project_id: str, before: Caption, after_revision: int) -> None:
    """Record that an edit turned `before` into revision `after_revision`."""
    entries = [*load(store, project_id), HistoryEntry(after_revision=after_revision, before=before)]
    _save(store, project_id, entries[-MAX_ENTRIES:])


def top_for(store: Store, project_id: str, current_revision: int) -> HistoryEntry | None:
    """The entry that undo would restore, or None when nothing matches the current revision."""
    entries = load(store, project_id)
    if entries and entries[-1].after_revision == current_revision:
        return entries[-1]
    return None


def pop(store: Store, project_id: str, new_revision: int) -> None:
    """Drop the top entry after an undo that produced `new_revision`.

    The entry below now ends at the restored state, so it points at the new revision.
    """
    entries = load(store, project_id)
    top = entries.pop()
    if entries and entries[-1].after_revision == top.before.revision:
        entries[-1] = entries[-1].model_copy(update={"after_revision": new_revision})
    _save(store, project_id, entries)
