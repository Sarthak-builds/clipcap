import { type ApiClient, ApiError, StaleRevisionError } from "../api/client";
import type { Caption, ClipAdjust, Diff, Edit, TimeRange } from "../api/types";
import { editWordOp, mergeOp, type OpResult, retimeOp, splitOp } from "./edits";

export type Result = { ok: true } | { ok: false; error: string };
export type DiffStatus = "pending" | "applied" | "rejected" | "stale";

export interface ChatMessage {
  id: string;
  role: "user" | "agent";
  text: string;
  diff?: PendingDiff;
}

/** One agent proposal, as the backend stored it. Exactly one of `diff` or `clip` is set. */
export interface PendingDiff {
  diffId: string;
  summary: string;
  diff: Diff | null;
  clip: ClipAdjust | null;
  status: DiffStatus;
}

export interface Banner {
  kind: "stale" | "error";
  text: string;
}

export interface SessionState {
  caption: Caption;
  banner: Banner | null;
  busy: boolean;
  chatBusy: boolean;
  canUndo: boolean;
  chat: ChatMessage[];
}

const STALE_TEXT =
  "Captions changed elsewhere. Reloaded the latest version. Your last edit was not saved.";
const UNDO_STALE_TEXT =
  "Cannot undo: the captions changed elsewhere, or no saved edit is left. Reloaded the latest version.";

/** UI state for one project. Framework-free: React reads it through `subscribe`/`getState`. */
export class EditorSession {
  private state: SessionState;
  // Count of saves this session can undo. The server holds the history and checks it.
  private undoDepth = 0;
  private listeners = new Set<() => void>();
  private nextId = 0;

  constructor(
    private readonly client: ApiClient,
    private readonly projectId: string,
    initial: Caption,
  ) {
    this.state = {
      caption: initial,
      banner: null,
      busy: false,
      chatBusy: false,
      canUndo: false,
      chat: [],
    };
  }

  getState = (): SessionState => this.state;

  subscribe = (fn: () => void): (() => void) => {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  };

  private set(patch: Partial<SessionState>): void {
    this.state = { ...this.state, ...patch };
    for (const fn of this.listeners) fn();
  }

  private setUndoDepth(depth: number): void {
    this.undoDepth = Math.max(0, depth);
    this.set({ canUndo: this.undoDepth > 0 });
  }

  dismissBanner(): void {
    this.set({ banner: null });
  }

  async refetch(): Promise<void> {
    const project = await this.client.getProject(this.projectId);
    if (project.caption) this.set({ caption: project.caption });
  }

  /** Send ops against the current revision. Stale (409): refetch, tell the user, drop undo. */
  private async commit(ops: Edit[]): Promise<{ result: Result; stale: boolean }> {
    this.set({ busy: true });
    try {
      const caption = await this.client.patchCaptions(this.projectId, {
        base_revision: this.state.caption.revision,
        ops,
      });
      this.setUndoDepth(this.undoDepth + 1);
      this.set({ caption, banner: null, busy: false });
      return { result: { ok: true }, stale: false };
    } catch (err) {
      return this.fail(err);
    }
  }

  private async fail(
    err: unknown,
    staleText: string = STALE_TEXT,
  ): Promise<{ result: Result; stale: boolean }> {
    if (err instanceof StaleRevisionError) {
      this.setUndoDepth(0);
      try {
        await this.refetch();
      } catch {
        // Keep the old caption; the banner still tells the user to reload.
      }
      this.set({ busy: false, banner: { kind: "stale", text: staleText } });
      return { result: { ok: false, error: staleText }, stale: true };
    }
    const error =
      err instanceof ApiError
        ? `The server rejected the request: ${err.message}.`
        : "The API did not answer. Check that it runs, then try again.";
    this.set({ busy: false, banner: { kind: "error", text: error } });
    return { result: { ok: false, error }, stale: false };
  }

  private async run(built: OpResult): Promise<Result> {
    if (!built.ok) return built;
    return (await this.commit([built.op])).result;
  }

  editWord(wordId: string, text: string): Promise<Result> {
    return this.run(editWordOp(this.state.caption, wordId, text));
  }

  split(segmentId: string, beforeWordId: string): Promise<Result> {
    return this.run(splitOp(this.state.caption, segmentId, beforeWordId));
  }

  merge(segmentId: string): Promise<Result> {
    return this.run(mergeOp(this.state.caption, segmentId));
  }

  retime(wordId: string, start: number, end: number): Promise<Result> {
    return this.run(retimeOp(this.state.caption, wordId, start, end));
  }

  setPreset(segmentId: string, styleId: string): Promise<Result> {
    return this.run({
      ok: true,
      op: { kind: "set_style", segment_id: segmentId, style_id: styleId },
    });
  }

  /** Server-side undo: the backend restores the caption from its own history. */
  async undo(): Promise<Result> {
    if (this.undoDepth === 0) return { ok: false, error: "Nothing to undo." };
    this.set({ busy: true });
    try {
      const caption = await this.client.undo(this.projectId, this.state.caption.revision);
      this.setUndoDepth(this.undoDepth - 1);
      this.set({ caption, banner: null, busy: false });
      return { ok: true };
    } catch (err) {
      return (await this.fail(err, UNDO_STALE_TEXT)).result;
    }
  }

  private addMessage(m: Omit<ChatMessage, "id">): ChatMessage {
    const msg = { ...m, id: `m${this.nextId++}` };
    this.set({ chat: [...this.state.chat, msg] });
    return msg;
  }

  async sendChat(text: string, range?: TimeRange): Promise<void> {
    this.addMessage({ role: "user", text });
    this.set({ chatBusy: true });
    try {
      const result = await this.client.chat(this.projectId, text, range);
      this.addMessage({ role: "agent", text: result.reply });
      for (const diffId of result.diff_ids) await this.showProposal(diffId);
    } catch (err) {
      const why = err instanceof ApiError ? ` (${err.message})` : "";
      this.addMessage({
        role: "agent",
        text: `The agent could not answer${why}. Check that the agent service runs, then send the message again.`,
      });
    }
    this.set({ chatBusy: false });
  }

  private async showProposal(diffId: string): Promise<void> {
    const p = await this.client.getDiff(this.projectId, diffId);
    this.addMessage({
      role: "agent",
      text: "",
      diff: {
        diffId,
        summary: p.summary,
        diff: p.diff ?? null,
        clip: p.clip ?? null,
        status: "pending",
      },
    });
  }

  private setDiffStatus(id: string, status: DiffStatus): void {
    this.set({
      chat: this.state.chat.map((m) =>
        m.id === id && m.diff ? { ...m, diff: { ...m.diff, status } } : m,
      ),
    });
  }

  private pending(id: string): PendingDiff | undefined {
    const m = this.state.chat.find((x) => x.id === id);
    return m?.diff?.status === "pending" ? m.diff : undefined;
  }

  /** The only commit path for agent proposals (ADR 0002): the server approves and applies. */
  async approve(id: string): Promise<void> {
    const pending = this.pending(id);
    if (!pending) return;
    this.set({ busy: true });
    try {
      await this.client.approveDiff(this.projectId, pending.diffId);
      await this.refetch();
      this.setUndoDepth(this.undoDepth + 1);
      this.setDiffStatus(id, "applied");
      this.set({ busy: false, banner: null });
    } catch (err) {
      const { stale } = await this.fail(err);
      if (stale) this.setDiffStatus(id, "stale");
    }
  }

  async reject(id: string): Promise<void> {
    const pending = this.pending(id);
    if (!pending) return;
    try {
      await this.client.rejectDiff(this.projectId, pending.diffId);
      this.setDiffStatus(id, "rejected");
    } catch (err) {
      await this.fail(err);
    }
  }
}
