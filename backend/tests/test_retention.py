import io
from pathlib import Path

from app.services.retention import purge_expired
from app.store.base import ProjectRecord
from app.store.media import LocalMediaStore
from app.store.memory import InMemoryStore

DAY = 86400.0
OLD, NEW = "a" * 32, "b" * 32


def test_purge_deletes_only_expired_projects_when_run(tmp_path: Path) -> None:
    store, media = InMemoryStore(), LocalMediaStore(tmp_path)
    for pid, created in ((OLD, 0.0), (NEW, 9 * DAY)):
        store.create_project(ProjectRecord(id=pid, filename="a.mp4", created_at=created))
        media.save_upload(pid, ".mp4", io.BytesIO(b"x"), 10)
    deleted = purge_expired(store, media, now=10 * DAY, retention_days=7)
    assert deleted == [OLD]
    assert store.get_project(OLD) is None
    assert store.get_project(NEW) is not None
    assert not (tmp_path / "projects" / OLD).exists()
    assert (tmp_path / "projects" / NEW).exists()


def test_purge_deletes_nothing_when_all_fresh(tmp_path: Path) -> None:
    store, media = InMemoryStore(), LocalMediaStore(tmp_path)
    store.create_project(ProjectRecord(id=NEW, filename="a.mp4", created_at=9 * DAY))
    assert purge_expired(store, media, now=10 * DAY, retention_days=7) == []
