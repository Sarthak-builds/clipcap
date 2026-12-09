import io
from pathlib import Path

import pytest

from app.store.media import LocalMediaStore, UploadTooLargeError

PID = "a" * 32


def test_media_store_saves_upload_when_within_limit(tmp_path: Path) -> None:
    media = LocalMediaStore(tmp_path)
    path = media.save_upload(PID, ".mp4", io.BytesIO(b"x" * 10), max_bytes=100)
    assert path.read_bytes() == b"x" * 10
    assert path.is_relative_to(tmp_path)


def test_media_store_removes_partial_file_when_upload_too_large(tmp_path: Path) -> None:
    media = LocalMediaStore(tmp_path)
    with pytest.raises(UploadTooLargeError):
        media.save_upload(PID, ".mp4", io.BytesIO(b"x" * 101), max_bytes=100)
    assert not (tmp_path / "projects" / PID).exists()


def test_media_store_deletes_upload_and_outputs_when_project_deleted(tmp_path: Path) -> None:
    media = LocalMediaStore(tmp_path)
    media.save_upload(PID, ".mp4", io.BytesIO(b"x"), max_bytes=100)
    (media.outputs_dir(PID) / "a.srt").write_text("x")
    media.delete(PID)
    assert not (tmp_path / "projects" / PID).exists()


def test_media_store_rejects_id_when_not_hex(tmp_path: Path) -> None:
    media = LocalMediaStore(tmp_path)
    with pytest.raises(ValueError, match="project id"):
        media.work_dir("../evil")


def test_media_store_delete_is_quiet_when_project_missing(tmp_path: Path) -> None:
    LocalMediaStore(tmp_path).delete(PID)
