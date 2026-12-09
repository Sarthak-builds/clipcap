import type { Caption, Edit, Segment, Word } from "../api/types";

/**
 * Apply one op to a copy of the caption, for display and for the test fake only.
 * The server stays the judge: it re-checks every invariant on PATCH. Returns null
 * when the op points at an id that does not exist.
 */
export function applyOp(caption: Caption, op: Edit): Caption | null {
  const segments = caption.segments;
  const withSegments = (next: Segment[]): Caption => ({ ...caption, segments: next });
  const mapWord = (id: string, fn: (w: Word) => Word): Caption | null => {
    if (!segments.some((s) => s.words.some((w) => w.id === id))) return null;
    return withSegments(
      segments.map((s) => ({ ...s, words: s.words.map((w) => (w.id === id ? fn(w) : w)) })),
    );
  };

  switch (op.kind) {
    case "edit_word_text":
      return mapWord(op.word_id, (w) => ({ ...w, text: op.text }));
    case "retime_word":
      return mapWord(op.word_id, (w) => ({ ...w, start: op.start, end: op.end }));
    case "set_style":
      if (!segments.some((s) => s.id === op.segment_id)) return null;
      return withSegments(
        segments.map((s) => (s.id === op.segment_id ? { ...s, style_id: op.style_id } : s)),
      );
    case "split_segment": {
      const i = segments.findIndex((s) => s.id === op.segment_id);
      const seg = segments[i];
      const cut = seg?.words.findIndex((w) => w.id === op.before_word_id) ?? -1;
      if (!seg || cut < 1) return null;
      const left = seg.words.slice(0, cut);
      const right = seg.words.slice(cut);
      const first = { ...seg, end: left[left.length - 1]?.end ?? seg.end, words: left };
      const second = {
        ...seg,
        id: `${seg.id}_${op.before_word_id}`,
        start: right[0]?.start ?? seg.start,
        words: right,
      };
      return withSegments([...segments.slice(0, i), first, second, ...segments.slice(i + 1)]);
    }
    case "merge_segments": {
      const i = segments.findIndex((s) => s.id === op.segment_id);
      const a = segments[i];
      const b = segments[i + 1];
      if (!a || !b) return null;
      const merged = { ...a, end: b.end, words: [...a.words, ...b.words] };
      return withSegments([...segments.slice(0, i), merged, ...segments.slice(i + 2)]);
    }
  }
}
