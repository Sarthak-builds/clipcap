"use client";

import { useMemo, useRef, useState } from "react";
import type { ApiClient } from "../api/client";
import type { Project } from "../api/types";
import { EditorSession } from "../lib/session";
import { CaptionList } from "./CaptionList";
import { ChatPanel } from "./ChatPanel";
import { Player } from "./Player";
import { useSessionState } from "./useSession";

interface Props {
  client: ApiClient;
  project: Project;
  apiBase: string;
}

export function Editor({ client, project, apiBase }: Props) {
  // `caption` is non-null here: the page opens the editor only for status "done".
  const initial = project.caption;
  const session = useMemo(
    () => (initial ? new EditorSession(client, project.id, initial) : null),
    [client, project.id, initial],
  );
  if (!session) return null;
  return <EditorBody session={session} project={project} client={client} apiBase={apiBase} />;
}

function EditorBody({ session, project, client, apiBase }: { session: EditorSession } & Props) {
  const state = useSessionState(session);
  const [time, setTime] = useState(0);
  const [tab, setTab] = useState<"captions" | "chat">("captions");
  const seekRef = useRef<(t: number) => void>(() => undefined);
  const hasVideo = true;

  return (
    <main className="editor">
      <div className="editor__bar" style={{ gridColumn: "1 / -1" }}>
        <div>
          <h1>{project.filename}</h1>
          <p className="muted tnum">Revision {state.caption.revision}</p>
        </div>
        <div className="row">
          <button
            type="button"
            className="btn"
            disabled={!state.canUndo || state.busy}
            onClick={() => void session.undo()}
          >
            Undo
          </button>
          <a className="btn" href={`${apiBase}${project.export_links.srt ?? "#"}`}>
            Download SRT
          </a>
          <a className="btn" href={`${apiBase}${project.export_links.vtt ?? "#"}`}>
            Download VTT
          </a>
        </div>
      </div>

      {state.banner ? (
        <div
          className={`banner${state.banner.kind === "error" ? " banner--error" : ""}`}
          role={state.banner.kind === "error" ? "alert" : "status"}
          style={{ gridColumn: "1 / -1" }}
        >
          {state.banner.text}{" "}
          <button type="button" className="btn btn--small" onClick={() => session.dismissBanner()}>
            Dismiss
          </button>
        </div>
      ) : null}

      <div className="tabs" role="tablist" style={{ gridColumn: "1 / -1" }}>
        {(["captions", "chat"] as const).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            className="btn tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
          >
            {t === "captions" ? "Captions" : "Chat"}
          </button>
        ))}
      </div>

      <section className="editor__video" aria-label="Preview">
        {hasVideo ? (
          <VideoWithSeek
            src={client.videoUrl(project.id)}
            session={session}
            time={time}
            setTime={setTime}
            seekRef={seekRef}
          />
        ) : null}
      </section>

      <section
        className="panel editor__list"
        aria-label="Captions"
        data-hidden={tab !== "captions"}
      >
        <div className="panel__head">
          <h2>Captions</h2>
        </div>
        <div className="panel__body">
          <CaptionList
            session={session}
            state={state}
            time={time}
            onSeek={(t) => seekRef.current(t)}
          />
        </div>
      </section>

      <section className="panel editor__chat" aria-label="Chat" data-hidden={tab !== "chat"}>
        <div className="panel__head">
          <h2>Agent</h2>
        </div>
        <ChatPanel session={session} state={state} />
      </section>
    </main>
  );
}

function VideoWithSeek(props: {
  src: string;
  session: EditorSession;
  time: number;
  setTime: (t: number) => void;
  seekRef: { current: (t: number) => void };
}) {
  const state = useSessionState(props.session);
  props.seekRef.current = (t) => {
    const el = document.querySelector<HTMLVideoElement>(".stage video");
    if (el) {
      el.currentTime = t;
      props.setTime(t);
    }
  };
  return (
    <Player src={props.src} caption={state.caption} time={props.time} onTime={props.setTime} />
  );
}
