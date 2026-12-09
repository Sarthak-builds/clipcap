"""Build optional runtime parts from the environment (agent now; more in the worker).

Kept out of `main.py` so tests can build the agent with a fake SDK client.
"""

import logging
from collections.abc import Mapping
from typing import Any

from app.adapters.llm import ClaudeLlm, TokenBudget, model_for
from app.api.routes import AgentDeps
from app.config import Settings
from app.mcp.gate import ApprovalGate, DiffStore, InMemoryApprovalGate, InMemoryDiffStore
from app.mcp.tools import LocalToolClient, ToolContext
from app.services.agent import AgentTrace, EditingAgent

log = logging.getLogger("clipforge.agent")


class LogTracer:
    """Writes one structured log line per run. Langfuse replaces it in phase 09."""

    def record(self, trace: AgentTrace) -> None:
        log.info(
            "agent run",
            extra={
                "project_id": trace.project_id,
                "outcome": trace.outcome,
                "steps": trace.steps,
                "tokens": trace.tokens,
                "tool_calls": len(trace.tool_calls),
            },
        )


def build_agent_deps(
    env: Mapping[str, str],
    settings: Settings,
    diffs: DiffStore | None = None,
    approvals: ApprovalGate | None = None,
    client: Any = None,
) -> AgentDeps | None:
    """Return the agent wiring, or None when no API key is set (the route then gives 501).

    A key without `CLIPFORGE_LLM_MODEL_AGENT` raises `LlmConfigError`: a half-set
    config should fail at start, not at the first chat message.
    """
    if not env.get("ANTHROPIC_API_KEY"):
        return None
    model = model_for("agent", env)
    gate_diffs = diffs or InMemoryDiffStore()
    gate_approvals = approvals or InMemoryApprovalGate()
    tracer = LogTracer()

    def factory(ctx: ToolContext) -> EditingAgent:
        # A new budget per chat message: the cap limits one run, not the process lifetime.
        budget = TokenBudget(settings.agent_token_cap)
        llm = ClaudeLlm(model, budget=budget, client=client)
        return EditingAgent(llm, LocalToolClient(ctx), ctx.approvals, tracer, budget)

    return AgentDeps(gate_diffs, gate_approvals, factory)
