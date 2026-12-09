import type { Caption, Edit, Segment, Word } from "../api/types";

export type OpResult = { ok: true; op: Edit } | { ok: false; error: string };

/** Words below this confidence are marked in the list (FR-11). */
export const DEFAULT_LOW_CONF = 0.6;

const fail = (error: string): OpResult => ({ ok: false, error });

function findWord(caption: Caption, wordId: string): { seg: Segment; index: number } | undefined {
  for (const seg of caption.segments) {
    const index = seg.words.findIndex((w) => w.id === wordId);
    if (index >= 0) return { seg, index };
  }
  return undefined;
}

export function isLowConfidence(word: Word | undefined, threshold: number): boolean {
  return word !== undefined && word.conf < threshold;
}

export function editWordOp(caption: Caption, wordId: string, text: string): OpResult {
  const found = findWord(caption, wordId);
  if (!found) return fail("This word no longer exists.");
  const next = text.trim();
  if (next === "") return fail("The word cannot be empty. Merge or retime instead.");
  if (next === found.seg.words[found.index]?.text) return fail("The text did not change.");
  return { ok: true, op: { kind: "edit_word_text", word_id: wordId, text: next } };
}

export function splitOp(caption: Caption, segmentId: string, beforeWordId: string): OpResult {
  const seg = caption.segments.find((s) => s.id === segmentId);
  const index = seg?.words.findIndex((w) => w.id === beforeWordId) ?? -1;
  if (!seg || index < 0) return fail("This line no longer exists.");
  if (index === 0) return fail("The first word cannot start a new line.");
  return {
    ok: true,
    op: { kind: "split_segment", segment_id: segmentId, before_word_id: beforeWordId },
  };
}

export function mergeOp(caption: Caption, segmentId: string): OpResult {
  const i = caption.segments.findIndex((s) => s.id === segmentId);
  if (i < 0) return fail("This line no longer exists.");
  if (i === caption.segments.length - 1)
    return fail("The last line has no next line to merge with.");
  return { ok: true, op: { kind: "merge_segments", segment_id: segmentId } };
}

export function retimeOp(caption: Caption, wordId: string, start: number, end: number): OpResult {
  const found = findWord(caption, wordId);
  if (!found) return fail("This word no longer exists.");
  if (!Number.isFinite(start) || !Number.isFinite(end))
    return fail("Enter start and end in seconds.");
  if (!(start < end)) return fail("Start must be before end.");
  const { seg, index } = found;
  const lo = seg.words[index - 1]?.end ?? seg.start;
  const hi = seg.words[index + 1]?.start ?? seg.end;
  if (start < lo || end > hi) {
    return fail(`Timing must stay between ${lo.toFixed(2)} s and ${hi.toFixed(2)} s.`);
  }
  return { ok: true, op: { kind: "retime_word", word_id: wordId, start, end } };
}

function inverseOne(caption: Caption, op: Edit): Edit | null {
  switch (op.kind) {
    case "edit_word_text": {
      const w = findWord(caption, op.word_id);
      const old = w?.seg.words[w.index];
      return old ? { kind: "edit_word_text", word_id: op.word_id, text: old.text } : null;
    }
    case "retime_word": {
      const w = findWord(caption, op.word_id);
      const old = w?.seg.words[w.index];
      return old
        ? { kind: "retime_word", word_id: op.word_id, start: old.start, end: old.end }
        : null;
    }
    case "set_style": {
      const seg = caption.segments.find((s) => s.id === op.segment_id);
      return seg ? { kind: "set_style", segment_id: op.segment_id, style_id: seg.style_id } : null;
    }
    case "split_segment":
      return { kind: "merge_segments", segment_id: op.segment_id };
    case "merge_segments":
      // The server has no un-merge: ids, status and style of the second line are lost.
      return null;
  }
}

/**
 * Ops that undo `ops`, measured on `before`. Reverse order. Null when any op cannot be undone.
 * Ops are measured on the caption before the whole batch: batches that touch the same word twice
 * are rare (the agent rarely does it), and the server rejects a bad inverse.
 */
export function inverseOps(before: Caption, ops: Edit[]): Edit[] | null {
  const out: Edit[] = [];
  for (const op of ops) {
    const inv = inverseOne(before, op);
    if (!inv) return null;
    out.unshift(inv);
  }
  return out;
}
