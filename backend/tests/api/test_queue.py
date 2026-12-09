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
