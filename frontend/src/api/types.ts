import type { components } from "./schema.gen";

type S = components["schemas"];

export type Caption = S["Caption"];
export type Segment = S["Segment"];
export type Word = S["Word"];
export type Style = S["Style"];
export type Clip = S["Clip"];
export type TimeRange = S["TimeRange"];
export type Project = S["ProjectOut"];
export type Edit = S["PatchRequest"]["ops"][number];
export type PatchRequest = S["PatchRequest"];

/**
 * A proposed edit set from the agent (ADR 0002). Mirrors backend `domain.edits.Diff`.
 * Not in the OpenAPI schema yet: phase 07 adds the chat route. Assumed contract.
 */
export interface Diff {
  base_revision: number;
  ops: Edit[];
  touched: TimeRange;
}

/** `POST /projects/{id}/chat` response. Assumed contract (phase 07). */
export interface ChatReply {
  reply: string;
  diff: Diff | null;
}
