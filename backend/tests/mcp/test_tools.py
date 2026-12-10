from app.mcp.tools import TOOL_NAMES, call_tool
from tests.mcp.helpers import INJECTION, Rig


def test_write_tool_returns_diff_when_called() -> None:
    rig = Rig()
    before = rig.caption()
    out = call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "namaste doston"})
    assert out["diff_id"] == "d1"
    assert out["base_revision"] == 0
    assert rig.caption() == before


def test_all_nine_tools_callable_when_dispatched() -> None:
    rig = Rig()
    calls: dict[str, dict[str, object]] = {
        "get_captions": {"start": 0, "end": 20},
        "find_low_confidence": {"threshold": 0.5},
        "search_words": {"query": "topic", "lang": None},
        "list_clips": {},
        "edit_caption": {"segment_id": "s0", "text": "namaste doston"},
        "set_style": {"target": "s1", "style": "loud"},
        "shift_timing": {"range": {"start": 0, "end": 4}, "delta_ms": 100},
        "adjust_clip": {"clip_id": "c1", "start": 1.0, "end": 7.0},
        "apply_diff": {"diff_id": "d1"},
    }
    assert set(calls) == set(TOOL_NAMES)
    assert len(TOOL_NAMES) == 9
    for name, args in calls.items():
        out = call_tool(rig.ctx, name, args)
        assert "error" not in out or name == "apply_diff", (name, out)


def test_read_tool_labels_data_when_segment_has_injection_text() -> None:
    rig = Rig()
    out = call_tool(rig.ctx, "get_captions", {"start": 9, "end": 20})
    assert "untrusted" in str(out["_data_notice"])
    assert INJECTION in str(out["segments"])
    assert rig.caption().revision == 0


def test_find_low_confidence_returns_only_weak_segments_when_threshold_set() -> None:
    out = call_tool(Rig().ctx, "find_low_confidence", {"threshold": 0.5})
    assert [s["id"] for s in out["segments"]] == ["s1"]


def test_search_words_filters_by_language_when_lang_given() -> None:
    rig = Rig()
    assert len(call_tool(rig.ctx, "search_words", {"query": "DOSTO"})["words"]) == 1
    assert call_tool(rig.ctx, "search_words", {"query": "dosto", "lang": "en"})["words"] == []


def test_unknown_id_returns_error_when_segment_missing() -> None:
    rig = Rig()
    out = call_tool(rig.ctx, "edit_caption", {"segment_id": "nope", "text": "x"})
    assert out["error"]["code"] == "unknown_id"
    bad_clip = call_tool(rig.ctx, "adjust_clip", {"clip_id": "zz", "start": 0, "end": 1})
    assert bad_clip["error"]["code"] == "unknown_id"
    assert call_tool(rig.ctx, "apply_diff", {"diff_id": "zz"})["error"]["code"] == "unknown_diff"


def test_error_returned_when_tool_name_or_args_invalid() -> None:
    rig = Rig()
    assert call_tool(rig.ctx, "rm_rf", {})["error"]["code"] == "unknown_tool"
    assert call_tool(rig.ctx, "get_captions", {"start": "x"})["error"]["code"] == "bad_args"


def test_bad_args_message_names_field_and_expected_args_when_field_missing() -> None:
    rig = Rig()
    out = call_tool(rig.ctx, "search_words", {"word": "accha"})

    message = out["error"]["message"]
    assert out["error"]["code"] == "bad_args"
    assert "query" in message
    assert "expected args" in message


def test_out_of_range_edit_rejected_when_outside_allowed_range() -> None:
    from app.domain.edits import TimeRange

    rig = Rig(allowed=TimeRange(start=0, end=4))
    out = call_tool(rig.ctx, "edit_caption", {"segment_id": "s1", "text": "aaj ka vishay"})
    assert out["error"]["code"] == "out_of_range"


def test_out_of_range_rejected_when_shift_range_cuts_a_segment() -> None:
    rig = Rig()
    out = call_tool(rig.ctx, "shift_timing", {"range": {"start": 0, "end": 0.6}, "delta_ms": 50})
    assert out["error"]["code"] == "out_of_range"


def test_invalid_edit_returned_when_word_count_changes() -> None:
    rig = Rig()
    out = call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "only"})
    assert out["error"]["code"] == "invalid_edit"


def test_apply_diff_rejected_when_no_approval() -> None:
    rig = Rig()
    call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "namaste doston"})
    out = call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    assert out["error"]["code"] == "not_approved"
    assert rig.caption().revision == 0


def test_rejected_diff_leaves_caption_unchanged_when_applied() -> None:
    rig = Rig()
    before = rig.caption()
    call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "namaste doston"})
    rig.approvals.reject("d1")
    out = call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    assert out["error"]["code"] == "rejected"
    assert rig.caption() == before


def test_stale_revision_rejected_when_caption_changed() -> None:
    rig = Rig()
    call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "namaste doston"})
    call_tool(rig.ctx, "edit_caption", {"segment_id": "s1", "text": "aaj ka vishay"})
    rig.approvals.approve("d1")
    rig.approvals.approve("d2")
    assert "error" not in call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    out = call_tool(rig.ctx, "apply_diff", {"diff_id": "d2"})
    assert out["error"]["code"] == "stale_revision"
    assert rig.caption().revision == 1


def test_apply_commits_one_revision_when_approved() -> None:
    rig = Rig()
    call_tool(rig.ctx, "edit_caption", {"segment_id": "s0", "text": "namaste doston"})
    rig.approvals.approve("d1")
    out = call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    assert out["revision"] == 1
    assert rig.caption().segments[0].text == "namaste doston"
    again = call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    assert again["error"]["code"] == "unknown_diff"


def test_clip_adjusts_only_after_approval_when_adjust_clip_applied() -> None:
    rig = Rig()
    call_tool(rig.ctx, "adjust_clip", {"clip_id": "c1", "start": 1.0, "end": 7.0})
    assert rig.caption().clips[0].start == 0.0
    rig.approvals.approve("d1")
    call_tool(rig.ctx, "apply_diff", {"diff_id": "d1"})
    clip = rig.caption().clips[0]
    assert (clip.start, clip.end, rig.caption().revision) == (1.0, 7.0, 1)


def test_style_and_shift_apply_when_approved() -> None:
    rig = Rig()
    call_tool(rig.ctx, "set_style", {"target": "all", "style": "loud"})
    call_tool(rig.ctx, "shift_timing", {"range": {"start": 0, "end": 4}, "delta_ms": 100})
    for d in ("d1",):
        rig.approvals.approve(d)
        assert "error" not in call_tool(rig.ctx, "apply_diff", {"diff_id": d})
    assert {s.style_id for s in rig.caption().segments} == {"loud"}
    rig.approvals.approve("d2")
    assert call_tool(rig.ctx, "apply_diff", {"diff_id": "d2"})["error"]["code"] == "stale_revision"
