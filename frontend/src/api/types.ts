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

export type ChatResult = S["ChatOut"];
/** A stored agent proposal (ADR 0002) plus the user's decision. `GET /projects/{id}/diffs/{id}`. */
export type DiffProposal = S["DiffOut"];
export type Diff = NonNullable<DiffProposal["diff"]>;
export type ClipAdjust = NonNullable<DiffProposal["clip"]>;
