"use client";

import { useMemo, useRef, useState } from "react";
import type { ApiClient } from "../api/client";
import type { Project } from "../api/types";
import { activeSegment } from "../lib/overlay";
import { EditorSession } from "../lib/session";
import { Brand } from "./Brand";
import { CaptionList } from "./CaptionList";
import { ChatPanel } from "./ChatPanel";
import { Player } from "./Player";
import { ThemeToggle } from "./ThemeToggle";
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

const SCRIPT_LABEL = { romanized: "Roman script", devanagari: "Devanagari script" } as const;

function EditorBody({ session, project, client, apiBase }: { session: EditorSession } & Props) {
  const state = useSessionState(session);
  const [time, setTime] = useState(0);
  const [tab, setTab] = useState<"captions" | "chat">("captions");
  const seekRef = useRef<(t: number) => void>(() => undefined);
  const current = activeSegment(state.caption, time);
  const presets = Object.keys(state.caption.styles ?? {});
  const links = [
    { key: "srt", label: "SRT", href: project.export_links.srt },
    { key: "vtt", label: "VTT", href: project.export_links.vtt },
  ];

  return (
    <div className="app">
      <header className="topbar">
        <Brand />
        <div className="topbar__file">
          <h1 className="topbar__name" title={project.filename}>
            {project.filename}
          </h1>
          <span className="chip">{project.status === "done" ? "Ready" : project.status}</span>
          <span className="muted tnum topbar__rev">Revision {state.caption.revision}</span>
        </div>
        <div className="topbar__end">
          <button
            type="button"
            className="pill pill--outline pill--sm"
            disabled={!state.canUndo || state.busy}
            onClick={() => void session.undo()}
          >
            Undo
          </button>
          <ThemeToggle />
        </div>
      </header>

      {state.banner ? (
        <div
          className={`banner${state.banner.kind === "error" ? " banner--error" : ""}`}
          role={state.banner.kind === "error" ? "alert" : "status"}
        >
          <span>{state.banner.text}</span>
          <button
            type="button"
            className="pill pill--outline pill--sm"
            onClick={() => session.dismissBanner()}
          >
            Dismiss
          </button>
        </div>
      ) : null}

      <main id="main" className="workspace" data-tab={tab}>
        <div className="tabs" role="tablist" aria-label="Editor panels">
          {(["captions", "chat"] as const).map((t) => (
            <button
              key={t}
              type="button"
              role="tab"
              id={`tab-${t}`}
              aria-controls={`panel-${t}`}
              className="tab"
              aria-selected={tab === t}
              onClick={() => setTab(t)}
            >
              {t === "captions" ? "Captions" : "Chat"}
            </button>
          ))}
        </div>

        <section
          id="panel-captions"
          role="tabpanel"
          aria-labelledby="tab-captions"
          className="pane pane--captions"
        >
          <h2 className="pane__title">Captions</h2>
          <div className="pane__scroll">
            <CaptionList
              session={session}
              state={state}
              time={time}
              onSeek={(t) => seekRef.current(t)}
            />
          </div>
        </section>

        <section className="pane pane--video" aria-label="Preview">
          <VideoWithSeek
            src={client.videoUrl(project.id)}
            session={session}
            time={time}
            setTime={setTime}
            seekRef={seekRef}
          />
          <div className="stagebar">
            <span className="chip">{SCRIPT_LABEL[state.caption.script]}</span>
            <label className="stagebar__field">
              <span className="muted">Style of this line</span>
              <select
                className="field field--sm"
                name="style"
                value={current?.style_id ?? ""}
                disabled={!current || state.busy || presets.length < 2}
                onChange={(e) => current && void session.setPreset(current.id, e.target.value)}
              >
                {current ? null : <option value="">Play to pick a line</option>}
                {presets.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </label>
            <span className="stagebar__links">
              {links.map((l) =>
                l.href ? (
                  <a
                    key={l.key}
                    className="pill pill--outline pill--sm"
                    href={`${apiBase}${l.href}`}
                  >
                    Export {l.label}
                  </a>
                ) : null,
              )}
            </span>
          </div>
        </section>

        <section
          id="panel-chat"
          role="tabpanel"
          aria-labelledby="tab-chat"
          className="pane pane--chat"
        >
          <h2 className="pane__title">Agent</h2>
          <ChatPanel session={session} state={state} />
        </section>
      </main>
    </div>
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
