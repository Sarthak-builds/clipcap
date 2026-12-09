"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { ApiError, type Language } from "../api/client";
import { apiClient } from "./clientProvider";
import { ErrorState } from "./StateViews";

export function UploadForm() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [language, setLanguage] = useState<Language>("auto-hinglish");
  const [hosted, setHosted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
    <form className="stack" onSubmit={submit}>
      <label className="stack">
        <span>Video file (mp4 or mov)</span>
        <input
          className="field"
          type="file"
          accept=".mp4,.mov,video/mp4,video/quicktime"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          required
        />
      </label>
      <label className="stack">
        <span>Spoken language</span>
        <select
          className="field"
          value={language}
          onChange={(e) => setLanguage(e.target.value as Language)}
        >
          <option value="auto-hinglish">Hinglish (Hindi and English mixed)</option>
          <option value="hi">Hindi</option>
          <option value="en">English</option>
        </select>
      </label>
      <label className="row">
        <input type="checkbox" checked={hosted} onChange={(e) => setHosted(e.target.checked)} />
        <span>Use a hosted speech service. The audio leaves this machine.</span>
      </label>
      {error ? <ErrorState title="Upload failed" detail={error} /> : null}
      <div>
        <button type="submit" className="btn btn--primary" disabled={!file || busy}>
          {busy ? "Uploading…" : "Upload and caption"}
        </button>
      </div>
    </form>
  );
}
