"""No-op tracer: the default when tracing is not configured."""

from collections.abc import Mapping

from app.services.agent import AgentTrace


class NoopTracer:
    """Implements both Tracer Protocols (quality loop `event`, agent `record`) and does nothing."""

    def event(self, name: str, attrs: Mapping[str, object]) -> None:
        return None

    def record(self, trace: AgentTrace) -> None:
        return None
