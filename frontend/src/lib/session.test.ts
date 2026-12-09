import { describe, expect, it } from "vitest";
import { ApiError } from "../api/client";
import { FakeApiClient } from "../api/fake";
import { makeCaption } from "../testing/fixtures";
import { EditorSession } from "./session";

function setup() {
  const client = new FakeApiClient(makeCaption());
  const session = new EditorSession(client, "p1", client.caption);
  return { client, session };
}

const textOf = (s: EditorSession, wordId: string) =>
  s
    .getState()
    .caption.segments.flatMap((x) => x.words)
    .find((w) => w.id === wordId)?.text;

describe("EditorSession", () => {
  it("test_edit_sends_base_revision_and_one_op_when_word_edited", async () => {
    const { client, session } = setup();
    const res = await session.editWord("w0_1", "doston");
    expect(res.ok).toBe(true);
    expect(client.patches[0]?.body).toEqual({
      base_revision: 4,
      ops: [{ kind: "edit_word_text", word_id: "w0_1", text: "doston" }],
    });
    expect(session.getState().caption.revision).toBe(5);
    expect(textOf(session, "w0_1")).toBe("doston");
  });

  it("test_session_refetches_when_409", async () => {
    const { client, session } = setup();
    client.bumpBeforeNextPatch = true;
    await session.editWord("w0_1", "doston");
    const st = session.getState();
    expect(st.banner?.kind).toBe("stale");
    expect(st.caption.revision).toBe(5); // refetched, no optimistic change
    expect(textOf(session, "w0_1")).toBe("dosto");
  });

  it("test_undo_calls_server_undo_with_revision_after_edit", async () => {
    const { client, session } = setup();
    await session.editWord("w0_1", "doston");
    expect(session.getState().canUndo).toBe(true);
    const res = await session.undo();
    expect(res.ok).toBe(true);
    expect(client.undos).toEqual([5]);
    expect(client.patches).toHaveLength(1); // no inverse-op PATCH
    expect(textOf(session, "w0_1")).toBe("dosto");
    expect(session.getState().caption.revision).toBe(6);
    expect(session.getState().canUndo).toBe(false);
  });

  it("test_undo_works_after_merge", async () => {
    const { session } = setup();
    await session.merge("s0");
    expect(session.getState().canUndo).toBe(true);
    await session.undo();
    expect(session.getState().caption.segments).toHaveLength(2);
  });

  it("test_undo_refetches_and_warns_when_server_says_409", async () => {
    const { client, session } = setup();
    await session.editWord("w0_1", "doston");
    client.bumpBeforeNextPatch = true; // another editor saved: revision moved
    const res = await session.undo();
    expect(res.ok).toBe(false);
    expect(session.getState().banner?.kind).toBe("stale");
    expect(session.getState().caption.revision).toBe(6);
    expect(session.getState().canUndo).toBe(false);
  });

  it("test_no_request_sent_when_retime_invalid", async () => {
    const { client, session } = setup();
    const res = await session.retime("w1_1", 4.6, 4.2);
    expect(res.ok).toBe(false);
    expect(client.patches).toHaveLength(0);
  });

  it("test_undo_disabled_when_409_on_edit", async () => {
    const { client, session } = setup();
    await session.editWord("w0_1", "doston");
    client.bumpBeforeNextPatch = true;
    await session.editWord("w0_0", "namaskar");
    expect(session.getState().canUndo).toBe(false);
  });

  it("test_set_preset_sends_set_style_when_toggled", async () => {
    const { client, session } = setup();
    await session.setPreset("s0", "alt");
    expect(client.patches[0]?.body.ops).toEqual([
      { kind: "set_style", segment_id: "s0", style_id: "alt" },
    ]);
  });

  describe("chat and diff review", () => {
    const diff = {
      base_revision: 4,
      ops: [{ kind: "edit_word_text" as const, word_id: "w0_1", text: "doston" }],
      touched: { start: 0, end: 2 },
    };
    const proposal = {
      id: "d1",
      project_id: "p1",
      base_revision: 4,
      allowed: { start: 0, end: 10 },
      summary: "Fix spelling",
      diff,
      decision: null,
    };

    async function proposed() {
      const ctx = setup();
      ctx.client.proposals.d1 = proposal;
      ctx.client.chatResult = {
        status: "awaiting_approval",
        reply: "Fixed spelling.",
        diff_ids: ["d1"],
      };
      await ctx.session.sendChat("fix dosto");
      return ctx;
    }

    it("test_chat_fetches_diff_and_shows_pending_when_agent_proposes", async () => {
      const { client, session } = await proposed();
      expect(client.chats[0]).toEqual({ message: "fix dosto", range: undefined });
      const msgs = session.getState().chat;
      expect(msgs.map((m) => m.role)).toEqual(["user", "agent", "agent"]);
      expect(msgs[1]?.text).toBe("Fixed spelling.");
      expect(msgs[2]?.diff?.status).toBe("pending");
      expect(msgs[2]?.diff?.diffId).toBe("d1");
      expect(client.patches).toHaveLength(0); // proposing never commits
    });

    it("test_chat_shows_reply_only_when_no_diff", async () => {
      const { client, session } = setup();
      client.chatResult = { status: "done", reply: "Nothing to change.", diff_ids: [] };
      await session.sendChat("hello");
      expect(session.getState().chat).toHaveLength(2);
    });

    it("test_chat_shows_error_message_when_agent_not_configured", async () => {
      const { client, session } = setup();
      client.chatError = new ApiError(501, "editing agent is not configured");
      await session.sendChat("hello");
      const last = session.getState().chat.at(-1);
      expect(last?.text).toContain("editing agent is not configured");
    });

    it("test_approve_calls_approve_endpoint_and_reloads_caption", async () => {
      const { client, session } = await proposed();
      await session.approve(session.getState().chat[2]?.id ?? "");
      expect(client.approved).toEqual(["d1"]);
      expect(client.patches).toHaveLength(0); // the backend applies, not PATCH
      expect(session.getState().chat[2]?.diff?.status).toBe("applied");
      expect(textOf(session, "w0_1")).toBe("doston");
      expect(session.getState().caption.revision).toBe(5);
      expect(session.getState().canUndo).toBe(true);
    });

    it("test_reject_calls_reject_endpoint", async () => {
      const { client, session } = await proposed();
      await session.reject(session.getState().chat[2]?.id ?? "");
      expect(client.rejected).toEqual(["d1"]);
      expect(client.patches).toHaveLength(0);
      expect(session.getState().chat[2]?.diff?.status).toBe("rejected");
    });

    it("test_diff_marked_stale_when_approve_409", async () => {
      const { client, session } = await proposed();
      client.bumpBeforeNextPatch = true;
      await session.approve(session.getState().chat[2]?.id ?? "");
      expect(session.getState().chat[2]?.diff?.status).toBe("stale");
      expect(session.getState().banner?.kind).toBe("stale");
      expect(session.getState().caption.revision).toBe(5); // refetched
    });

    it("test_approve_ignored_when_diff_not_pending", async () => {
      const { client, session } = await proposed();
      const id = session.getState().chat[2]?.id ?? "";
      await session.reject(id);
      await session.approve(id);
      expect(client.approved).toHaveLength(0);
    });

    it("test_approve_keeps_diff_pending_when_server_fails", async () => {
      const { client, session } = await proposed();
      client.approveError = new ApiError(500, "boom");
      await session.approve(session.getState().chat[2]?.id ?? "");
      expect(session.getState().chat[2]?.diff?.status).toBe("pending");
      expect(session.getState().banner?.kind).toBe("error");
    });
  });
});
