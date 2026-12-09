"""Store Protocol: project metadata, step state, artifacts and Caption JSON (architecture §3)."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.domain.caption import Caption
from app.domain.transcript import Lang

ProjectStatus = Literal["queued", "running", "done", "failed"]
StepStatus = Literal["pending", "running", "done", "failed"]


class ProjectRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    filename: str
    created_at: float
    status: ProjectStatus = "queued"
    # Hosted ASR is opt-in per project and off by default (ADR 0004).
    hosted_asr: bool = False
    language: Lang = "auto-hinglish"
    error: str | None = None


class StepState(BaseModel):
    model_config = ConfigDict(frozen=True)

    step: str
    status: StepStatus
    attempts: int = 0
    error: str | None = None


class Store(Protocol):
    def create_project(self, record: ProjectRecord) -> None: ...

    def get_project(self, project_id: str) -> ProjectRecord | None: ...

    def set_project_status(
        self, project_id: str, status: ProjectStatus, error: str | None = None
    ) -> None: ...

    def list_project_ids_before(self, cutoff: float) -> list[str]: ...

    def get_step(self, project_id: str, step: str) -> StepState | None: ...

    def set_step(self, project_id: str, state: StepState) -> None: ...

    def put_artifact(self, project_id: str, name: str, text: str) -> None: ...

    def get_artifact(self, project_id: str, name: str) -> str | None: ...

    def get_caption(self, project_id: str) -> Caption | None: ...

    def save_caption(
        self, project_id: str, caption: Caption, expected_revision: int | None
    ) -> None:
        """Compare-and-swap. `None` means no caption must exist yet.

        Raises `StaleRevisionError` when the stored revision differs.
        """
        ...

    def delete_project(self, project_id: str) -> None: ...
