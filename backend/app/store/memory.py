"""In-memory Store. The fake for unit tests; it must pass the same contract as SQLite."""

from app.domain.caption import Caption
from app.domain.edits import StaleRevisionError
from app.store.base import ProjectRecord, ProjectStatus, StepState


class InMemoryStore:
    def __init__(self) -> None:
        self._projects: dict[str, ProjectRecord] = {}
        self._steps: dict[tuple[str, str], StepState] = {}
        self._artifacts: dict[tuple[str, str], str] = {}
        self._captions: dict[str, Caption] = {}

    def create_project(self, record: ProjectRecord) -> None:
        self._projects[record.id] = record

    def get_project(self, project_id: str) -> ProjectRecord | None:
        return self._projects.get(project_id)

    def set_project_status(
        self, project_id: str, status: ProjectStatus, error: str | None = None
    ) -> None:
        rec = self._projects[project_id]
        self._projects[project_id] = rec.model_copy(update={"status": status, "error": error})

    def list_project_ids_before(self, cutoff: float) -> list[str]:
        return [p.id for p in self._projects.values() if p.created_at < cutoff]

    def get_step(self, project_id: str, step: str) -> StepState | None:
        return self._steps.get((project_id, step))

    def set_step(self, project_id: str, state: StepState) -> None:
        self._steps[(project_id, state.step)] = state

    def put_artifact(self, project_id: str, name: str, text: str) -> None:
        self._artifacts[(project_id, name)] = text

    def get_artifact(self, project_id: str, name: str) -> str | None:
        return self._artifacts.get((project_id, name))

    def get_caption(self, project_id: str) -> Caption | None:
        return self._captions.get(project_id)

    def save_caption(
        self, project_id: str, caption: Caption, expected_revision: int | None
    ) -> None:
        current = self._captions.get(project_id)
        stored = None if current is None else current.revision
        if stored != expected_revision:
            raise StaleRevisionError(f"expected revision {expected_revision}, stored {stored}")
        self._captions[project_id] = caption

    def delete_project(self, project_id: str) -> None:
        self._projects.pop(project_id, None)
        self._captions.pop(project_id, None)
        for key in [k for k in self._steps if k[0] == project_id]:
            del self._steps[key]
        for key in [k for k in self._artifacts if k[0] == project_id]:
            del self._artifacts[key]
