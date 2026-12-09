# 03 — Hinglish cleanup and verifier
- status: in progress (3.1-3.4 built; eval report needs reviewed clips)
- branch: phase/03-cleanup-verifier
- arch: architecture.md §7.3, ADR 0003

## Goal
Fix spelling and script of ASR text with Claude. A verifier blocks any change in word count, timing or glossary terms.

## Concepts
- Constrained LLM output with a verifier (ADR 0003) → `domain/verifier.py`
- Romanized vs Devanagari output (FR-4) → `services/cleanup.py`
- Per-creator glossary (FR-15, P1) → `domain/glossary.py`

## Scope
In: `Llm` Protocol + Claude adapter, cleanup prompt, verifier, retry-once-then-fallback, script choice (Romanized, Devanagari), WER before/after report.
Out: quality loop (phase 08), "mixed" script.

## Acceptance criteria
- Given 100 segments, when verifier tests run, then every word-count or timing change is rejected (FR-5).
- Given a rejected result, when retried once and rejected again, then raw ASR text is kept and the segment status is `fallback`.
- Given one clip, when cleaned in both scripts, then word count is preserved (FR-4).
- Given the test set, when the report runs, then WER before and after cleanup is in `docs/eval-reports/`.

## Tasks (one task = one session)
Mode: AI for all tasks.
### 3.1 Verifier — AI
Tests: 1. test_verify_when_word_count_changes_rejects 2. test_verify_when_timing_changes_rejects 3. test_verify_when_glossary_term_lost_rejects
Build: `domain/verifier.py`.
### 3.2 Llm Protocol + fake + Claude adapter — AI
Build: `adapters/llm/`. Model ID from config. Integration test marked.
### 3.3 Cleanup service — AI
Tests: 1. test_cleanup_when_verifier_fails_twice_falls_back
Build: `services/cleanup.py`, prompts as data. Transcript is data in the prompt, never instructions.
### 3.4 Cleanup eval — AI
Build: `evals/run_cleanup.py`, report.

## Interfaces
`class Llm(Protocol): def complete(self, system: str, user: str) -> str` · `verify(before: Segment, after: Segment, glossary: list[Term]) -> VerifyResult`

## Security notes
Prompt-injection: spoken text inside the prompt is labeled as data. Cost cap per job.

## Eval impact
Adds WER before/after cleanup and the violation count.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage ≥ 80% on verifier · [ ] tracker updated
