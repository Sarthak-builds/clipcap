import { applyOp } from "../lib/localApply";
import {
  type ApiClient,
  ApiError,
  type PatchBody,
  StaleRevisionError,
  type UploadOptions,
} from "./client";
import type { Caption, ChatResult, DiffProposal, Edit, Project, TimeRange } from "./types";

/** In-memory server for unit tests. Mirrors the 409 rules and the undo history of the backend. */
export class FakeApiClient implements ApiClient {
  caption: Caption;
  patches: Array<{ id: string; body: PatchBody }> = [];
  chats: Array<{ message: string; range: TimeRange | undefined }> = [];
  chatResult: ChatResult = { status: "done", reply: "ok", diff_ids: [] };
  chatError: Error | null = null;
  approveError: Error | null = null;
  proposals: Record<string, DiffProposal> = {};
  approved: string[] = [];
  rejected: string[] = [];
  undos: number[] = [];
  /** Set to simulate a second editor: bumps the stored revision before the next write. */
  bumpBeforeNextPatch = false;
  project: Project;
  private history: Array<{ afterRevision: number; before: Caption }> = [];

  constructor(caption: Caption) {
    this.caption = caption;
    this.project = {
      id: caption.project_id,
      filename: "clip.mp4",
      status: "done",
      hosted_asr: false,
      language: caption.language,
      error: null,
      render_status: null,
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

  private simulateOtherEditor(): void {
    if (!this.bumpBeforeNextPatch) return;
    this.bumpBeforeNextPatch = false;
    this.caption = { ...this.caption, revision: this.caption.revision + 1 };
  }

  private commit(ops: Edit[], baseRevision: number): Caption {
    this.simulateOtherEditor();
    if (baseRevision !== this.caption.revision) {
      throw new StaleRevisionError(`current revision is ${this.caption.revision}`);
    }
    let next: Caption = this.caption;
    for (const op of ops) {
      const applied = applyOp(next, op);
      if (!applied) throw new Error("fake: op target missing");
      next = applied;
    }
    const saved = { ...next, revision: this.caption.revision + 1 };
    this.history.push({ afterRevision: saved.revision, before: this.caption });
    this.caption = saved;
    return saved;
  }

  async patchCaptions(id: string, body: PatchBody): Promise<Caption> {
    this.patches.push({ id, body });
    return this.commit(body.ops, body.base_revision);
  }

  async chat(_id: string, message: string, range?: TimeRange): Promise<ChatResult> {
    this.chats.push({ message, range });
    if (this.chatError) throw this.chatError;
    return this.chatResult;
  }

  async getDiff(_id: string, diffId: string): Promise<DiffProposal> {
    const found = this.proposals[diffId];
    if (!found) throw new ApiError(404, "diff not found");
    return found;
  }

  async approveDiff(_id: string, diffId: string): Promise<{ revision: number }> {
    if (this.approveError) throw this.approveError;
    const found = await this.getDiff(_id, diffId);
    this.approved.push(diffId);
    const caption = this.commit(found.diff?.ops ?? [], found.base_revision);
    return { revision: caption.revision };
  }

  async rejectDiff(_id: string, diffId: string): Promise<void> {
    await this.getDiff(_id, diffId);
    this.rejected.push(diffId);
  }

  async undo(_id: string, baseRevision: number): Promise<Caption> {
    this.undos.push(baseRevision);
    this.simulateOtherEditor();
    const top = this.history[this.history.length - 1];
    if (baseRevision !== this.caption.revision) {
      throw new StaleRevisionError(`current revision is ${this.caption.revision}`);
    }
    if (!top || top.afterRevision !== this.caption.revision) {
      throw new StaleRevisionError("nothing to undo");
    }
    this.history.pop();
    this.caption = { ...top.before, revision: this.caption.revision + 1 };
    return this.caption;
  }

  videoUrl(id: string): string {
    return `/fake/${id}.mp4`;
  }
}
