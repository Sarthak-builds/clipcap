# Progress tracker

## Now
phase: all code phases merged (00-09). Data-dependent work is blocked on the user.
spec: context/feature-specs/00-setup-test-set.md (tasks 0.5, 0.6 open)
task: none open in code. Waiting for user inputs (clips, FFmpeg, keys).
branch: main
status: PRs #1-#41 merged (PR #40 is a stale duplicate, open). Evals and clips on hold by user decision (2026-12-10). App ran end to end on a real clip (local Hinglish ASR on GPU, Gemini cleanup). Architecture clean-up in progress: candidate 1 done.

## Next 3
0. Architecture review (2026-12-12), in order: (2) backend by feature slices + fix the tracing-to-agent dependency, (3) one edit rule set (drop frontend `localApply` logic), (5) frontend by feature. Needs user go-ahead per step. Report: temp file, not in repo.
1. User supplies 20–30 own or licensed clips; reference drafts + user corrections (0.5).
2. Run `evals.run_asr` on real clips: first WER table; choose default model (spec 01).
3. Run `evals.failure_suite --live` twice (before/after fixes) with an Anthropic key; run cleanup and clip evals.

## Blockers
- Clips and corrected references: only the user can supply them (no metric exists without them).
- FFmpeg is installed (winget, Gyan 9.1). The real-FFmpeg integration tests and the frame SSIM test have not been run yet.
- Docker Desktop is slow to start on this machine (WSL engine). Redis runs as container `clipcap-redis`; start it with `docker start clipcap-redis`.
- LLM: Gemini works (live test passed 2026-12-10 with `gemini-3.5-flash-lite`). `gemini-2.5-*` is retired for new accounts (404). Set `GEMINI_API_KEY` and `CLIPCAP_LLM_MODEL_CLEANUP` / `CLIPCAP_LLM_MODEL_AGENT` in `backend/.env`.
- Keys not set: Anthropic (optional), Groq, Sarvam, Langfuse.
- `.env.example` lacks Langfuse and price entries and still uses old names (deny rule blocks edits to `.env.*`). User renames keys to `CLIPCAP_*`. Gemini key must be rotated.

## Open to-dos
- Light-mode landing page: user reports the graph looks weak and the section below the hero leaves too much empty space. Not found in code by name: ask which frame.
- Env still read outside `config.py`: Langfuse keys (`adapters/tracing`), eval license/cost (`evals/registry.py`).
- PR #40 (old Gemini provider branch) is a stale duplicate with old `CLIPFORGE_*` names: close it.
- Eval scripts and failure suite `--live` still build `ClaudeLlm` directly.
- `docs/DEMO-SMOKE.md` is an unrun checklist: run API + frontend together once, then fix what breaks.
- Old projects keep one style, so their preset select stays disabled.
- Default script: Romanized for now. User decides later.
- FR-4b "mixed" script: P1.
- Sarvam STT price conflict between pages: check live page before use.
- Hinglish model licence: marked TO VERIFY. Check the model card.
- 32 Hinglish variants in `docs/eval-reports/variants.json`: review by a Hindi speaker.
- SSIM floor in the frame golden test is a placeholder: set after first real measurement.
- Competitor check (0.6): user runs OpusClip, Submagic, CapCut on the same clips.
- FFmpeg integration test fails (not skips) without FFmpeg: hook blocks `pytest.skip`.
- Retention job is a function only: nothing schedules it.
- Rate limit is in memory (one API process).

## Phase status
| Phase | Status |
|---|---|
| 00 setup + test set | code done (0.1–0.4); 0.5, 0.6 need user |
| 01 ASR harness | code done (1.1–1.6); no WER numbers yet |
| 02 caption JSON | done |
| 03 cleanup + verifier | code done; eval report needs real clips |
| 04 ASS render | code done; never run on real FFmpeg |
| 05 API + queue | done (+05b glue: render, agent factory, persistent diffs) |
| 06 editor UI | done; matches real API (06b). Never run in a browser with a live API |
| 07 MCP + agent | code done; chat needs `ANTHROPIC_API_KEY` |
| 08 quality loop + failure suite | code done; 40-case suite passes offline (guards only); live run open |
| 09 tracing + deploy + README | code done; images never built |

## Session log (newest first)
- 2026-12-13: Architecture review done (6 candidates). Candidate 1 merged (PR #41): `Settings.llm` and `Settings.asr` are the one source for LLM and ASR config; adapters take typed config. Code review: keys excluded from dumps. Ran the full stack once, then stopped it on request.
- 2026-12-12: Added repeat-word guard (`collapse_repeats`). Compared `hi` vs `en` on one clip: `en` kept lines `hi` dropped, mapping unchanged.
- 2026-12-12: PRs #19-#37 merged (Gemini retry, CORS, redesign, GPU ASR, Hinglish model, segment split). Real clip: 33 Roman rows, job about 3 min. Open: repeat-word guard, `hi` vs `en` test, user must rename `.env` keys to `CLIPCAP_*` and rotate the Gemini key. See `docs/asr-setup.md`.
- 2026-12-10: Gemini provider merged (PR #20), live smoke passed. User put evals and the 20-30 clips on hold. `evals.failure_suite --live` still checks only ANTHROPIC_API_KEY.
- 2026-12-09: Merged PRs #1–#18 (06b: video, diff, undo routes; API run command fixed to uvicorn). Earlier: PRs #1–#15 (phases 00–09 via parallel agents, TDD). Resolved merge conflicts in pyproject, uv.lock, ci, design and worker. Added ADR 0005.
- 2026-12-08: Grilled spec with user (4 rounds). Built context files, hooks, vendored skills.
