import type { Caption, Segment, Style } from "../api/types";

/** Render height the style `size` is defined for (architecture §7.7: 1080×1920). */
export const REFERENCE_HEIGHT = 1920;

export function activeSegment(caption: Caption, t: number): Segment | undefined {
  return caption.segments.find((s) => s.start <= t && t < s.end);
}

export function activeWordId(segment: Segment, t: number): string | undefined {
  return segment.words.find((w) => w.start <= t && t < w.end)?.id;
}

export interface OverlayStyle {
  fontFamily: string;
  fontSizePx: number;
  color: string;
  outline: string;
  background: string | null;
  highlight: string | null;
  position: Style["position"];
}

/** Style of a line, from `caption.styles` (the data the render reads). Size scales with the frame. */
export function overlayStyle(
  caption: Caption,
  segment: Segment,
  videoHeight: number,
): OverlayStyle {
  const styles = caption.styles ?? {};
  const style = styles[segment.style_id] ?? styles.default;
  const s: Style = style ?? {
    font: "sans-serif",
    size: 64,
    color: "#FFFFFF",
    outline: "#000000",
    background: null,
    position: "bottom",
    highlight: null,
    outline_width: 4,
    shadow: 0,
  };
  return {
    fontFamily: `${s.font}, ui-sans-serif, system-ui, sans-serif`,
    fontSizePx: (s.size * videoHeight) / REFERENCE_HEIGHT,
    color: s.color,
    outline: s.outline,
    background: s.background ?? null,
    highlight: s.highlight ?? null,
    position: s.position ?? "bottom",
  };
}
