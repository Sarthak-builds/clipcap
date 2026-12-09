import { describe, expect, it } from "vitest";
import { ApiError, type FetchLike, HttpApiClient, StaleRevisionError } from "./client";

interface Seen {
  url: string;
  init?: RequestInit;
}

function fakeFetch(status: number, body: unknown, seen: Seen[]): FetchLike {
  return async (url, init) => {
    seen.push({ url, init });
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  };
}

describe("HttpApiClient", () => {
  it("test_client_sends_multipart_when_uploading", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient(
      "http://api",
      fakeFetch(202, { id: "p1", status: "queued" }, seen),
    );
    const file = new File(["x"], "a.mp4", { type: "video/mp4" });
    const out = await client.uploadVideo(file, { language: "hi", hostedAsr: false });
    expect(out.id).toBe("p1");
    expect(seen[0]?.url).toBe("http://api/projects");
    const form = seen[0]?.init?.body as FormData;
    expect(form.get("language")).toBe("hi");
    expect(form.get("hosted_asr")).toBe("false");
    expect((form.get("file") as File).name).toBe("a.mp4");
  });

  it("test_client_throws_stale_error_when_409", async () => {
    const client = new HttpApiClient(
      "http://api",
      fakeFetch(409, { detail: "current revision is 5" }, []),
    );
    await expect(client.patchCaptions("p1", { base_revision: 4, ops: [] })).rejects.toBeInstanceOf(
      StaleRevisionError,
    );
  });

  it("test_client_throws_api_error_with_detail_when_422", async () => {
    const client = new HttpApiClient("http://api", fakeFetch(422, { detail: "bad split" }, []));
    const err = await client
      .patchCaptions("p1", { base_revision: 4, ops: [] })
      .catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(422);
    expect((err as ApiError).message).toBe("bad split");
  });

  it("test_client_sends_base_revision_in_patch_body", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient("http://api", fakeFetch(200, {}, seen));
    await client.patchCaptions("p1", { base_revision: 4, ops: [] });
    expect(seen[0]?.init?.method).toBe("PATCH");
    expect(JSON.parse(seen[0]?.init?.body as string)).toEqual({ base_revision: 4, ops: [] });
  });

  it("test_client_posts_message_and_range_when_chatting", async () => {
    const seen: Seen[] = [];
    const out = { status: "awaiting_approval", reply: "ok", diff_ids: ["d1"] };
    const client = new HttpApiClient("http://api", fakeFetch(200, out, seen));
    const res = await client.chat("p1", "fix", { start: 0, end: 4 });
    expect(res.diff_ids).toEqual(["d1"]);
    expect(seen[0]?.url).toBe("http://api/projects/p1/chat");
    expect(seen[0]?.init?.method).toBe("POST");
    expect(JSON.parse(seen[0]?.init?.body as string)).toEqual({
      message: "fix",
      range: { start: 0, end: 4 },
    });
  });

  it("test_client_omits_range_when_chat_has_none", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient("http://api", fakeFetch(200, {}, seen));
    await client.chat("p1", "fix");
    expect(JSON.parse(seen[0]?.init?.body as string)).toEqual({ message: "fix" });
  });

  it("test_client_gets_diff_proposal_by_id", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient("http://api", fakeFetch(200, { id: "d1" }, seen));
    await client.getDiff("p1", "d1");
    expect(seen[0]?.url).toBe("http://api/projects/p1/diffs/d1");
  });

  it("test_client_posts_approve_and_reject_to_diff_endpoints", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient("http://api", fakeFetch(200, { revision: 5 }, seen));
    expect(await client.approveDiff("p1", "d1")).toEqual({ revision: 5 });
    await client.rejectDiff("p1", "d1");
    expect(seen.map((x) => [x.init?.method, x.url])).toEqual([
      ["POST", "http://api/projects/p1/diffs/d1/approve"],
      ["POST", "http://api/projects/p1/diffs/d1/reject"],
    ]);
  });

  it("test_client_throws_stale_error_when_approve_409", async () => {
    const client = new HttpApiClient("http://api", fakeFetch(409, { detail: "stale" }, []));
    await expect(client.approveDiff("p1", "d1")).rejects.toBeInstanceOf(StaleRevisionError);
  });

  it("test_client_posts_undo_with_base_revision", async () => {
    const seen: Seen[] = [];
    const client = new HttpApiClient("http://api", fakeFetch(200, {}, seen));
    await client.undo("p1", 7);
    expect(seen[0]?.url).toBe("http://api/projects/p1/captions/undo");
    expect(seen[0]?.init?.method).toBe("POST");
    expect(JSON.parse(seen[0]?.init?.body as string)).toEqual({ base_revision: 7 });
  });

  it("test_client_video_url_points_at_video_route", () => {
    const client = new HttpApiClient("http://api", fakeFetch(200, {}, []));
    expect(client.videoUrl("p1")).toBe("http://api/projects/p1/video");
  });
});
