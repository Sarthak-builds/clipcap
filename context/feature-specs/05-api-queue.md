# 05 — API, store, job queue
- status: done (pending PR merge)
- branch: phase/05-api
- arch: architecture.md §3, §5, §8, §9, §10; ADR 0001, ADR 0004

## Goal
Expose Caption JSON and the pipeline through a REST API. Run the pipeline as a resumable background job. Keep upload, signing, rate limit, retention and logging safe.

## Concepts
- Store behind a Protocol (SQLite + in-memory fake) → `store/`
- Job queue behind a Protocol (inline fake + RQ/Redis) → `api/queue.py`
- Idempotent, resumable pipeline with retry and backoff → `services/pipeline.py`
- Signed links (HMAC + expiry) and per-IP rate limit → `api/security.py`

## Scope
In: routes of architecture §5, upload checks (FR-1), delete (FR-16), retention function, pipeline job, structured JSON logs with redaction, `docker-compose.yml` (Redis only), optional extra `api`.
Out: render (wired in a later phase; `POST /render` and `export?format=mp4` return 501 here; wired in 05b), auth, MCP, Langfuse, cleanup step body (hook only), clip finder, frontend.

## Seams under test
- HTTP (FastAPI TestClient with fakes): catches route, status and security behavior; misses real Redis and real FFmpeg.
- `run_pipeline(...)`: catches step order, resume, retry; misses real ASR.
- `Store` contract, run on both fake and SQLite: catches storage drift.
- `purge_expired(...)`: catches retention rules.
- Pure helpers: `sign/verify`, `RateLimiter`, `redact`, `sniff_video`.

## Acceptance criteria
- Given a `.mp4` with `ftyp` bytes within limits, when posted to `/projects`, then 202 and a project id (FR-1).
- Given a wrong extension, wrong magic bytes, too many bytes or too long duration, when posted, then 4xx and nothing stays on disk.
- Given a project with captions, when `PATCH` has the current `base_revision`, then revision rises by 1.
- Given a stale `base_revision`, when patched, then 409 and the caption is unchanged.
- Given an edit outside the allowed range, when patched, then 422.
- Given a project, when `GET /export?format=srt|vtt` has a valid signature, then the file is returned; a bad or expired signature gives 403; `mp4` gives 501 (wired in 05b).
- Given `DELETE /projects/{id}`, when done, then upload, outputs and rows are gone and `GET` gives 404 (FR-16).
- Given projects older than the retention age, when `purge_expired` runs, then only those are deleted.
- Given a pipeline that failed at step N, when run again, then steps before N are not run again.
- Given a step that fails once, when retried, then it succeeds after a backoff sleep; after max attempts the project is `failed`.
- Given more requests than the limit from one IP in the window, when sent, then 429.
- Given a log record with a secret key or token, when formatted, then the value is `[REDACTED]`.
- Given the hosted ASR flag, when not set at upload, then it is `false`.

## Tasks (one task = one session)
Mode: AI for all tasks. (This branch does them in one pass by request.)
### 5.1 Config + Store
Tests: test_store_returns_project_when_created · test_store_rejects_caption_when_revision_stale · test_store_deletes_all_rows_when_project_deleted (fake and SQLite).
### 5.2 Pipeline
Tests: test_pipeline_runs_steps_in_order_when_new · test_pipeline_skips_done_steps_when_resumed · test_pipeline_retries_with_backoff_when_step_fails · test_pipeline_marks_failed_when_attempts_exhausted.
### 5.3 Retention
Tests: test_purge_deletes_only_expired_projects_when_run.
### 5.4 Security helpers + logging
Tests: sign/verify, expiry, rate limit, redaction, magic bytes.
### 5.5 Routes + queue
Tests: one per criterion above. Build: `main.py`, `api/`, RQ queue (lazy import), `docker-compose.yml`, CI `uv sync --extra api`.

## Interfaces
`Store`, `MediaStore`, `JobQueue.enqueue(project_id)`, `Cleaner.clean(Caption) -> Caption`, `MediaTool`, `Transcriber`.
Export links are signed and listed in `GET /projects/{id}` (`export_links`). No extra route.

## Security notes
Project ids are random (uuid4 hex). Upload is streamed with a hard size cap. Paths come from ids, never from file names. Signature is compared in constant time. Hosted ASR is off unless the upload sets it. No shell with user data. Secrets are redacted in logs.

## Eval impact
None. Adds no metric.

## Done
- [x] Criteria pass · [ ] CI green · [x] coverage ≥ 80% on services/api logic (93% measured) · [ ] tracker updated (by user)
