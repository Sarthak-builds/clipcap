import { describe, expect, it } from "vitest";
import { makeCaption } from "../testing/fixtures";
import { editWordOp, inverseOps, isLowConfidence, mergeOp, retimeOp, splitOp } from "./edits";

describe("edits", () => {
  const caption = makeCaption();

  it("test_edit_word_builds_op_when_text_changed", () => {
    expect(editWordOp(caption, "w0_0", "namaskar")).toEqual({
      ok: true,
      op: { kind: "edit_word_text", word_id: "w0_0", text: "namaskar" },
    });
  });

  it("test_edit_word_rejects_when_text_unchanged_or_blank", () => {
    expect(editWordOp(caption, "w0_0", "namaste").ok).toBe(false);
    expect(editWordOp(caption, "w0_0", "   ").ok).toBe(false);
  });

  it("test_split_rejects_first_word", () => {
    expect(splitOp(caption, "s1", "w1_0").ok).toBe(false);
    expect(splitOp(caption, "s1", "w1_1")).toEqual({
      ok: true,
      op: { kind: "split_segment", segment_id: "s1", before_word_id: "w1_1" },
    });
  });

  it("test_merge_disabled_when_last_segment", () => {
    expect(mergeOp(caption, "s1").ok).toBe(false);
    expect(mergeOp(caption, "s0")).toEqual({
      ok: true,
      op: { kind: "merge_segments", segment_id: "s0" },
    });
  });

  it("test_retime_rejects_when_start_not_before_end", () => {
    expect(retimeOp(caption, "w1_1", 4.5, 4.5).ok).toBe(false);
    expect(retimeOp(caption, "w1_1", 4.6, 4.2).ok).toBe(false);
  });

  it("test_retime_rejects_when_word_leaves_segment_or_overlaps_neighbour", () => {
    expect(retimeOp(caption, "w1_1", 2.5, 5).ok).toBe(false); // before segment start
    expect(retimeOp(caption, "w1_1", 4, 6.5).ok).toBe(false); // after segment end
    expect(retimeOp(caption, "w1_1", 3.5, 5).ok).toBe(false); // overlaps previous word
    expect(retimeOp(caption, "w1_1", 4, 5.5).ok).toBe(false); // overlaps next word
  });

  it("test_retime_builds_op_when_inside_neighbours", () => {
    expect(retimeOp(caption, "w1_1", 4.1, 4.9)).toEqual({
      ok: true,
      op: { kind: "retime_word", word_id: "w1_1", start: 4.1, end: 4.9 },
    });
  });

  it("test_low_confidence_marks_words_below_threshold", () => {
    const [w0, w1] = caption.segments[0]?.words ?? [];
    expect(isLowConfidence(w0, 0.6)).toBe(false);
    expect(isLowConfidence(w1, 0.6)).toBe(true);
  });

  it("test_undo_builds_inverse_op_when_text_edited", () => {
    const inv = inverseOps(caption, [{ kind: "edit_word_text", word_id: "w0_1", text: "doston" }]);
    expect(inv).toEqual([{ kind: "edit_word_text", word_id: "w0_1", text: "dosto" }]);
  });

  it("test_undo_builds_inverse_op_when_retimed_or_restyled", () => {
    const inv = inverseOps(caption, [
      { kind: "retime_word", word_id: "w1_1", start: 4.1, end: 4.9 },
      { kind: "set_style", segment_id: "s0", style_id: "alt" },
    ]);
    expect(inv).toEqual([
      { kind: "set_style", segment_id: "s0", style_id: "default" },
      { kind: "retime_word", word_id: "w1_1", start: 4, end: 5 },
    ]);
  });

  it("test_undo_builds_merge_when_split", () => {
    const inv = inverseOps(caption, [
      { kind: "split_segment", segment_id: "s1", before_word_id: "w1_1" },
    ]);
    expect(inv).toEqual([{ kind: "merge_segments", segment_id: "s1" }]);
  });

  it("test_undo_unavailable_when_merge", () => {
    expect(inverseOps(caption, [{ kind: "merge_segments", segment_id: "s0" }])).toBeNull();
  });
});
