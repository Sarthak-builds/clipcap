# ClipForge — Project overview

## Summary
ClipForge turns a long video into captioned vertical clips. Edge: Hinglish accuracy, and chat-based caption editing through an MCP server. Every change shows as an approvable diff.

## Problem
Indian creators post Hinglish video. General captioning tools often mis-transcribe code-switched speech and make captions hard to fix. Vendor claims conflict (OpusClip help says Hindi is unsupported). Verify on our own clips before any claim (spec 00).

## Target user
- Solo creators and small teams cutting reels or shorts from long talks, podcasts and lectures.
- Editors who fix captions fast and keep one style.

## Goals
1. Caption Hinglish, Hindi and English with lower WER than untuned Whisper large-v3.
2. Edit text, timing and style without re-running ASR.
3. Propose short vertical clips with captions applied.
4. Edit by chat through an MCP server (LangGraph agent). Every write is an approvable diff.
5. Publish eval numbers: transcription, clip quality, agent failure modes.

This is a resume project for an AI Engineer role. Eval, MCP, LangGraph and tracing are never cut.

## Success criteria
Targets only. Fill the measured value from real runs, never before.

| Metric | Target | Measured |
|---|---|---|
| Hinglish WER vs untuned large-v3 | ≥ 30% lower | — |
| Top-3 clips overlap with hand-picked | ≥ 70% | — |
| Failure-mode suite pass rate (40 cases) | ≥ 90% after fix cycle | — |
| 10-min video → captioned clips | < 10 min | — (goal until phase 01 benchmark) |
| 10-min video transcribed | < 5 min | — (goal until phase 01 benchmark) |

## Core user flows
1. Upload video → wait → open editor with captions → fix → export mp4 / SRT / VTT.
2. Chat: "fix the first minute" → agent proposes diff → user approves → new revision.
3. (P1) Open clip list → adjust clip → render vertical clip.

## Phases
One branch per phase: `phase/NN-name`. Eval first.

| Phase | Name | Spec |
|---|---|---|
| 00 | Setup, test set, labeling guide, competitor check | [00](feature-specs/00-setup-test-set.md) |
| 01 | Audio extraction + ASR harness (WER table) | [01](feature-specs/01-asr-harness.md) |
| 02 | Caption JSON, segmentation, SRT/VTT export | [02](feature-specs/02-caption-json.md) |
| 03 | Hinglish cleanup + verifier | [03](feature-specs/03-cleanup-verifier.md) |
| 04 | ASS render + FFmpeg burn-in, golden frame | spec when started |
| 05 | API + job queue (RQ, Redis) | spec when started |
| 06 | Editor UI (Next.js), 2 style presets | spec when started |
| 07 | MCP server, diff + approval, LangGraph agent | spec when started |
| 08 | Quality loop, failure-mode suite, clip finder | spec when started |
| 09 | Tracing, deploy, README, demo | spec when started |

## Feature index
| ID | Feature | Priority | Phase |
|---|---|---|---|
| FR-1 | Upload mp4/mov with size + duration limits | P0 | 05 |
| FR-2 | 16 kHz mono audio via FFmpeg | P0 | 01 |
| FR-3 | Word-level ASR, forced language | P0 | 01 |
| FR-4 | Script choice: Romanized, Devanagari | P0 | 03 |
| FR-4b | Script "mixed" | P1 | later |
| FR-5 | LLM cleanup with verifier + fallback | P0 | 03 |
| FR-6 | Caption line segmentation | P0 | 02 |
| FR-7 | Editor: edit, split, merge, retime, undo | P0 | 06 |
| FR-8 | Style presets (2) + golden frame | P0 | 04, 06 |
| FR-9 | Burn-in render + SRT/VTT | P0 | 02, 04 |
| FR-10 | MCP server with diff + approval | P0 | 07 |
| FR-11 | Low-confidence marking | P0 | 06 |
| FR-12 | LangGraph quality loop | P0 | 08 |
| FR-13 | Clip candidates | P1 | 08 |
| FR-14 | Silence/filler trim | P1 | 08 |
| FR-15 | Per-creator glossary | P1 | 03 |
| FR-16 | Delete on request / retention | P0 | 05 |
| — | LangGraph editing agent (MCP client) | P0 | 07 |
| — | Failure-mode suite (40 cases) + tracing | P0 | 08, 09 |

Cut order: FR-15, then FR-14, then FR-13, then extra style presets. Never cut eval, MCP approval, quality loop, agent.

## Tech (one line per layer)
- Backend: Python 3.12, FastAPI, Pydantic, SQLite.
- ASR: faster-whisper large-v3 (local), Hinglish fine-tune, Groq, Sarvam (hosted opt-in).
- LLM: Claude API. Orchestration: LangGraph. Agent tools: MCP SDK. Tracing: Langfuse.
- Media: FFmpeg + ASS. Frontend: Next.js. Queue: RQ + Redis (Docker).

## Scope
In: Hinglish, Hindi, English; Romanized and Devanagari captions; edit, render, export; MCP + agent; evals.
Out (non-goals): face-tracking reframing, translation, diarization, multi-user accounts, training an ASR model, streaming ASR, videos the user does not own.
