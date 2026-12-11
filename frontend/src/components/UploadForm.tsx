"use client";

import { useRouter } from "next/navigation";
import { type DragEvent, type FormEvent, useId, useRef, useState } from "react";
import { ApiError, type Language } from "../api/client";
import { checkVideoFile } from "../lib/upload";
import { apiClient } from "./clientProvider";
import { ErrorState } from "./StateViews";

function formatSize(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function UploadForm() {
  const router = useRouter();
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [language, setLanguage] = useState<Language>("auto-hinglish");
  const [hosted, setHosted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const choose = (next: File | null) => {
    if (!next) return;
    const check = checkVideoFile(next);
    if (check.ok) {
      setFile(next);
      setFileError(null);
    } else {
      setFile(null);
      setFileError(check.error);
    }
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    choose(e.dataTransfer.files[0] ?? null);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const { id } = await apiClient.uploadVideo(file, { language, hostedAsr: hosted });
      router.push(`/projects/${id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `The server rejected the file (${err.status}): ${err.message}.`
          : "The API did not answer. Check that it runs, then try again.",
      );
      setBusy(false);
    }
  };

  return (
    <form className="stack stack--lg" onSubmit={submit}>
      {/* A drop zone for pointer users. The visible button and the input keep keyboard use. */}
      {/* biome-ignore lint/a11y/noStaticElementInteractions: drag and drop is a pointer extra; the file input is the keyboard path */}
      <div
        className="drop"
        data-over={dragging}
        data-has-file={file !== null}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <label htmlFor={inputId} className="drop__label">
          {file ? file.name : "Drop a video here, or choose a file"}
        </label>
        <p className="muted drop__hint">
          {file
            ? formatSize(file.size)
            : "mp4 or mov. The file stays on your machine unless you turn on hosted transcription."}
        </p>
        <input
          ref={inputRef}
          id={inputId}
          name="video"
          className="sr-only"
          type="file"
          accept=".mp4,.mov,video/mp4,video/quicktime"
          onChange={(e) => choose(e.target.files?.[0] ?? null)}
        />
        <button
          type="button"
          className="pill pill--outline"
          onClick={() => inputRef.current?.click()}
        >
          {file ? "Choose another file" : "Choose a file"}
        </button>
      </div>
      {fileError ? (
        <p className="field-error" role="alert">
          {fileError}
        </p>
      ) : null}

      <label className="stack">
        <span>Spoken language</span>
        <select
          className="field"
          name="language"
          value={language}
          onChange={(e) => setLanguage(e.target.value as Language)}
        >
          <option value="auto-hinglish">Hinglish (Hindi and English mixed)</option>
          <option value="hi">Hindi</option>
          <option value="en">English</option>
        </select>
      </label>
      <label className="check">
        <input
          type="checkbox"
          name="hosted_asr"
          checked={hosted}
          onChange={(e) => setHosted(e.target.checked)}
        />
        <span>Use a hosted speech service. The audio leaves this machine.</span>
      </label>
      {error ? <ErrorState title="Upload failed" detail={error} /> : null}
      <div className="row" aria-live="polite">
        <button type="submit" className="pill pill--primary pill--lg" disabled={!file || busy}>
          {busy ? "Uploading\u2026" : "Upload and caption"}
        </button>
        {busy ? <span className="muted">Sending the file. Keep this page open.</span> : null}
      </div>
    </form>
  );
}
