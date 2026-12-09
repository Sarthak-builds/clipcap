import { type ApiClient, ApiError, StaleRevisionError } from "../api/client";
import type { Caption, Diff, Edit } from "../api/types";
import { editWordOp, inverseOps, mergeOp, type OpResult, retimeOp, splitOp } from "./edits";

export type Result = { ok: true } | { ok: false; error: string };
export type DiffStatus = "pending" | "applied" | "rejected" | "stale";

export interface ChatMessage {
  id: string;
  role: "user" | "agent";
  text: string;
  diff?: { diff: Diff; status: DiffStatus };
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

/** UI state for one project. Framework-free: React reads it through `subscribe`/`getState`. */
export class EditorSession {
  private state: SessionState;
  private undoStack: Edit[][] = [];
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

  private setUndo(stack: Edit[][]): void {
    this.undoStack = stack;
    this.set({ canUndo: stack.length > 0 });
  }

  dismissBanner(): void {
    this.set({ banner: null });
  }

  async refetch(): Promise<void> {
    const project = await this.client.getProject(this.projectId);
    if (project.caption) this.set({ caption: project.caption });
  }

  /** Send ops against the current revision. Stale (409): refetch, tell the user, drop undo. */
  private async commit(
    ops: Edit[],
    opts: { base?: number; allowed?: Diff["touched"]; pushUndo?: boolean } = {},
  ): Promise<{ result: Result; stale: boolean }> {
    const before = this.state.caption;
    this.set({ busy: true });
    try {
      const caption = await this.client.patchCaptions(this.projectId, {
        base_revision: opts.base ?? before.revision,
        ops,
        ...(opts.allowed ? { allowed: opts.allowed } : {}),
      });
      if (opts.pushUndo !== false) {
        const inverse = inverseOps(before, ops);
        this.setUndo(inverse ? [...this.undoStack, inverse] : []);
      }
      this.set({ caption, banner: null, busy: false });
      return { result: { ok: true }, stale: false };
    } catch (err) {
      return this.fail(err);
    }
  }

  private async fail(err: unknown): Promise<{ result: Result; stale: boolean }> {
    if (err instanceof StaleRevisionError) {
      this.setUndo([]);
      try {
        await this.refetch();
      } catch {
        // Keep the old caption; the banner still tells the user to reload.
      }
      this.set({ busy: false, banner: { kind: "stale", text: STALE_TEXT } });
      return { result: { ok: false, error: STALE_TEXT }, stale: true };
    }
    const error =
      err instanceof ApiError
        ? `The server rejected the edit: ${err.message}.`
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

  async undo(): Promise<Result> {
    const inverse = this.undoStack[this.undoStack.length - 1];
    if (!inverse) return { ok: false, error: "Nothing to undo." };
    const { result } = await this.commit(inverse, { pushUndo: false });
    if (result.ok) this.setUndo(this.undoStack.slice(0, -1));
    return result;
  }

  private addMessage(m: Omit<ChatMessage, "id">): ChatMessage {
    const msg = { ...m, id: `m${this.nextId++}` };
    this.set({ chat: [...this.state.chat, msg] });
    return msg;
  }

  async sendChat(text: string): Promise<void> {
    this.addMessage({ role: "user", text });
    this.set({ chatBusy: true });
    try {
      const reply = await this.client.chat(this.projectId, text, this.state.caption.revision);
      this.addMessage({
        role: "agent",
        text: reply.reply,
        ...(reply.diff ? { diff: { diff: reply.diff, status: "pending" as const } } : {}),
      });
    } catch {
      this.addMessage({
        role: "agent",
        text: "The agent could not answer. Check that the agent service runs, then send the message again.",
      });
    }
    this.set({ chatBusy: false });
  }

  private setDiffStatus(id: string, status: DiffStatus): void {
    this.set({
      chat: this.state.chat.map((m) =>
        m.id === id && m.diff ? { ...m, diff: { ...m.diff, status } } : m,
      ),
    });
  }

  private pendingDiff(id: string): Diff | undefined {
    const m = this.state.chat.find((x) => x.id === id);
    return m?.diff?.status === "pending" ? m.diff.diff : undefined;
  }

  /** The only commit path for agent proposals (ADR 0002). */
  async approve(id: string): Promise<void> {
    const diff = this.pendingDiff(id);
    if (!diff) return;
    const { result, stale } = await this.commit(diff.ops, {
      base: diff.base_revision,
      allowed: diff.touched,
    });
    if (result.ok) this.setDiffStatus(id, "applied");
    else if (stale) this.setDiffStatus(id, "stale");
  }

  reject(id: string): void {
    if (this.pendingDiff(id)) this.setDiffStatus(id, "rejected");
  }
}
