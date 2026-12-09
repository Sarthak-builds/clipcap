"""Store contract: the same tests run on the in-memory fake and on SQLite."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.domain.caption import Caption, Segment, Video, Word
from app.domain.edits import StaleRevisionError
from app.store.base import ProjectRecord, StepState, Store
from app.store.memory import InMemoryStore
from app.store.sqlite import SqliteStore


@pytest.fixture(params=["memory", "sqlite"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Store]:
    if request.param == "memory":
        yield InMemoryStore()
    else:
        s = SqliteStore(tmp_path / "db.sqlite")
        yield s
        s.close()


def _project(pid: str = "p1", created_at: float = 100.0) -> ProjectRecord:
    return ProjectRecord(id=pid, filename="a.mp4", created_at=created_at)


def _caption(pid: str = "p1", revision: int = 0) -> Caption:
    word = Word(id="w0", text="namaste", start=0.0, end=1.0)
    seg = Segment(id="s0", start=0.0, end=1.0, words=[word])
    return Caption(
        project_id=pid,
        video=Video(path="x", duration_s=2.0),
        language="hi",
        script="romanized",
        segments=[seg],
        revision=revision,
    )


def test_store_returns_project_when_created(store: Store) -> None:
    store.create_project(_project())
    got = store.get_project("p1")
    assert got is not None
    assert got.filename == "a.mp4"
    assert got.status == "queued"
    assert got.hosted_asr is False


def test_store_returns_none_when_project_unknown(store: Store) -> None:
    assert store.get_project("nope") is None


def test_store_updates_status_when_set(store: Store) -> None:
    store.create_project(_project())
    store.set_project_status("p1", "failed", "boom")
    got = store.get_project("p1")
    assert got is not None
    assert (got.status, got.error) == ("failed", "boom")


def test_store_lists_only_projects_created_before_cutoff(store: Store) -> None:
    store.create_project(_project("old", 10.0))
    store.create_project(_project("new", 500.0))
    assert store.list_project_ids_before(100.0) == ["old"]


def test_store_keeps_step_state_when_saved(store: Store) -> None:
    store.create_project(_project())
    assert store.get_step("p1", "transcribe") is None
    store.set_step("p1", StepState(step="transcribe", status="done", attempts=2))
    got = store.get_step("p1", "transcribe")
    assert got is not None
    assert (got.status, got.attempts) == ("done", 2)


def test_store_keeps_artifact_when_saved(store: Store) -> None:
    store.create_project(_project())
    store.put_artifact("p1", "transcript", "{}")
    assert store.get_artifact("p1", "transcript") == "{}"
    assert store.get_artifact("p1", "other") is None


def test_store_saves_caption_when_first_write(store: Store) -> None:
    store.create_project(_project())
    store.save_caption("p1", _caption(), expected_revision=None)
    assert store.get_caption("p1") == _caption()


def test_store_saves_caption_when_revision_matches(store: Store) -> None:
    store.create_project(_project())
    store.save_caption("p1", _caption(), expected_revision=None)
    store.save_caption("p1", _caption(revision=1), expected_revision=0)
    got = store.get_caption("p1")
    assert got is not None
    assert got.revision == 1


def test_store_rejects_caption_when_revision_stale(store: Store) -> None:
    store.create_project(_project())
    store.save_caption("p1", _caption(revision=3), expected_revision=None)
    with pytest.raises(StaleRevisionError):
        store.save_caption("p1", _caption(revision=1), expected_revision=0)
    got = store.get_caption("p1")
    assert got is not None
    assert got.revision == 3


def test_store_deletes_all_rows_when_project_deleted(store: Store) -> None:
    store.create_project(_project())
    store.save_caption("p1", _caption(), expected_revision=None)
    store.set_step("p1", StepState(step="transcribe", status="done"))
    store.put_artifact("p1", "transcript", "{}")
    store.delete_project("p1")
    assert store.get_project("p1") is None
    assert store.get_caption("p1") is None
    assert store.get_step("p1", "transcribe") is None
    assert store.get_artifact("p1", "transcript") is None
