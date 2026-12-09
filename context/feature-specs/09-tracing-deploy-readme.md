# 09 — Tracing, deploy, README
- status: in progress
- branch: phase/09-tracing-readme
- arch: architecture.md §8, §9, §13; FR-12; ADR 0004

## Goal
Make every job observable (Langfuse trace with step latency, tokens, cost, errors), run the stack with one command (Docker), and ship a README and demo script that show the project to a reader in five minutes.

## Concepts
- Tracer adapters behind the two existing `Tracer` Protocols → `adapters/tracing/`
- Optional extra `tracing` (Langfuse SDK), lazy import, no-op tracer when keys are missing
- Secret redaction before any payload leaves the process → `adapters/tracing/redact.py`
- Cost from config prices, never hard-coded → `adapters/tracing/cost.py`, `config.py`
- Per-job trace in the pipeline job → `services/pipeline.py`

## Scope
In: tasks 9.1–9.4, `tracing` extra, Dockerfile (backend), compose services `api`, `worker`, `redis`, optional `langfuse` profile, `.env.example` entries, README, `docs/DEMO.md`.
Out: frontend Dockerfile (no `frontend/` on main), changes to agent or quality-loop logic (the tracer is only injected), hosted deploy, dashboards, any eval number without a real report.

## Seams under test
- `build_tracer(env, prices, client_factory)`: catches key handling and the no-op fallback. Misses the real Langfuse network.
- `LangfuseTracer.event` and `.record`: catch payload shape, redaction, cost fields. Use a fake sink. Miss SDK version drift.
- `redact(value)`: catches key-name and token-pattern leaks.
- `cost_usd(tokens, prices)`: catches price maths and the unset-price case.
- `run_pipeline(...)` with a `Tracer`: catches one event per step plus one job summary, also on failure.
- `docker compose config`: catches compose syntax errors. Misses image pulls and runtime.

## Acceptance criteria
- Given no Langfuse keys in the environment, when the app builds a tracer, then it gets a no-op tracer and the job runs unchanged.
- Given both keys, when a tracer is built, then the SDK is imported lazily and a `LangfuseTracer` is returned. Given the `tracing` extra is missing, then a clear error names the extra.
- Given an event with a key such as `api_key` or a value that looks like a secret, when it is sent, then the value is replaced by `[REDACTED]`.
- Given prices in config and a token count, when cost is computed, then cost equals tokens × price per million tokens. Given no prices, then cost is `None` and no cost is invented.
- Given a pipeline job, when it ends, then the tracer holds one `step` event per executed step (name, status, attempts, latency_ms, error) and one `job` summary (status, latency_ms, failed step).
- Given a step that fails after all attempts, when the job ends, then the `step` event has status `failed` with the error text and the `job` event has status `failed`.
- Given an agent run, when it ends, then `record(AgentTrace)` sends steps, tool calls (name, ok, latency, error code), tokens, latency and outcome to the sink. Tool args are redacted.
- Given a tracer that raises, when a job runs, then the job still finishes (tracing never breaks a job).
- Given the repo, when `docker compose config` runs, then it exits 0 and lists `api`, `worker`, `redis`; `langfuse` appears only with its profile.
- Given the README, when read, then every number comes from a file in `docs/eval-reports/` or is marked "not measured yet".

## Tasks (one task = one session)
Mode: AI for all tasks.
### 9.1 Langfuse tracer — AI
Tests: 1. test_build_tracer_when_keys_missing_returns_noop 2. test_build_tracer_when_keys_set_returns_langfuse 3. test_redact_when_secret_key_or_token_masks_value 4. test_event_when_sent_goes_to_sink_redacted 5. test_record_when_agent_trace_sends_tool_calls_and_tokens 6. test_tracer_when_sink_raises_does_not_propagate
Build: `adapters/tracing/{base,redact,langfuse}.py`. One class implements both Protocols (`event`, `record`). Keys from `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`. SDK imported inside the factory.
### 9.2 Cost and latency per job — AI
Tests: 1. test_cost_when_prices_set_multiplies_per_million 2. test_cost_when_prices_missing_returns_none 3. test_pipeline_when_job_done_traces_each_step_and_summary 4. test_pipeline_when_step_fails_traces_error 5. test_pipeline_when_tracer_raises_still_finishes
Build: `adapters/tracing/cost.py`; `Settings` price fields from `CLIPFORGE_PRICE_IN_PER_MTOK` and `CLIPFORGE_PRICE_OUT_PER_MTOK`; optional `tracer` in `PipelineDeps`. Plain token totals are priced at the higher of the two prices (an upper bound, labeled so).
### 9.3 Docker deploy — AI
Check: `docker compose config` exits 0. No test, no image pull.
Build: `backend/Dockerfile` (python 3.12 slim, ffmpeg, uv), compose `api`, `worker`, `redis`, profile `langfuse`, volume for `data/`, `.env.example` entries.
### 9.4 README and demo script — AI
Check: every number traced to a report or marked "not measured yet"; no "better than X" claim.
Build: `README.md`, `docs/DEMO.md`.

## Interfaces
- `class NoopTracer` and `class LangfuseTracer` with `event(name, attrs)` and `record(trace)`.
- `build_tracer(env: Mapping[str, str], prices: Prices | None = None, sink_factory=...) -> LangfuseTracer | NoopTracer`
- `redact(value: object) -> object`
- `cost_usd(tokens: int, prices: Prices | None) -> float | None`
- `PipelineDeps.tracer: Tracer | None = None`

## Security notes
- Keys come from env only. They never appear in logs, traces or the repo.
- Redaction runs before the sink. Transcript text is not sent as trace input; only counts and timings.
- Compose binds ports to `127.0.0.1`. Langfuse is opt-in by profile.

## Eval impact
None. Tracing records latency and cost of real runs; no value is reported until a real run exists.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] `docker compose config` exits 0 · [ ] README numbers checked · [ ] tracker updated (by user)
