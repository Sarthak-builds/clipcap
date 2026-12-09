# Progress tracker

## Now
phase: 00 — setup, test set, labeling guide
spec: context/feature-specs/00-setup-test-set.md
task: not started (setup PR open for review first)
branch: chore/context-setup
status: context setup done; waiting for merge

## Next 3
1. 00.1 Toolchain: install FFmpeg, pin Python 3.12, scaffold `backend/` with `uv`.
2. 00.2 Labeling guide.
3. 00.3 Test-set manifest + clip collection (user supplies clips).

## Blockers
- User must supply 20–30 own or licensed clips (phase 00).

## Open to-dos
- Default script: Romanized for now. User decides later.
- FR-4b "mixed" script: P1.
- Sarvam STT price conflict between pages: check live page before use.

## Phase status
| Phase | Status |
|---|---|
| 00 setup + test set | not started |
| 01 ASR harness | not started |
| 02 caption JSON | not started |
| 03 cleanup + verifier | not started |
| 04 ASS render | not started |
| 05 API + queue | not started |
| 06 editor UI | not started |
| 07 MCP + agent | not started |
| 08 quality loop + failure suite | not started |
| 09 tracing + deploy + README | not started |

## Session log (newest first)
- 2026-12-08: Grilled spec with user (4 rounds). Built context files, hooks, vendored skills.
