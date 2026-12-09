import type { Caption, Segment, Word } from "../api/types";

export function word(id: string, text: string, start: number, end: number, conf = 0.95): Word {
  return { id, text, start, end, conf, lang: null };
}

export function segment(id: string, start: number, end: number, words: Word[]): Segment {
  return { id, start, end, confidence: 0.9, status: "ok", style_id: "default", words };
}

/** Two segments: "namaste dosto" (0-2 s) and "aaj ka video" (3-6 s). Revision 4. */
export function makeCaption(): Caption {
  return {
    project_id: "p1",
    video: { path: "up.mp4", duration_s: 10 },
    language: "auto-hinglish",
    script: "romanized",
    revision: 4,
    segments: [
      segment("s0", 0, 2, [word("w0_0", "namaste", 0, 1), word("w0_1", "dosto", 1, 2, 0.4)]),
      segment("s1", 3, 6, [
        word("w1_0", "aaj", 3, 4),
        word("w1_1", "ka", 4, 5),
        word("w1_2", "video", 5, 6),
      ]),
    ],
    styles: {
      default: {
        font: "Inter",
        size: 64,
        color: "#FFFFFF",
        outline: "#000000",
        background: null,
        position: "bottom",
        highlight: "#FFD400",
        outline_width: 5,
        shadow: 2,
      },
      alt: {
        font: "Inter",
        size: 80,
        color: "#FFFF00",
        outline: "#000000",
        background: "#000000",
        position: "middle",
        highlight: null,
        outline_width: 14,
        shadow: 0,
      },
    },
    clips: [],
    glossary: [],
  };
}
