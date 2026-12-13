# Architecture

## 1. Stack
| Layer | Choice | Note |
|---|---|---|
| Backend | Python 3.12 (`uv`), FastAPI, Pydantic v2 | REST + job submission |
| Storage | SQLite (metadata), local disk (media) | S3 later only if deploy needs it |
| Queue | RQ + Redis in Docker | Added in phase 05. Not Celery. |
| ASR | faster-whisper large-v3 int8 (default), Hinglish fine-tune, Groq, Sarvam | One `Transcriber` Protocol. Hosted = opt-in. |
| LLM | Gemini (REST) or Claude API | Cleanup, clip scoring, agent. One `Llm` Protocol, `CLIPCAP_LLM_PROVIDER` switch (ADR 0006). Model IDs from config. |
| Orchestration | LangGraph | Quality loop, clip critic, editing agent |
| Agent tools | Official MCP SDK (Python) | Caption server |
| Media | FFmpeg, libass (ASS) | Burn-in, karaoke highlight |
| Tracing | Langfuse (Docker self-host or cloud free) | Cost + latency per job |
| Frontend | Next.js, React, `<video>` + caption overlay | Preview reads the same style data as the render |
| Tooling | `ruff`, `pyright`, `pytest`, `biome`, GitHub Actions | CI: lint, types, unit tests only |

## 2. System diagram
```
upload → FFmpeg audio → ASR (Transcriber) → cleanup (Claude + verifier) → segmentation
                              ▲   quality loop (LangGraph) ▲                  │
                                                                              ▼
                                                                     Caption JSON (revision N)
                         ┌─────────────┬──────────────┬─────────────┐
                    Editor UI     MCP server      Clip finder     Renderer → mp4 / SRT / VTT
                                      ▲
                               LangGraph agent (MCP client) → diff → approve → apply_diff
Evals + Langfuse tracing around every step.
```
Pipeline writes once into Caption JSON. All consumers read and write it. An edit never triggers ASR.

## 3. Module boundaries
Dependency direction (inward only): `api` → `services` → `domain` ← `adapters`.
- `domain/`: Pydantic models (Caption JSON), pure logic (segmentation, verifier, diff, revision). No I/O.
- `adapters/`: Protocol implementations: `Transcriber`, `Llm`, `MediaTool` (FFmpeg), `Store`.
- `services/`: pipeline steps, job orchestration, LangGraph graphs.
- `api/`: FastAPI routes. `mcp/`: MCP server (thin: calls services).
- `evals/`: harness and datasets loaders. Imports adapters, never `api`.

Config: `app/config.py` is the one place that reads env names and defaults. `Settings` holds typed `llm` and `asr` groups. Adapters, factories, jobs and agent wiring take them, not env dicts. Exceptions: Langfuse keys and eval license/cost.

## 4. Data model
Caption JSON is the single source of truth (ADR 0001).
- `project_id`, `video{path, duration_s}`, `language`, `script`, `revision`.
- `segments[]`: `id, start, end, confidence, status(ok|flagged|fallback), style_id, words[]`.
- `words[]`: `id, text, start, end, conf, lang`.
- `styles{}`: font, size, color, outline, background, position, highlight.
- `clips[]`: `id, start, end, score, reason`. `glossary[]`: `term, variants[]`.
- Invariants: word times monotonic and inside their segment; every edit increments `revision`; MCP rejects stale revision.

## 5. API contract
- `POST /projects` (upload, start job) · `GET /projects/{id}` · `PATCH /projects/{id}/captions` (with `base_revision`)
- `GET /projects/{id}/clips` · `POST /projects/{id}/render` · `GET /projects/{id}/export?format=srt|vtt|mp4`
- `DELETE /projects/{id}` · `GET /health`
- Frontend client is generated from the OpenAPI schema.

## 6. MCP tools (ADR 0002)
Read: `get_captions(start,end)`, `find_low_confidence(threshold)`, `search_words(query,lang?)`, `list_clips()`.
Write (return a proposed diff, never apply): `edit_caption`, `set_style`, `shift_timing`, `adjust_clip`.
Commit: `apply_diff(diff_id)` → new revision, or error if stale.
Rules: tool results labeled as data; edits outside the requested range rejected; every write carries its base revision.

## 7. Algorithms per layer
1. **Audio**: FFmpeg → 16 kHz mono WAV, loudness normalize. Over-limit input chunked at silence with small overlap.
2. **ASR**: language forced (`hi`, `en`, `auto-hinglish`); returns segments, words, times, per-word conf. Forced alignment (WhisperX-style) if timing drifts.
3. **Cleanup**: Claude gets segment, target script, glossary. Verifier: same word count, no time change, no glossary term lost. Retry once, then keep raw ASR text and flag (ADR 0003).
4. **Quality loop (LangGraph)**: nodes transcribe, score, retry, clean, verify, flag. Retry ≤ 2 per segment. Limits: 20 steps, per-video cost cap. Trace stored.
5. **Segmentation**: ≤ 42 chars/line, ≤ 2 lines, ≤ 6 s, break at pause > 300 ms. Reel mode: 1–3 words at a time.
6. **Clip finder (P1)**: candidates from topic shifts + pauses; LLM scores hook, completeness, ending; critic rejects mid-sentence cuts; snap to sentence ends; trim silence > 600 ms and fillers with 100 ms buffer.
7. **Render**: Caption JSON → ASS; FFmpeg burn-in; ASS karaoke tags for word highlight. Default 1080×1920, option 1920×1080.
8. **Editing agent (LangGraph, MCP client)**: plan → read tools → propose diff → wait approval. Step cap and cost cap.

## 8. Security model
See CLAUDE.md §10. Extra: signed download links, rate limits, upload sniffing (extension + magic bytes), no shell from transcript content, retention job deletes expired uploads. Hosted ASR opt-in per project (ADR 0004).

## 9. Observability
One Langfuse trace per job: step latency, tokens, cost, errors. Agent runs store tool-call trace. Secrets redacted in logs. Logs are structured JSON.

## 10. Test strategy
- Unit: pure logic with fakes. No network, GPU or Docker. < 10 s.
- Integration (marked): FFmpeg, SQLite, Redis.
- Golden: Caption JSON → ASS text; preview vs render frame (SSIM, threshold set after first measure).
- Coverage gate: 80% on logic modules.

## 11. Eval method
Evals first. Datasets: 20–30 clips (30–90 s; Hinglish, Hindi, English) with reference transcripts per the labeling guide; 5–10 long videos with hand-picked clip ranges; 40-case failure-mode suite. WER after normalization + variants table. Reports in `docs/eval-reports/`, measured values only. Evals run by hand, never in CI. Raw media is not committed.

| Area | Metric |
|---|---|
| ASR | WER per model and language |
| Cleanup | WER before/after; word-count violations |
| Timing | Mean word-start error (ms), 5 hand-timed clips |
| Clips | IoU vs hand-picked; mid-sentence cut rate |
| Agent | Pass rate per failure category |
| System | Cost and latency per video minute |

## 12. Latency budget
Goals until phase 01 benchmark: ASR < 5 min per 10-min video; whole job < 10 min; edit → preview re-render < 1 s.

## 13. Repo layout
```
backend/  app/{api,mcp,domain,adapters,services}  evals/  tests/  pyproject.toml
frontend/ (Next.js)
context/  docs/  .claude/
docker-compose.yml  Makefile (planned)
```

## 14. Risks
Hinglish ASR stays inaccurate (compare models early) · timestamp drift (forced alignment) · cleanup changes words (verifier) · prompt injection via speech (data labeling + approval) · preview ≠ render (one style schema, golden frame) · slow on 4 GB GPU (small model, hosted opt-in, cost cap) · model/font license blocks deploy (check cards) · scope creep (phase gates, cut order).
