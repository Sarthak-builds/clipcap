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
