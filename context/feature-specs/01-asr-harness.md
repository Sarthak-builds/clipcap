# 01 — Audio extraction and ASR harness
- status: in progress (1.1–1.5 built on phase/01-adapters; 1.6 built on phase/01-harness, real WER run pending reviewed clips)
- branch: phase/01-asr-harness
- arch: architecture.md §3, §7.1, §7.2, §11

## Goal
Extract audio and run 3–4 ASR candidates behind one interface. Produce the WER table and pick the default model.

## Concepts
- Whisper forced language vs auto-detect (architecture §7.2) → `adapters/transcriber/`
- Word timestamps and confidence → `domain/transcript.py`
- Int8 quantization on a 4 GB GPU → `adapters/transcriber/faster_whisper.py`

## Scope
In: FFmpeg audio extraction, `Transcriber` Protocol, adapters (faster-whisper, one Hinglish fine-tune, Groq, Sarvam), harness CLI, WER report, license check per model card.
Out: cleanup, segmentation, API.

## Acceptance criteria
- Given an mp4, when extracted, then a 16 kHz mono WAV exists and duration matches within 0.1 s (FR-2).
- Given any adapter, when it transcribes, then every word has start < end in monotonic order (FR-3).
- Given the test set, when the harness runs, then `docs/eval-reports/asr-wer.md` has WER per model and language, cost and latency.
- Given the table, when read, then the default model is named with a reason and its license.

## Tasks (one task = one session)
Mode: AI for all tasks.
### 1.1 Audio extraction — AI
Tests: 1. test_extract_when_mp4_gives_16k_mono 2. test_extract_when_duration_over_limit_chunks_at_silence
Build: `adapters/media.py`, `MediaTool` Protocol.
### 1.2 Transcriber Protocol + domain models — AI
Tests: 1. test_words_when_not_monotonic_rejected
Build: `domain/transcript.py`, `adapters/transcriber/base.py`, fake transcriber.
### 1.3 faster-whisper adapter — AI
Build: adapter, int8, language forced. Integration test marked.
### 1.4 Hinglish fine-tune adapter — AI
Build: pick one by model-card license; record license in the report.
### 1.5 Groq + Sarvam adapters — AI
Build: opt-in via env keys; verify limits against live docs first.
### 1.6 Harness + WER report — AI (status: built; no WER numbers until clips are reviewed)
Tests: 1. test_report_when_two_models_sorted_by_wer
Build: `evals/run_asr.py`, report writer.

## Interfaces
`class Transcriber(Protocol): def transcribe(self, wav: Path, language: Lang) -> Transcript`

## Security notes
Hosted adapters send audio out: opt-in only, own clips only (ADR 0004). Keys from env, never logged.

## Eval impact
Produces the baseline WER. Resets the timing goals (overview).

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage gate · [ ] tracker updated · [ ] default model ADR if hard to reverse
