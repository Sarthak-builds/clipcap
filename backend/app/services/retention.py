"""Retention job: delete projects older than the retention age (architecture §8, FR-16)."""

import logging

from app.store.base import Store
from app.store.media import MediaStore

log = logging.getLogger("clipforge.retention")
_SECONDS_PER_DAY = 86400.0


def purge_expired(store: Store, media: MediaStore, now: float, retention_days: int) -> list[str]:
    """Delete files first, then rows, so a crash never leaves files without a row to find them."""
    cutoff = now - retention_days * _SECONDS_PER_DAY
    expired = store.list_project_ids_before(cutoff)
    for pid in expired:
        media.delete(pid)
        store.delete_project(pid)
        log.info("project purged", extra={"project_id": pid})
    return expired
