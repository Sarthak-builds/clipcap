"use client";

import { useEffect, useRef, useState } from "react";
import type { Segment, Word } from "../api/types";
import { DEFAULT_LOW_CONF, isLowConfidence } from "../lib/edits";
import { activeWordId } from "../lib/overlay";
import type { EditorSession, Result, SessionState } from "../lib/session";
import { formatTime } from "../lib/time";
import { EmptyState } from "./StateViews";

interface Props {
  session: EditorSession;
  state: SessionState;
  time: number;
  onSeek: (t: number) => void;
}

export function CaptionList({ session, state, time, onSeek }: Props) {
  const [editing, setEditing] = useState<string | null>(null);
  const { caption } = state;
  if (caption.segments.length === 0) {
    return (
      <EmptyState title="No captions yet">
        The transcript has no speech. Upload a video with spoken audio.
      </EmptyState>
    );
  }
  const presets = Object.keys(caption.styles ?? {});
  return (
    <ol className="stack" style={{ listStyle: "none", margin: 0, padding: 0 }}>
      {caption.segments.map((seg, i) => (
        <SegmentRow
          key={seg.id}
          seg={seg}
          isLast={i === caption.segments.length - 1}
          presets={presets}
          session={session}
          busy={state.busy}
          time={time}
          editing={editing}
          setEditing={setEditing}
          onSeek={onSeek}
        />
      ))}
    </ol>
  );
}

interface RowProps {
  seg: Segment;
  isLast: boolean;
  presets: string[];
  session: EditorSession;
  busy: boolean;
  time: number;
  editing: string | null;
  setEditing: (id: string | null) => void;
  onSeek: (t: number) => void;
}

function SegmentRow(p: RowProps) {
  const { seg, session } = p;
  const active = p.time >= seg.start && p.time < seg.end;
  const nowId = active ? activeWordId(seg, p.time) : undefined;
  const hasLow = seg.words.some((w) => isLowConfidence(w, DEFAULT_LOW_CONF));
  const editedWord = seg.words.find((w) => w.id === p.editing);
  const ref = useRef<HTMLLIElement>(null);
  // The active line follows playback. "nearest" avoids a jump when it is already visible.
  useEffect(() => {
    if (active) ref.current?.scrollIntoView({ block: "nearest" });
  }, [active]);
  return (
    <li ref={ref} className="cap" data-active={active}>
      <div className="cap__head">
        <button
          type="button"
          className="pill pill--outline pill--xs"
          onClick={() => p.onSeek(seg.start)}
        >
          <span className="mono">{formatTime(seg.start)}</span>
          <span className="sr-only"> Jump to this line</span>
        </button>
        {hasLow ? <span className="chip chip--warn">Low confidence</span> : null}
        {seg.status !== "ok" ? <span className="chip">{seg.status}</span> : null}
        <span style={{ flex: 1 }} />
        <label>
          <span className="sr-only">Style preset</span>
          <select
            className="field field--sm"
            value={seg.style_id}
            disabled={p.busy || p.presets.length < 2}
            title={
              p.presets.length < 2
                ? "This project has one preset. Projects made before presets existed keep one."
                : undefined
            }
            onChange={(e) => void session.setPreset(seg.id, e.target.value)}
          >
            {p.presets.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="pill pill--outline pill--xs"
          disabled={p.busy || p.isLast}
          onClick={() => void session.merge(seg.id)}
        >
          Merge with next
        </button>
      </div>
      <div className="words">
        {seg.words.map((w) => (
          <button
            key={w.id}
            type="button"
            className="word"
            data-low={isLowConfidence(w, DEFAULT_LOW_CONF)}
            data-now={w.id === nowId}
            aria-pressed={p.editing === w.id}
            title={`Confidence ${(w.conf * 100).toFixed(0)}%`}
            onClick={() => p.setEditing(p.editing === w.id ? null : w.id)}
          >
            {w.text}
          </button>
        ))}
      </div>
      {editedWord ? (
        <WordEditor
          key={editedWord.id}
          seg={seg}
          word={editedWord}
          session={session}
          busy={p.busy}
          done={() => p.setEditing(null)}
        />
      ) : null}
    </li>
  );
}

function WordEditor(props: {
  seg: Segment;
  word: Word;
  session: EditorSession;
  busy: boolean;
  done: () => void;
}) {
  const { seg, word, session } = props;
  const [text, setText] = useState(word.text);
  const [start, setStart] = useState(String(word.start));
  const [end, setEnd] = useState(String(word.end));
  const [error, setError] = useState<string | null>(null);
  const isFirst = seg.words[0]?.id === word.id;

  const run = async (action: Promise<Result>, close = true) => {
    const res = await action;
    if (res.ok) {
      setError(null);
      if (close) props.done();
    } else setError(res.error);
  };

  return (
    <form
      className="stack stack--sm"
      onSubmit={(e) => {
        e.preventDefault();
        void run(session.editWord(word.id, text));
      }}
      onKeyDown={(e) => e.key === "Escape" && props.done()}
    >
      <div className="row">
        <label>
          <span className="sr-only">Word text</span>
          <input
            className="word-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            // biome-ignore lint/a11y/noAutofocus: focus moves to the field the user just opened
            autoFocus
          />
        </label>
        <button type="submit" className="pill pill--primary pill--xs" disabled={props.busy}>
          Save text
        </button>
        <button
          type="button"
          className="pill pill--outline pill--xs"
          disabled={props.busy || isFirst}
          title={isFirst ? "The first word cannot start a new line." : undefined}
          onClick={() => void run(session.split(seg.id, word.id))}
        >
          Split before
        </button>
      </div>
      <div className="row">
        <label className="muted">
          Start (s){" "}
          <input
            className="word-input mono"
            type="number"
            step="0.01"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <label className="muted">
          End (s){" "}
          <input
            className="word-input mono"
            type="number"
            step="0.01"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </label>
        <button
          type="button"
          className="pill pill--outline pill--xs"
          disabled={props.busy}
          onClick={() => void run(session.retime(word.id, Number(start), Number(end)))}
        >
          Save timing
        </button>
        <button type="button" className="pill pill--outline pill--xs" onClick={props.done}>
          Cancel
        </button>
      </div>
      {error ? (
        <p className="field-error" role="alert">
          {error}
        </p>
      ) : null}
    </form>
  );
}
