from evals.report import ClipScore, ModelResult, ReportHeader, render_report

HEADER = ReportHeader(
    date="2026-12-09", commit="abc1234", manifest_version="sha256:deadbeef", command="cmd"
)


def score(clip_id: str, lang: str, wer: float, cost: float | None = None) -> ClipScore:
    return ClipScore(clip_id, lang, wer, latency_s=2.0, cost_usd=cost, error=None)


def test_report_when_two_models_sorted_by_wer() -> None:
    worse = ModelResult("slow-model", "MIT", [score("a", "hi", 0.40)])
    better = ModelResult("good-model", "Apache-2.0", [score("a", "hi", 0.10)])

    text = render_report(HEADER, [worse, better])

    summary = text.split("## Summary")[1].split("##")[0]
    assert summary.index("good-model") < summary.index("slow-model")


def test_report_when_header_states_date_commit_manifest_command() -> None:
    text = render_report(HEADER, [ModelResult("m", "MIT", [score("a", "hi", 0.1)])])

    for part in ("2026-12-09", "abc1234", "sha256:deadbeef", "`cmd`"):
        assert part in text


def test_report_when_languages_differ_gives_row_per_language() -> None:
    result = ModelResult("m", "MIT", [score("a", "hi", 0.2), score("b", "en", 0.4)])

    text = render_report(HEADER, [result])

    assert "| hi | 1 | 0 | 20.0% |" in text
    assert "| en | 1 | 0 | 40.0% |" in text
    assert "| all | 2 | 0 | 30.0% |" in text


def test_report_when_no_cost_known_shows_na_not_zero() -> None:
    text = render_report(HEADER, [ModelResult("m", "MIT", [score("a", "hi", 0.2)])])

    assert "n/a" in text


def test_report_when_cost_known_sums_cost() -> None:
    scores = [score("a", "hi", 0.2, cost=0.01), score("b", "hi", 0.2, cost=0.02)]

    text = render_report(HEADER, [ModelResult("m", "MIT", scores)])

    assert "$0.0300" in text


def test_report_when_clip_failed_counts_failure_and_skips_wer() -> None:
    failed = ClipScore("b", "hi", None, latency_s=1.0, cost_usd=None, error="too long")
    result = ModelResult("m", "MIT", [score("a", "hi", 0.2), failed])

    text = render_report(HEADER, [result])

    assert "| hi | 1 | 1 | 20.0% |" in text
