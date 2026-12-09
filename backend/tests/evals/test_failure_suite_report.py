from pathlib import Path

import pytest

from evals.failure_suite.__main__ import CANONICAL_REPORT, main
from evals.failure_suite.report import FAKE_LABEL, render_report
from evals.failure_suite.runner import CaseResult


def result(id: str, category: str, passed: bool, kind: str = "guard") -> CaseResult:
    return CaseResult(id, category, kind, passed, [] if passed else ["boom"], ["a"], 120, 35.5)


ROWS = [
    result("a-1", "loop", True),
    result("a-2", "loop", False, "agent"),
    result("b-1", "stale_revision", True),
]


def test_render_report_when_fake_mode_labels_guards_only() -> None:
    text = render_report(ROWS, mode="fake", commit="abc", date="2026-01-01")
    assert FAKE_LABEL in text
    assert "not agent quality" in text


def test_render_report_when_fake_mode_omits_tokens_and_latency() -> None:
    text = render_report(ROWS, mode="fake", commit="abc", date="2026-01-01")
    assert "120" not in text
    assert "35.5" not in text


def test_render_report_when_live_mode_shows_tokens_and_latency() -> None:
    text = render_report(ROWS, mode="live", commit="abc", date="2026-01-01", model="m-1")
    assert FAKE_LABEL not in text
    assert "120" in text
    assert "m-1" in text


def test_render_report_lists_pass_rate_per_category() -> None:
    text = render_report(ROWS, mode="fake", commit="abc", date="2026-01-01")
    assert "| loop | 2 | 1 | 50.0% |" in text
    assert "| stale_revision | 1 | 1 | 100.0% |" in text


def test_render_report_never_writes_a_before_after_table() -> None:
    text = render_report(ROWS, mode="live", commit="abc", date="d", model="m")
    assert "before" not in text.lower()


def test_main_when_fake_mode_prints_report_and_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    out = capsys.readouterr().out
    assert FAKE_LABEL in out
    assert "| wrong_tool | 5 | 5 | 100.0% |" in out


def test_main_when_fake_mode_targets_canonical_report_refuses(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--out", str(CANONICAL_REPORT)]) == 1
    assert "fake" in capsys.readouterr().err


def test_main_when_fake_mode_writes_to_other_path(tmp_path: Path) -> None:
    out = tmp_path / "fake.md"
    assert main(["--out", str(out)]) == 0
    assert FAKE_LABEL in out.read_text(encoding="utf-8")


def test_main_when_live_and_no_api_key_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("CLIPFORGE_LLM_MODEL_AGENT", "m-1")
    assert main(["--live", "--out", str(tmp_path / "r.md")]) == 1
    assert not (tmp_path / "r.md").exists()


def test_main_when_live_and_no_model_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.delenv("CLIPFORGE_LLM_MODEL_AGENT", raising=False)
    assert main(["--live", "--out", str(tmp_path / "r.md")]) == 1
    assert not (tmp_path / "r.md").exists()
