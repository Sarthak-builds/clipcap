import { describe, expect, it } from "vitest";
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

  it("test_undo_sends_inverse_op_after_edit", async () => {
    const { client, session } = setup();
    await session.editWord("w0_1", "doston");
    expect(session.getState().canUndo).toBe(true);
    await session.undo();
    expect(client.patches[1]?.body.ops).toEqual([
      { kind: "edit_word_text", word_id: "w0_1", text: "dosto" },
    ]);
    expect(textOf(session, "w0_1")).toBe("dosto");
    expect(session.getState().canUndo).toBe(false);
  });

  it("test_undo_disabled_after_merge", async () => {
    const { session } = setup();
    await session.merge("s0");
    expect(session.getState().canUndo).toBe(false);
  });

  it("test_no_request_sent_when_retime_invalid", async () => {
    const { client, session } = setup();
    const res = await session.retime("w1_1", 4.6, 4.2);
    expect(res.ok).toBe(false);
    expect(client.patches).toHaveLength(0);
  });

  it("test_undo_stack_cleared_when_409", async () => {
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

    it("test_chat_shows_reply_and_pending_diff_when_agent_proposes", async () => {
      const { client, session } = setup();
      client.chatReply = { reply: "Fixed spelling.", diff };
      await session.sendChat("fix dosto");
      expect(client.chats[0]).toEqual({ message: "fix dosto", baseRevision: 4 });
      const msgs = session.getState().chat;
      expect(msgs.map((m) => m.role)).toEqual(["user", "agent"]);
      expect(msgs[1]?.diff?.status).toBe("pending");
      expect(client.patches).toHaveLength(0); // proposing never commits
    });

    it("test_approve_sends_diff_ops_with_base_revision", async () => {
      const { client, session } = setup();
      client.chatReply = { reply: "x", diff };
      await session.sendChat("fix");
      const id = session.getState().chat[1]?.id ?? "";
      await session.approve(id);
      expect(client.patches[0]?.body).toEqual({
        base_revision: 4,
        ops: diff.ops,
        allowed: diff.touched,
      });
      expect(session.getState().chat[1]?.diff?.status).toBe("applied");
      expect(textOf(session, "w0_1")).toBe("doston");
    });

    it("test_reject_sends_no_request", async () => {
      const { client, session } = setup();
      client.chatReply = { reply: "x", diff };
      await session.sendChat("fix");
      session.reject(session.getState().chat[1]?.id ?? "");
      expect(client.patches).toHaveLength(0);
      expect(session.getState().chat[1]?.diff?.status).toBe("rejected");
    });

    it("test_diff_marked_stale_when_409", async () => {
      const { client, session } = setup();
      client.chatReply = { reply: "x", diff };
      await session.sendChat("fix");
      client.bumpBeforeNextPatch = true;
      await session.approve(session.getState().chat[1]?.id ?? "");
      expect(session.getState().chat[1]?.diff?.status).toBe("stale");
      expect(session.getState().banner?.kind).toBe("stale");
    });

    it("test_approve_ignored_when_diff_not_pending", async () => {
      const { client, session } = setup();
      client.chatReply = { reply: "x", diff };
      await session.sendChat("fix");
      const id = session.getState().chat[1]?.id ?? "";
      session.reject(id);
      await session.approve(id);
      expect(client.patches).toHaveLength(0);
    });
  });
});
