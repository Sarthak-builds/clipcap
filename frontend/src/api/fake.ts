import { applyOp } from "../lib/localApply";
import { type ApiClient, type PatchBody, StaleRevisionError, type UploadOptions } from "./client";
import type { Caption, ChatReply, Project } from "./types";

/** In-memory server for unit tests. Mirrors the 409 rule: base_revision must match. */
export class FakeApiClient implements ApiClient {
  caption: Caption;
  patches: Array<{ id: string; body: PatchBody }> = [];
  chats: Array<{ message: string; baseRevision: number }> = [];
  chatReply: ChatReply = { reply: "ok", diff: null };
  /** Set to simulate a second editor: bumps the stored revision before the next PATCH. */
  bumpBeforeNextPatch = false;
  project: Project;

  constructor(caption: Caption) {
    this.caption = caption;
    this.project = {
      id: caption.project_id,
      filename: "clip.mp4",
      status: "done",
      hosted_asr: false,
      language: caption.language,
      error: null,
      caption,
      export_links: { srt: "/x.srt", vtt: "/x.vtt" },
    };
  }

  async uploadVideo(_file: File, _options: UploadOptions): Promise<{ id: string; status: string }> {
    return { id: this.caption.project_id, status: "queued" };
  }

  async getProject(_id: string): Promise<Project> {
    return { ...this.project, caption: this.caption };
  }

  async patchCaptions(id: string, body: PatchBody): Promise<Caption> {
    this.patches.push({ id, body });
    if (this.bumpBeforeNextPatch) {
      this.bumpBeforeNextPatch = false;
      this.caption = { ...this.caption, revision: this.caption.revision + 1 };
    }
    if (body.base_revision !== this.caption.revision) {
      throw new StaleRevisionError(`current revision is ${this.caption.revision}`);
    }
    let next: Caption = this.caption;
    for (const op of body.ops) {
      const applied = applyOp(next, op);
      if (!applied) throw new Error("fake: op target missing");
      next = applied;
    }
    this.caption = { ...next, revision: this.caption.revision + 1 };
    return this.caption;
  }

  async chat(_id: string, message: string, baseRevision: number): Promise<ChatReply> {
    this.chats.push({ message, baseRevision });
    return this.chatReply;
  }

  videoUrl(id: string): string {
    return `/fake/${id}.mp4`;
  }
}
