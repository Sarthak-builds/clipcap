import { describe, expect, it } from "vitest";
import type { Diff } from "../api/types";
import { makeCaption } from "../testing/fixtures";
import { diffView } from "./diffView";

const touched = { start: 0, end: 6 };
const diff = (ops: Diff["ops"]): Diff => ({ base_revision: 4, ops, touched });

describe("diffView", () => {
  const caption = makeCaption();

  it("test_diff_view_shows_before_after_when_edit_word_text", () => {
    const rows = diffView(
      caption,
      diff([{ kind: "edit_word_text", word_id: "w0_1", text: "doston" }]),
    );
    expect(rows).toEqual([
      {
        key: "0",
        segmentId: "s0",
        label: "0:00",
        before: "namaste dosto",
        after: "namaste doston",
      },
    ]);
  });

  it("test_diff_view_handles_split_merge_retime_style", () => {
    const rows = diffView(
      caption,
      diff([
        { kind: "split_segment", segment_id: "s1", before_word_id: "w1_1" },
        { kind: "merge_segments", segment_id: "s0" },
        { kind: "retime_word", word_id: "w0_0", start: 0.1, end: 0.9 },
        { kind: "set_style", segment_id: "s0", style_id: "alt" },
      ]),
    );
    expect(rows.map((r) => [r.before, r.after])).toEqual([
      ["aaj ka video", "aaj / ka video"],
      ["namaste dosto / aaj", "namaste dosto aaj"],
      ["namaste: 0.00–1.00 s", "namaste: 0.10–0.90 s"],
      ["Style: default", "Style: alt"],
    ]);
  });

  it("test_diff_view_uses_state_after_previous_op_when_ops_chain", () => {
    const rows = diffView(
      caption,
      diff([
        { kind: "edit_word_text", word_id: "w1_1", text: "ke" },
        { kind: "edit_word_text", word_id: "w1_2", text: "vlog" },
      ]),
    );
    expect(rows[1]?.before).toBe("aaj ke video");
    expect(rows[1]?.after).toBe("aaj ke vlog");
  });

  it("test_diff_view_marks_unknown_target_when_id_missing", () => {
    const rows = diffView(caption, diff([{ kind: "edit_word_text", word_id: "nope", text: "x" }]));
    expect(rows[0]?.before).toBe("(unknown word nope)");
  });
});
