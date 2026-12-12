"""CLI. Default is fake mode: a scripted model, printed to stdout, never the canonical report.

Run: uv run python -m evals.failure_suite [--live] [--out FILE]
`--live` needs ANTHROPIC_API_KEY and CLIPCAP_LLM_MODEL_AGENT. It runs the real agent and
writes docs/eval-reports/failure-modes.md. The guard cases run the same in both modes.
"""

import argparse
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from app.adapters.llm import ClaudeLlm, Llm, LlmConfigError, TokenBudget, model_for
from app.config import Settings
from evals.failure_suite.report import FAKE_LABEL, render_report
from evals.failure_suite.runner import LlmFactory, run_case, scripted_llm
from evals.failure_suite.schema import Case, CaseSchemaError, load_cases

CANONICAL_REPORT = (
    Path(__file__).resolve().parents[3] / "docs" / "eval-reports" / "failure-modes.md"
)


def _git_commit() -> str:
    proc = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() or "unknown"


def _live_factory(model: str) -> LlmFactory:
    def make(_case: Case, budget: TokenBudget) -> Llm:
        return ClaudeLlm(model, budget)

    return make


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="run the real agent (costs tokens)")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    factory, model = scripted_llm, None
    if args.live:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("error: --live needs ANTHROPIC_API_KEY; nothing written", file=sys.stderr)
            return 1
        try:
            model = model_for("agent", Settings.from_env(os.environ).llm)
        except LlmConfigError as exc:
            print(f"error: {exc}; nothing written", file=sys.stderr)
            return 1
        factory = _live_factory(model)
    elif args.out is not None and args.out.resolve() == CANONICAL_REPORT:
        print(f"error: fake mode ({FAKE_LABEL}) must not write {CANONICAL_REPORT}", file=sys.stderr)
        return 1
    try:
        cases = load_cases()
    except CaseSchemaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    results = [run_case(c, factory) for c in cases]
    text = render_report(
        results,
        mode="live" if args.live else "fake",
        commit=_git_commit(),
        date=date.today().isoformat(),
        model=model,
    )
    out = args.out or (CANONICAL_REPORT if args.live else None)
    if out is None:
        print(text)
    else:
        out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
