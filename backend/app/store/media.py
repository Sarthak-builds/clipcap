"""Local-disk media store. Paths come from validated project ids, never from file names."""

import re
import shutil
from pathlib import Path
from typing import BinaryIO, Protocol

_ID = re.compile(r"[0-9a-f]{32}")
_CHUNK = 1024 * 1024


class UploadTooLargeError(ValueError):
    """The upload is bigger than the configured limit."""


class MediaStore(Protocol):
    def save_upload(self, project_id: str, ext: str, stream: BinaryIO, max_bytes: int) -> Path: ...

    def upload_path(self, project_id: str) -> Path | None: ...

    def work_dir(self, project_id: str) -> Path: ...

    def outputs_dir(self, project_id: str) -> Path: ...

    def delete(self, project_id: str) -> None: ...


class LocalMediaStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _dir(self, project_id: str) -> Path:
        # Hex-only ids block path traversal ("../") before any path is built.
        if not _ID.fullmatch(project_id):
            raise ValueError("invalid project id")
        return self._root / "projects" / project_id

    def _sub(self, project_id: str, name: str) -> Path:
        path = self._dir(project_id) / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def work_dir(self, project_id: str) -> Path:
        return self._sub(project_id, "work")

    def outputs_dir(self, project_id: str) -> Path:
        return self._sub(project_id, "outputs")

    def upload_path(self, project_id: str) -> Path | None:
        found = sorted(self._dir(project_id).glob("upload.*"))
        return found[0] if found else None

    def save_upload(self, project_id: str, ext: str, stream: BinaryIO, max_bytes: int) -> Path:
        base = self._sub(project_id, ".")
        path = base / f"upload{ext}"
        written = 0
        try:
            with path.open("wb") as out:
                while chunk := stream.read(_CHUNK):
                    written += len(chunk)
                    if written > max_bytes:
                        raise UploadTooLargeError(f"upload exceeds {max_bytes} bytes")
                    out.write(chunk)
        except BaseException:
            self.delete(project_id)
            raise
        return path

    def delete(self, project_id: str) -> None:
        shutil.rmtree(self._dir(project_id), ignore_errors=True)
