import { describe, expect, it } from "vitest";
import { checkVideoFile } from "./upload";

const file = (name: string, type: string) => ({ name, type });

describe("checkVideoFile", () => {
  it("test_upload_accepts_mp4_and_mov", () => {
    expect(checkVideoFile(file("a.mp4", "video/mp4"))).toEqual({ ok: true });
    expect(checkVideoFile(file("a.MOV", "video/quicktime"))).toEqual({ ok: true });
    expect(checkVideoFile(file("a.mov", ""))).toEqual({ ok: true });
  });
  it("test_upload_rejects_other_types_with_fix_hint", () => {
    const res = checkVideoFile(file("a.mkv", "video/x-matroska"));
    expect(res.ok).toBe(false);
    if (!res.ok) expect(res.error).toContain("mp4 or mov");
  });
});
