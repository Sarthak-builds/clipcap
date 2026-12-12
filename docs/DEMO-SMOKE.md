# Demo smoke test (manual)

Status: **not run**. These steps are a checklist. Nobody has run them end to end yet. Unit and HTTP tests use fakes only.

## Needs
- Python 3.12 with `uv`, Node 20+, FFmpeg + ffprobe on `PATH`, Redis (`docker compose up redis`).
- A short mp4 or mov you own (no real media in the repo).
- An LLM key (`ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` / `GOOGLE_API_KEY`) and `CLIPFORGE_LLM_MODEL_AGENT` only for the chat panel. Without a key `POST /chat` gives 501 and the panel shows that error.

## Steps
1. API setup, in `backend/`:
   `uv sync --extra api --extra llm --extra mcp --extra agent --extra tracing`
2. Env vars (names: `app/config.py`, `app/api/wiring.py`). Set at least:
   - `CLIPFORGE_REDIS_URL` if Redis is not on the default address
   - `CLIPFORGE_DATA_DIR` to a scratch folder
   - Optional, for chat and cleanup: one of `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`; `CLIPFORGE_LLM_PROVIDER=gemini|anthropic` (optional switch); `CLIPFORGE_LLM_MODEL_AGENT` (chat), `CLIPFORGE_LLM_MODEL_CLEANUP` (cleanup), `CLIPFORGE_LLM_MODEL_CLIPS` (clip eval). Gemini example id: `gemini-2.5-flash-lite` (check the current model list).
3. Start the API: `uv run uvicorn app.main:app --port 8000`
4. Start the worker (second terminal, same env): `uv run rq worker`
5. Frontend, in `frontend/`: `npm ci`, then `NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev`
6. Open http://localhost:3000. Upload the clip.
7. Wait for status `done`. The editor opens.
8. Check:
   - The video plays and you can seek (Range).
   - Edit a word. Revision rises. Press Undo. The text returns. Merge two lines, then Undo.
   - Switch a line to `alternate`. The overlay changes position and colours.
   - Send a chat message. A proposed change shows before/after. Approve saves it. Reject keeps the captions.
   - Download SRT and VTT.
9. Report what failed in the PR or tracker. Do not mark this file as run until you did it.

## Without worker and Redis
`create_app` also accepts an inline queue (see `backend/tests/api/test_routes.py`). Use it for a fake pipeline in tests only.
