import type { Caption, Diff, Edit, Segment } from "../api/types";
import { applyOp } from "./localApply";
import { formatTime } from "./time";

export interface DiffRow {
  key: string;
  segmentId: string;
  /** Start time of the touched line, "m:ss". */
  label: string;
  before: string;
  after: string;
}

const text = (s: Segment | undefined): string => s?.words.map((w) => w.text).join(" ") ?? "";
const sec = (n: number): string => n.toFixed(2);

function segmentOfWord(c: Caption, wordId: string): Segment | undefined {
  return c.segments.find((s) => s.words.some((w) => w.id === wordId));
}

function row(index: number, seg: Segment | undefined, before: string, after: string): DiffRow {
  return {
    key: String(index),
    segmentId: seg?.id ?? "",
    label: formatTime(seg?.start ?? 0),
    before,
    after,
  };
}

function describe(c: Caption, next: Caption, op: Edit, index: number): DiffRow {
  switch (op.kind) {
    case "edit_word_text": {
      const seg = segmentOfWord(c, op.word_id);
      return row(index, seg, text(seg), text(segmentOfWord(next, op.word_id)));
    }
    case "split_segment": {
      const seg = c.segments.find((s) => s.id === op.segment_id);
      const cut = seg?.words.findIndex((w) => w.id === op.before_word_id) ?? 0;
      const words = seg?.words.map((w) => w.text) ?? [];
      return row(
        index,
        seg,
        text(seg),
        `${words.slice(0, cut).join(" ")} / ${words.slice(cut).join(" ")}`,
      );
    }
    case "merge_segments": {
      const i = c.segments.findIndex((s) => s.id === op.segment_id);
      const a = c.segments[i];
      return row(
        index,
        a,
        `${text(a)} / ${text(c.segments[i + 1])}`,
        `${text(a)} ${text(c.segments[i + 1])}`,
      );
    }
    case "retime_word": {
      const seg = segmentOfWord(c, op.word_id);
      const w = seg?.words.find((x) => x.id === op.word_id);
      return row(
        index,
        seg,
        `${w?.text}: ${sec(w?.start ?? 0)}–${sec(w?.end ?? 0)} s`,
        `${w?.text}: ${sec(op.start)}–${sec(op.end)} s`,
      );
    }
    case "set_style": {
      const seg = c.segments.find((s) => s.id === op.segment_id);
      return row(index, seg, `Style: ${seg?.style_id}`, `Style: ${op.style_id}`);
    }
  }
}

function targetId(op: Edit): string {
  return "word_id" in op ? op.word_id : op.segment_id;
}

/** One row per op. Each op is shown against the caption as the previous ops left it. */
export function diffView(caption: Caption, diff: Diff): DiffRow[] {
  const rows: DiffRow[] = [];
  let current = caption;
  diff.ops.forEach((op, i) => {
    const next = applyOp(current, op);
    if (!next) {
      const noun = "word_id" in op ? "word" : "segment";
      rows.push({
        key: String(i),
        segmentId: "",
        label: "",
        before: `(unknown ${noun} ${targetId(op)})`,
        after: "",
      });
      return;
    }
    rows.push(describe(current, next, op, i));
    current = next;
  });
  return rows;
}
