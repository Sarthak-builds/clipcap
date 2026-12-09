import pytest

from app.api.queue import InlineQueue, RqQueue


def test_inline_queue_runs_job_when_enqueued() -> None:
    ran: list[str] = []
    InlineQueue(ran.append).enqueue("p1")
    assert ran == ["p1"]


class FakeRq:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def enqueue(self, func: str, *args: str, **kwargs: object) -> object:
        self.calls.append((func, args))
        return None


def test_rq_queue_enqueues_job_by_import_path_when_enqueued() -> None:
    fake = FakeRq()
    RqQueue(fake).enqueue("p1")
    assert fake.calls == [("app.api.worker.run_project_job", ("p1",))]


def test_inline_queue_runs_render_job_when_render_enqueued() -> None:
    ran: list[str] = []
    InlineQueue(lambda _p: None, ran.append).enqueue_render("p1")
    assert ran == ["p1"]


def test_inline_queue_raises_when_render_job_not_configured() -> None:
    with pytest.raises(RuntimeError, match="render"):
        InlineQueue(lambda _p: None).enqueue_render("p1")


def test_rq_queue_enqueues_render_by_import_path_when_render_enqueued() -> None:
    fake = FakeRq()
    RqQueue(fake).enqueue_render("p1")
    assert fake.calls == [("app.api.worker.run_render_job", ("p1",))]
