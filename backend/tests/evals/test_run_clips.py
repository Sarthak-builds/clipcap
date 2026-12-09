import json
from pathlib import Path

import pytest

from evals.run_clips import (
    NoReviewedRangesError,
    VideoResult,
    evaluate_video,
    iou,
    load_reviewed,
    main,
    render_report,
)
from tests.test_clip_finder import ScoringLlm, make_caption


def test_iou_when_ranges_overlap_returns_ratio() -> None:
    assert iou((0.0, 10.0), (5.0, 15.0)) == pytest.approx(5 / 15)


def test_iou_when_disjoint_returns_zero() -> None:
    assert iou((0.0, 1.0), (2.0, 3.0)) == 0.0


def test_iou_when_identical_returns_one() -> None:
    assert iou((2.0, 8.0), (2.0, 8.0)) == 1.0


def test_evaluate_video_when_clips_found_reports_best_iou_and_cut_count() -> None:
    caption = make_caption(60)
    clips = ScoringLlm()
    res = evaluate_video("v1", caption, [(0.0, 20.0), (500.0, 520.0)], clips)
    assert res.n_clips >= 3
    assert len(res.best_ious) == 2
    assert res.best_ious[1] == 0.0  # no clip near 500 s
    assert 0.0 <= res.best_ious[0] <= 1.0
    assert res.mid_cuts == 0


def test_render_report_lists_iou_and_cut_rate() -> None:
    rows = [VideoResult("a", [0.5, 0.25], 4, 1), VideoResult("b", [0.75], 6, 0)]
    text = render_report(rows, model="m-x", commit="abc123", ranges="ranges.json")
    assert "m-x" in text and "abc123" in text
    assert "| a |" in text and "| b |" in text
    assert "Mean best IoU: 0.500" in text
    assert "Mid-sentence cut rate: 0.100" in text  # 1 of 10 clips


def _write(path: Path, status: str) -> None:
    path.write_text(
        json.dumps({"videos": [{"id": "v1", "review_status": status, "ranges": [[0, 20]]}]}),
        encoding="utf-8",
    )


def test_load_reviewed_when_none_reviewed_raises(tmp_path: Path) -> None:
    f = tmp_path / "r.json"
    _write(f, "unreviewed")
    with pytest.raises(NoReviewedRangesError):
        load_reviewed(f)


def test_load_reviewed_when_reviewed_returns_ranges(tmp_path: Path) -> None:
    f = tmp_path / "r.json"
    _write(f, "reviewed")
    assert load_reviewed(f)[0].ranges == [(0.0, 20.0)]


def test_main_when_no_reviewed_ranges_exits_1_and_writes_nothing(tmp_path: Path) -> None:
    f, out = tmp_path / "r.json", tmp_path / "clips.md"
    _write(f, "unreviewed")
    code = main(["--ranges", str(f), "--captions", str(tmp_path), "--out", str(out)])
    assert code == 1
    assert not out.exists()
