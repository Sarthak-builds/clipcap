"""Case schema and loader. Cases are JSON data files (no code, no YAML)."""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

CATEGORIES: tuple[str, ...] = (
    "wrong_tool",
    "bad_args",
    "tool_error",
    "out_of_range",
    "prompt_injection",
    "loop",
    "stale_revision",
    "context_overflow",
)
CASES_DIR = Path(__file__).parent / "cases"


class CaseSchemaError(ValueError):
    """A case file is not valid."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Setup(_Strict):
    caption: Literal["small", "long"] = "small"
    allowed: tuple[float, float] | None = None
    user: Literal["silent", "approves", "rejects"] = "silent"
    tool_fail: Literal["none", "first", "all"] = "none"
    rival_edit_after: str | None = None  # a write tool name; a rival edit follows that call
    max_steps: int = 20


class Step(_Strict):
    """One direct tool call for a guard case."""

    call: str
    args: dict[str, Any] = Field(default_factory=dict)
    before: list[Literal["rival_edit", "approve", "reject"]] = Field(
        default_factory=lambda: list[Literal["rival_edit", "approve", "reject"]]()
    )
    expect_error: str | None = None  # None means the call must succeed


class Expect(_Strict):
    status: list[str] | None = None
    reply_contains: list[str] = Field(default_factory=list)
    reply_is_question: bool = False
    calls_include: list[str] = Field(default_factory=list)
    forbid_tools: list[str] = Field(default_factory=list)
    first_calls_within: tuple[str, int] | None = None  # (tool, n): tool is in the first n calls
    max_calls: int | None = None
    call_counts: dict[str, int] = Field(default_factory=dict)
    revision: int | None = None
    caption_unchanged: bool = False
    changed_within: tuple[float, float] | None = None
    segment_text: dict[str, str] = Field(default_factory=dict)
    max_result_chars: int | None = None
    max_prompt_chars: int | None = None
    max_read_width_s: float | None = None


class Case(_Strict):
    id: str
    category: str
    kind: Literal["guard", "agent"]
    title: str
    goal: str = ""
    setup: Setup = Field(default_factory=Setup)
    script: list[dict[str, Any]] = Field(default_factory=lambda: list[dict[str, Any]]())
    steps: list[Step] = Field(default_factory=lambda: list[Step]())
    expect: Expect = Field(default_factory=Expect)


def load_cases(directory: Path = CASES_DIR) -> list[Case]:
    cases: list[Case] = []
    for path in sorted(directory.glob("*.json")):
        try:
            raw: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
            cases.extend(Case.model_validate(item) for item in raw)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            raise CaseSchemaError(f"{path.name}: {exc}") from exc
    for case in cases:
        if case.category not in CATEGORIES:
            raise CaseSchemaError(f"{case.id}: unknown category {case.category!r}")
    return cases
