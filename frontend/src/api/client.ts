import type { Caption, ChatReply, Edit, Project, TimeRange } from "./types";

export type Language = "hi" | "en" | "auto-hinglish";

export interface UploadOptions {
  language: Language;
  hostedAsr: boolean;
}

export interface PatchBody {
  base_revision: number;
  ops: Edit[];
  allowed?: TimeRange | null;
}

/** Everything the UI needs from the server. The editor depends on this, never on `fetch`. */
export interface ApiClient {
  uploadVideo(file: File, options: UploadOptions): Promise<{ id: string; status: string }>;
  getProject(id: string): Promise<Project>;
  patchCaptions(id: string, body: PatchBody): Promise<Caption>;
  chat(id: string, message: string, baseRevision: number): Promise<ChatReply>;
  videoUrl(id: string): string;
}

/** The edit used an old revision (HTTP 409). Refetch before trying again. */
export class StaleRevisionError extends Error {
  override name = "StaleRevisionError";
}

/** Any other non-2xx answer. `status` is the HTTP code. */
export class ApiError extends Error {
  override name = "ApiError";
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

async function detail(res: Response): Promise<string> {
  try {
    const body: unknown = await res.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const d = (body as { detail: unknown }).detail;
      if (typeof d === "string") return d;
    }
  } catch {
    // Body is not JSON: use the status text below.
  }
  return res.statusText || `HTTP ${res.status}`;
}

export class HttpApiClient implements ApiClient {
  constructor(
    private readonly baseUrl: string,
    private readonly fetcher: FetchLike = (input, init) => fetch(input, init),
  ) {}

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await this.fetcher(`${this.baseUrl}${path}`, init);
    if (res.status === 409) throw new StaleRevisionError(await detail(res));
    if (!res.ok) throw new ApiError(res.status, await detail(res));
    return (await res.json()) as T;
  }

  private json(method: string, body: unknown): RequestInit {
    return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  }

  uploadVideo(file: File, options: UploadOptions): Promise<{ id: string; status: string }> {
    const form = new FormData();
    form.append("file", file);
    form.append("language", options.language);
    form.append("hosted_asr", String(options.hostedAsr));
    return this.request("/projects", { method: "POST", body: form });
  }

  getProject(id: string): Promise<Project> {
    return this.request(`/projects/${encodeURIComponent(id)}`);
  }

  patchCaptions(id: string, body: PatchBody): Promise<Caption> {
    return this.request(`/projects/${encodeURIComponent(id)}/captions`, this.json("PATCH", body));
  }

  chat(id: string, message: string, baseRevision: number): Promise<ChatReply> {
    return this.request(
      `/projects/${encodeURIComponent(id)}/chat`,
      this.json("POST", { message, base_revision: baseRevision }),
    );
  }

  videoUrl(id: string): string {
    return `${this.baseUrl}/projects/${encodeURIComponent(id)}/video`;
  }
}
