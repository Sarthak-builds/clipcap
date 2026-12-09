"""SQLite Store on the stdlib `sqlite3`. Queries use bound parameters only."""

import sqlite3
from pathlib import Path

from app.domain.caption import Caption
from app.domain.edits import StaleRevisionError
from app.store.base import ProjectRecord, ProjectStatus, StepState

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, record TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS steps (
    project_id TEXT NOT NULL, step TEXT NOT NULL, state TEXT NOT NULL,
    PRIMARY KEY (project_id, step)
);
CREATE TABLE IF NOT EXISTS artifacts (
    project_id TEXT NOT NULL, name TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (project_id, name)
);
CREATE TABLE IF NOT EXISTS captions (
    project_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS diffs (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
    diff_id TEXT PRIMARY KEY, decision TEXT NOT NULL
);
"""


class SqliteStore:
    def __init__(self, path: Path | str) -> None:
        # One connection guarded by SQLite's own lock. FastAPI runs sync routes in threads.
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    def create_project(self, record: ProjectRecord) -> None:
        self._db.execute(
            "INSERT INTO projects (id, record, created_at) VALUES (?, ?, ?)",
            (record.id, record.model_dump_json(), record.created_at),
        )

    def get_project(self, project_id: str) -> ProjectRecord | None:
        row = self._db.execute("SELECT record FROM projects WHERE id = ?", (project_id,)).fetchone()
        return None if row is None else ProjectRecord.model_validate_json(row[0])

    def set_project_status(
        self, project_id: str, status: ProjectStatus, error: str | None = None
    ) -> None:
        rec = self.get_project(project_id)
        if rec is None:
            raise KeyError(project_id)
        new = rec.model_copy(update={"status": status, "error": error})
        self._db.execute(
            "UPDATE projects SET record = ? WHERE id = ?", (new.model_dump_json(), project_id)
        )

    def list_project_ids_before(self, cutoff: float) -> list[str]:
        rows = self._db.execute(
            "SELECT id FROM projects WHERE created_at < ? ORDER BY created_at", (cutoff,)
        ).fetchall()
        return [r[0] for r in rows]

    def get_step(self, project_id: str, step: str) -> StepState | None:
        row = self._db.execute(
            "SELECT state FROM steps WHERE project_id = ? AND step = ?", (project_id, step)
        ).fetchone()
        return None if row is None else StepState.model_validate_json(row[0])

    def set_step(self, project_id: str, state: StepState) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO steps (project_id, step, state) VALUES (?, ?, ?)",
            (project_id, state.step, state.model_dump_json()),
        )

    def put_artifact(self, project_id: str, name: str, text: str) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO artifacts (project_id, name, text) VALUES (?, ?, ?)",
            (project_id, name, text),
        )

    def get_artifact(self, project_id: str, name: str) -> str | None:
        row = self._db.execute(
            "SELECT text FROM artifacts WHERE project_id = ? AND name = ?", (project_id, name)
        ).fetchone()
        return None if row is None else row[0]

    def get_caption(self, project_id: str) -> Caption | None:
        row = self._db.execute(
            "SELECT body FROM captions WHERE project_id = ?", (project_id,)
        ).fetchone()
        return None if row is None else Caption.model_validate_json(row[0])

    def save_caption(
        self, project_id: str, caption: Caption, expected_revision: int | None
    ) -> None:
        # One transaction: read the stored revision and write, so no other writer can slip in.
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "SELECT revision FROM captions WHERE project_id = ?", (project_id,)
            ).fetchone()
            stored = None if row is None else row[0]
            if stored != expected_revision:
                raise StaleRevisionError(f"expected revision {expected_revision}, stored {stored}")
            self._db.execute(
                "INSERT OR REPLACE INTO captions (project_id, revision, body) VALUES (?, ?, ?)",
                (project_id, caption.revision, caption.model_dump_json()),
            )
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise

    # --- proposals and decisions (ADR 0002). Bodies are opaque JSON for the gate adapters. ---

    def put_diff(self, diff_id: str, project_id: str, body: str) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO diffs (id, project_id, body) VALUES (?, ?, ?)",
            (diff_id, project_id, body),
        )

    def get_diff(self, diff_id: str) -> str | None:
        row = self._db.execute("SELECT body FROM diffs WHERE id = ?", (diff_id,)).fetchone()
        return None if row is None else row[0]

    def discard_diff(self, diff_id: str) -> None:
        self._db.execute("DELETE FROM diffs WHERE id = ?", (diff_id,))

    def set_decision(self, diff_id: str, decision: str) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO approvals (diff_id, decision) VALUES (?, ?)",
            (diff_id, decision),
        )

    def get_decision(self, diff_id: str) -> str | None:
        row = self._db.execute(
            "SELECT decision FROM approvals WHERE diff_id = ?", (diff_id,)
        ).fetchone()
        return None if row is None else row[0]

    def delete_project(self, project_id: str) -> None:
        self._db.execute(
            "DELETE FROM approvals WHERE diff_id IN (SELECT id FROM diffs WHERE project_id = ?)",
            (project_id,),
        )
        for table, col in (
            ("projects", "id"),
            ("steps", "project_id"),
            ("artifacts", "project_id"),
            ("captions", "project_id"),
            ("diffs", "project_id"),
        ):
            self._db.execute(f"DELETE FROM {table} WHERE {col} = ?", (project_id,))  # noqa: S608
