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
});
