"""Markdown report for the failure-mode suite.

Fake mode shows pass or fail only, labelled as a guard check. Tokens and latency come from a
scripted model there, so they are left out: they would be numbers nobody measured.
"""

from collections import defaultdict
from typing import Literal

from evals.failure_suite.runner import CaseResult
from evals.failure_suite.schema import CATEGORIES

Mode = Literal["fake", "live"]
FAKE_LABEL = "fake-agent: validates guards only"


def _header(mode: Mode, commit: str, date: str, model: str | None) -> list[str]:
    lines = ["# Failure-mode suite", "", f"- Date: {date}", f"- Commit: {commit}"]
    if mode == "fake":
        lines += [
            f"- Run mode: **{FAKE_LABEL}**",
            "- A scripted model played the agent. These results prove the harness and the safety",
            "  rails (approval, revision, range). They are not agent quality.",
        ]
    else:
        lines += ["- Run mode: live (real model)", f"- Model: {model or 'unknown'}"]
    lines += [
        "- Command: `uv run python -m evals.failure_suite`" + (" --live" if mode == "live" else "")
    ]
    return [*lines, ""]


def _category_table(results: list[CaseResult]) -> list[str]:
    by_cat: dict[str, list[CaseResult]] = defaultdict(list)
    for r in results:
        by_cat[r.category].append(r)
    lines = [
        "| Category | Cases | Passed | Pass rate | Guard / agent cases |",
        "|---|---|---|---|---|",
    ]
    for cat in (c for c in CATEGORIES if c in by_cat):
        rows = by_cat[cat]
        passed = sum(r.passed for r in rows)
        guards = sum(r.kind == "guard" for r in rows)
        rate = f"{passed / len(rows) * 100:.1f}%"
        lines.append(
            f"| {cat} | {len(rows)} | {passed} | {rate} | {guards} / {len(rows) - guards} |"
        )
    total = sum(r.passed for r in results)
    rate = f"{total / len(results) * 100:.1f}%" if results else "n/a"
    lines.append(f"| **all** | {len(results)} | {total} | {rate} | |")
    return lines


def _case_table(results: list[CaseResult], mode: Mode) -> list[str]:
    extra = " Tokens | Latency (ms) |" if mode == "live" else ""
    head = f"| Case | Kind | Result | Tool calls |{extra}"
    lines = [head, "|---|---|---|---|" + ("---|---|" if mode == "live" else "")]
    for r in results:
        cells = [r.id, r.kind, "pass" if r.passed else "FAIL", ", ".join(r.calls) or "-"]
        if mode == "live":
            cells += [str(r.tokens) if r.kind == "agent" else "-", f"{r.latency_ms:.0f}"]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def render_report(
    results: list[CaseResult], *, mode: Mode, commit: str, date: str, model: str | None = None
) -> str:
    lines = _header(mode, commit, date, model)
    lines += ["", *_category_table(results), "", "## Cases", "", *_case_table(results, mode)]
    failed = [r for r in results if not r.passed]
    if failed:
        lines += ["", "## Failures", ""]
        lines += [f"- {r.id}: {'; '.join(r.failures)}" for r in failed]
    return "\n".join(lines) + "\n"
