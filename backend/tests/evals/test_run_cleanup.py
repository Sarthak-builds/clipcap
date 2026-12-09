import json
from pathlib import Path

import pytest

from app.adapters.llm import FakeLlm
from app.domain.caption import Segment, Word
from evals.run_cleanup import ClipResult, NoReviewedClipsError, evaluate_clip, render_report, run


def _seg(texts: list[str]) -> Segment:
    words = [Word(id=f"w{i}", text=t, start=i, end=i + 0.9) for i, t in enumerate(texts)]
    return Segment(id="s0", start=0.0, end=len(texts) + 1.0, words=words)


def test_evaluate_clip_when_cleanup_fixes_word_lowers_wer() -> None:
    llm = FakeLlm([json.dumps(["kya", "haal", "hai"])])
    res = evaluate_clip("c1", [_seg(["kya", "hal", "hai"])], ["kya", "haal", "hai"], llm, {})
    assert res.wer_before == pytest.approx(1 / 3)
    assert res.wer_after == 0.0
    assert res.violations == 0


def test_evaluate_clip_when_llm_breaks_count_counts_violations_and_keeps_raw() -> None:
    llm = FakeLlm([json.dumps(["kya"]), json.dumps(["kya"])])
    res = evaluate_clip("c1", [_seg(["kya", "hal"])], ["kya", "haal"], llm, {})
    assert res.violations == 2
    assert res.fallbacks == 1
    assert res.wer_after == res.wer_before


def test_render_report_when_results_given_lists_means_and_totals() -> None:
    rows = [ClipResult("a", 0.5, 0.25, 1, 0, 4), ClipResult("b", 0.3, 0.15, 0, 0, 4)]
    text = render_report(rows, model="m-x", commit="abc123", manifest="manifest.json")
    assert "m-x" in text and "abc123" in text
    assert "| a |" in text and "| b |" in text
    assert "0.400" in text and "0.200" in text  # mean before / after
    assert "Violations: 1" in text


def test_run_when_no_reviewed_clips_raises(tmp_path: Path) -> None:
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({"clips": []}), encoding="utf-8")
    with pytest.raises(NoReviewedClipsError):
        run(manifest, tmp_path, tmp_path / "out.md", FakeLlm([]), "m-x", "abc")
