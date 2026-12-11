"use client";

import { useState } from "react";
import type { Caption } from "../api/types";
import { diffView } from "../lib/diffView";
import type { ChatMessage, EditorSession, SessionState } from "../lib/session";
import { EmptyState } from "./StateViews";

export function ChatPanel({ session, state }: { session: EditorSession; state: SessionState }) {
  const [draft, setDraft] = useState("");
  const send = () => {
    const text = draft.trim();
    if (!text || state.chatBusy) return;
    setDraft("");
    void session.sendChat(text);
  };
  return (
    <>
      <div className="chat__log pane__scroll" aria-live="polite">
        {state.chat.length === 0 ? (
          <EmptyState title="Ask for a caption change">
            Try: "Fix the spelling of every low-confidence word." The agent proposes a change. You
            approve it before anything is saved.
          </EmptyState>
        ) : (
          state.chat.map((m) => (
            <Message
              key={m.id}
              message={m}
              caption={state.caption}
              session={session}
              busy={state.busy}
            />
          ))
        )}
        {state.chatBusy ? (
          <p className="muted" role="status">
            {"The agent is working…"}
          </p>
        ) : null}
      </div>
      <form
        className="chatform"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <label className="sr-only" htmlFor="chat-input">
          Message to the caption agent
        </label>
        <input
          id="chat-input"
          className="field"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={"Ask for a change…"}
          autoComplete="off"
        />
        <button
          type="submit"
          className="pill pill--primary pill--sm"
          disabled={state.chatBusy || !draft.trim()}
        >
          Send
        </button>
      </form>
    </>
  );
}

function Message(props: {
  message: ChatMessage;
  caption: Caption;
  session: EditorSession;
  busy: boolean;
}) {
  const { message: m, session } = props;
  return (
    <div className="stack">
      {/* Text node only: agent and transcript text are untrusted data. */}
      {m.text ? <div className={`msg msg--${m.role}`}>{m.text}</div> : null}
      {m.diff ? (
        <section className="diff" aria-label="Proposed change">
          <h3>Proposed change</h3>
          <p>{m.diff.summary}</p>
          {m.diff.diff
            ? diffView(props.caption, m.diff.diff).map((row) => (
                <div key={row.key} className="diff__row">
                  <div>
                    <div className="diff__label">Before, {row.label}</div>
                    <div className="diff__side diff__side--before">{row.before}</div>
                  </div>
                  <div>
                    <div className="diff__label">After</div>
                    <div className="diff__side diff__side--after">{row.after}</div>
                  </div>
                </div>
              ))
            : null}
          <DiffActions id={m.id} status={m.diff.status} session={session} busy={props.busy} />
        </section>
      ) : null}
    </div>
  );
}

const STATUS_TEXT = {
  applied: "Approved and saved.",
  rejected: "Rejected. Nothing changed.",
  stale: "Out of date. The captions changed after this proposal. Ask again.",
} as const;

function DiffActions(props: {
  id: string;
  status: "pending" | "applied" | "rejected" | "stale";
  session: EditorSession;
  busy: boolean;
}) {
  if (props.status !== "pending") {
    return (
      <p className="muted" role="status">
        {STATUS_TEXT[props.status]}
      </p>
    );
  }
  return (
    <div className="row">
      <button
        type="button"
        className="pill pill--primary pill--sm"
        disabled={props.busy}
        onClick={() => void props.session.approve(props.id)}
      >
        Approve
      </button>
      <button
        type="button"
        className="pill pill--danger pill--sm"
        disabled={props.busy}
        onClick={() => props.session.reject(props.id)}
      >
        Reject
      </button>
    </div>
  );
}
