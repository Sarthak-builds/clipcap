"""JobQueue Protocol with an inline fake and an RQ + Redis implementation (architecture §1)."""

from collections.abc import Callable
from typing import Protocol

WORKER_JOB = "app.api.worker.run_project_job"


class JobQueue(Protocol):
    def enqueue(self, project_id: str) -> None: ...


class InlineQueue:
    """Runs the job at once, in process. For tests and local dev without Redis."""

    def __init__(self, run: Callable[[str], object]) -> None:
        self._run = run

    def enqueue(self, project_id: str) -> None:
        self._run(project_id)


class RqLike(Protocol):
    def enqueue(self, func: str, /, *args: str, **kwargs: object) -> object: ...


class RqQueue:
    """RQ queue. The job runs by import path, so the API never imports worker code."""

    def __init__(self, queue: RqLike) -> None:
        self._queue = queue

    @classmethod
    def from_url(cls, redis_url: str, name: str = "clipforge") -> "RqQueue":
        # Lazy imports: the optional `api` extra is not needed for core CI.
        from redis import Redis
        from rq import Queue

        return cls(Queue(name, connection=Redis.from_url(redis_url)))  # pyright: ignore[reportUnknownMemberType]

    def enqueue(self, project_id: str) -> None:
        self._queue.enqueue(WORKER_JOB, project_id, job_timeout=3600)
