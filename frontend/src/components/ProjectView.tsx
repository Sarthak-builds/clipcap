"use client";

import Link from "next/link";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import type { Project } from "../api/types";
import { API_BASE, apiClient } from "./clientProvider";
import { Editor } from "./Editor";
import { SiteNav } from "./SiteNav";
import { EmptyState, ErrorState, LoadingRows } from "./StateViews";

const POLL_MS = 2000;

function Shell({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteNav />
      <main id="main" className="page page--upload">
        {children}
      </main>
    </>
  );
}

type Load =
  | { kind: "loading" }
  | { kind: "error"; detail: string }
  | { kind: "ok"; project: Project };

export function ProjectView({ id }: { id: string }) {
  const [load, setLoad] = useState<Load>({ kind: "loading" });

  const fetchOnce = useCallback(async () => {
    try {
      setLoad({ kind: "ok", project: await apiClient.getProject(id) });
    } catch {
      setLoad({
        kind: "error",
        detail: "The project could not load. It may be deleted, or the API is down.",
      });
    }
  }, [id]);

  const status = load.kind === "ok" ? load.project.status : null;
  useEffect(() => {
    void fetchOnce();
  }, [fetchOnce]);
  useEffect(() => {
    if (status !== "queued" && status !== "running") return;
    const timer = setInterval(() => void fetchOnce(), POLL_MS);
    return () => clearInterval(timer);
  }, [status, fetchOnce]);

  if (load.kind === "loading") {
    return (
      <Shell>
        <LoadingRows label="Loading project" />
      </Shell>
    );
  }
  if (load.kind === "error") {
    return (
      <Shell>
        <ErrorState
          title="Project not available"
          detail={load.detail}
          onRetry={() => void fetchOnce()}
        />
      </Shell>
    );
  }
  const { project } = load;
  if (project.status === "failed") {
    return (
      <Shell>
        <ErrorState
          title="Captioning failed"
          detail={project.error ?? "The job stopped without a reason. Upload the video again."}
        />
        <Link className="pill pill--outline" href="/upload">
          Upload another video
        </Link>
      </Shell>
    );
  }
  if (project.caption) {
    return <Editor client={apiClient} project={project} apiBase={API_BASE} />;
  }
  return (
    <Shell>
      <h1>{project.filename}</h1>
      <div role="status" aria-live="polite">
        <EmptyState title={`Status: ${project.status}`}>
          ClipCap is transcribing the video. This page updates by itself. Long videos take a few
          minutes.
        </EmptyState>
      </div>
    </Shell>
  );
}
