"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import type { Project } from "../api/types";
import { API_BASE, apiClient } from "./clientProvider";
import { Editor } from "./Editor";
import { EmptyState, ErrorState, LoadingRows } from "./StateViews";

const POLL_MS = 2000;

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
      <main className="page">
        <LoadingRows label="Loading project" />
      </main>
    );
  }
  if (load.kind === "error") {
    return (
      <main className="page">
        <ErrorState
          title="Project not available"
          detail={load.detail}
          onRetry={() => void fetchOnce()}
        />
      </main>
    );
  }
  const { project } = load;
  if (project.status === "failed") {
    return (
      <main className="page">
        <ErrorState
          title="Captioning failed"
          detail={project.error ?? "The job stopped without a reason. Upload the video again."}
        />
        <Link href="/">Upload another video</Link>
      </main>
    );
  }
  if (project.caption) {
    return <Editor client={apiClient} project={project} apiBase={API_BASE} />;
  }
  return (
    <main className="page">
      <h1>{project.filename}</h1>
      <div role="status" aria-live="polite">
        <EmptyState title={`Status: ${project.status}`}>
          ClipForge is transcribing the video. This page updates by itself. Long videos take a few
          minutes.
        </EmptyState>
      </div>
    </main>
  );
}
