import { describe, expect, it } from "vitest";
import { makeCaption } from "../testing/fixtures";
import { activeSegment, activeWordId, overlayStyle } from "./overlay";

describe("overlay", () => {
  const caption = makeCaption();

  it("test_active_line_found_when_time_inside_segment", () => {
    expect(activeSegment(caption, 0.5)?.id).toBe("s0");
    expect(activeSegment(caption, 4.2)?.id).toBe("s1");
  });

  it("test_no_line_between_segments", () => {
    expect(activeSegment(caption, 2.5)).toBeUndefined();
    expect(activeSegment(caption, 7)).toBeUndefined();
  });

  it("test_segment_start_inclusive_end_exclusive", () => {
    expect(activeSegment(caption, 3)?.id).toBe("s1");
    expect(activeSegment(caption, 6)).toBeUndefined();
  });

  it("test_active_word_at_boundary", () => {
    const s0 = caption.segments[0];
    if (!s0) throw new Error("fixture");
    expect(activeWordId(s0, 0.99)).toBe("w0_0");
    expect(activeWordId(s0, 1)).toBe("w0_1");
  });

  it("test_active_word_none_in_gap_between_words", () => {
    const s = { ...makeCaption().segments[1], words: [] };
    expect(activeWordId(s as never, 4)).toBeUndefined();
  });

  it("test_overlay_style_read_from_caption_styles", () => {
    const seg = { ...(caption.segments[0] as never as object), style_id: "alt" } as never;
    const st = overlayStyle(caption, seg, 1920);
    expect(st.color).toBe("#FFFF00");
    expect(st.background).toBe("#000000");
    expect(st.position).toBe("middle");
    expect(st.fontSizePx).toBe(80);
  });

  it("test_overlay_size_scales_when_video_height_changes", () => {
    const seg = caption.segments[0];
    if (!seg) throw new Error("fixture");
    expect(overlayStyle(caption, seg, 960).fontSizePx).toBe(32);
    expect(overlayStyle(caption, seg, 480).fontSizePx).toBe(16);
  });

  it("test_overlay_falls_back_to_default_when_style_missing", () => {
    const seg = { ...(caption.segments[0] as never as object), style_id: "gone" } as never;
    expect(overlayStyle(caption, seg, 1920).color).toBe("#FFFFFF");
  });
});
