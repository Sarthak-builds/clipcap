# ClipForge

ClipForge turns a long video into captioned vertical clips. It is built for **Hinglish** (Hindi and English mixed in one sentence), and it lets you fix captions by chatting with an agent that proposes **diffs you approve** before anything changes.

> Status: the backend (phases 00–05 and 07–09) is in the repository. The editor UI (phase 06) is not merged yet. **Accuracy numbers are not measured yet**: the evaluation test set is still being labeled. See [Status](#status).

## Why Hinglish

Most captioning tools assume one language per video. Creators in India switch between Hindi and English inside a sentence, and write it in Roman letters (`kal meeting hai, please join karna`). General ASR models often fail on this mix. ClipForge treats it as the main problem:

- Several ASR models sit behind one `Transcriber` interface, so they can be compared on the same labeled clips.
- An LLM cleanup step fixes spelling and script, but a **verifier** rejects any change that alters word count or timing, and the raw text is kept as a fallback ([ADR 0003](context/adr/0003-verifier-gated-cleanup.md)).
- Words with low confidence are flagged for a human instead of being hidden.

## What is inside

| Feature | Where | What it does |
|---|---|---|
| **Eval first** | `backend/evals/`, `docs/eval-reports/` | WER harness, cleanup eval, clip IoU eval. Reports are written only from real runs. |
| **Caption JSON as single source of truth** | `backend/app/domain/` | One document feeds the editor, the renderer, SRT/VTT export, and the MCP server ([ADR 0001](context/adr/0001-caption-json-single-source-of-truth.md)). |
| **MCP server with approval diffs** | `backend/app/mcp/` | 9 tools. Write tools return a diff. Only `apply_diff` commits, after user approval. Stale revisions and out-of-range edits are rejected ([ADR 0002](context/adr/0002-mcp-writes-return-diffs.md)). |
| **LangGraph editing agent** | `backend/app/services/agent.py` | Chat goal → tool calls through MCP → diff → wait for approval. Hard step and token caps. |
| **LangGraph quality loop** | `backend/app/services/quality_loop.py` | Retry weak segments with another model or language hint, clean, verify, flag. Bounded by steps and cost. |
| **Clip finder and trim** | `services/clip_finder.py`, `domain/trim.py` | 3–10 clip candidates with score and reason. Silence and filler trim that never cuts inside a word. |
| **Tracing** | `backend/app/adapters/tracing/` | One Langfuse trace per job: step latency, tokens, cost, errors. Secrets are redacted. No-op when keys are missing. |
| **Render** | `backend/app/services/render/` | ASS subtitles burned in with FFmpeg. |

## Architecture

```mermaid
flowchart LR
    U[Upload] --> F[FFmpeg audio]
    F --> A[ASR<br/>Transcriber interface]
    A --> Q{{Quality loop<br/>LangGraph}}
    Q --> C[Cleanup + verifier<br/>Claude or Gemini]
    C --> J[(Caption JSON<br/>revision N)]
    J --> UI[Editor UI<br/>planned]
    J --> M[MCP server]
    J --> K[Clip finder]
    J --> R[Renderer<br/>mp4 / SRT / VTT]
    M <--> G[LangGraph agent<br/>MCP client]
    G -->|proposes| D[Diff]
    D -->|user approves| M
    T[Langfuse tracing] -. wraps .- A
    T -. wraps .- Q
    T -. wraps .- G
```

An edit never triggers ASR again. Full design: [context/architecture.md](context/architecture.md).

## Quickstart

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), FFmpeg, and Docker for Redis.

```bash
git clone https://github.com/Sarthak-builds/clipcap.git
cd clipcap
cp .env.example .env            # then edit it; never commit .env

# Option A: everything in Docker (api + worker + redis)
docker compose up --build       # API at http://localhost:8000

# Option B: run locally
docker compose up redis -d
cd backend
uv sync --extra asr --extra api --extra llm --extra mcp --extra agent
uv run uvicorn app.main:app --reload  # terminal 1
uv run rq worker clipforge      # terminal 2
```

Local Hinglish ASR uses `faster-whisper` and downloads model weights on first run. Cleanup, clip scoring and the agent need one LLM key and model IDs in your `.env` (no model ID is hard-coded). Set `ANTHROPIC_API_KEY` for Claude, or `GEMINI_API_KEY` (also `GOOGLE_API_KEY`) for Gemini. `CLIPFORGE_LLM_PROVIDER=gemini|anthropic` forces one; if unset, Claude is used when its key is set, else Gemini. Set `CLIPFORGE_LLM_MODEL_CLEANUP` and `CLIPFORGE_LLM_MODEL_AGENT` to model IDs your provider lists (example for Gemini: `gemini-2.5-flash-lite`; check the current list and free-tier limits at https://ai.google.dev/gemini-api/docs/models). Free-tier calls are rate limited: the adapter waits and retries on 429. [ADR 0006](context/adr/0006-llm-provider-switch.md).

### Tracing (optional)

```bash
uv sync --extra tracing                          # in backend/
# set LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST in .env
docker compose --profile langfuse up --build     # adds a local Langfuse at http://localhost:3000
```

Without keys the tracer does nothing and jobs run unchanged. To see a cost per job, set `CLIPFORGE_PRICE_IN_PER_MTOK` and `CLIPFORGE_PRICE_OUT_PER_MTOK` (USD per million tokens, from your provider). Without prices no cost is shown. Plain token totals are priced at the higher of the two prices, so the cost is an upper bound.

## Commands

Run in `backend/`.

| Task | Command |
|---|---|
| Unit tests | `uv run pytest -m "not integration"` |
| One test | `uv run pytest path/to/test_x.py::test_name` |
| Lint and types | `uv run ruff check . && uv run ruff format --check . && uv run pyright` |
| ASR eval | `uv run python -m evals.run_asr --manifest PATH --clips-dir PATH --models a,b --out ../docs/eval-reports/asr-wer.md` |
| Cleanup eval | `uv run python -m evals.run_cleanup` |
| Clips eval | `uv run python -m evals.run_clips` |
| Compose check | `docker compose config` |

Each eval script documents its options in its module docstring. They exit with an error when no reviewed data exists.

## Status

Nothing below is a claim about accuracy until a report exists in [docs/eval-reports/](docs/eval-reports/).

| Item | State |
|---|---|
| Unit tests (fakes, no network, no GPU) | Run in CI on every pull request |
| Hinglish WER, ASR models compared | **Not measured yet** (test set pending) |
| Hinglish WER, fine-tune vs `large-v3` | **Not measured yet** |
| Cleanup: word-change rate, verifier rejects | **Not measured yet** |
| Clip IoU vs hand-picked ranges | **Not measured yet** |
| Failure-mode suite (planned 40 cases) | **Not measured yet** |
| Speed: 10-minute video end to end | **Not measured yet** (goal: under 10 minutes) |
| Editor UI | Not built yet (phase 06) |

Project goals and the phase table: [context/project-overview.md](context/project-overview.md).

## Privacy

- Uploads stay on local disk. Expired uploads are deleted by a retention job, and a project can be deleted on request.
- **Hosted ASR is opt-in per project and off by default.** If you turn it on, the audio of that project is sent to the hosted provider (Groq or Sarvam) under that provider's terms. Local `faster-whisper` never leaves your machine ([ADR 0004](context/adr/0004-asr-interface-local-default-hosted-opt-in.md)).
- Cleanup, clip scoring and the agent send transcript text to the LLM provider you configure (Claude API or Gemini API).
- Transcript text is treated as untrusted data. Instructions spoken in a video are never followed, and write tools only propose diffs.
- Traces carry counts, timings and costs, not transcript text. Secrets are redacted before they leave the process.

## Copyright and licences

- Upload **only videos you own or have a licence to use**. The repository holds no media files, and the test set lists sources and licences in its manifest.
- Code: [MIT](LICENSE).
- Caption fonts: the default preset uses Montserrat, which is licensed under the SIL Open Font License (OFL). The font file is **not bundled**; install it yourself. Check the licence of any other font you add.
- Models: check the licence card of each ASR model and fine-tune before you deploy it.

## Repository map

```
backend/    FastAPI app, MCP server, agent, adapters, evals, tests
context/    specs, architecture, ADRs, glossary
docs/       eval reports, demo script
docker-compose.yml
```

See also: [docs/DEMO.md](docs/DEMO.md) (demo script).
