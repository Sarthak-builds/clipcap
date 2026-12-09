# 02 — Caption JSON, segmentation, SRT/VTT export
- status: done (pending PR merge)
- branch: phase/02-caption-json
- arch: architecture.md §4, §7.5

## Goal
Turn a Transcript into Caption JSON, split it into caption lines, and export SRT and VTT. Add revision logic.

## Concepts
- Single source of truth + revision (ADR 0001) → `domain/caption.py`
- Line breaking by chars, duration and pause (architecture §7.5) → `domain/segmentation.py`

## Scope
In: Caption JSON models and invariants, revision, edit ops (text, split, merge, retime, undo), segmentation, SRT/VTT writers.
Out: LLM cleanup, ASS render, API.

## Acceptance criteria
- Given a Transcript, when converted, then word times are monotonic and inside their segment.
- Given any edit, when applied, then `revision` rises by 1; a stale base revision is rejected.
- Given limits (42 chars, 2 lines, 6 s, 300 ms pause), when segmented, then no line exceeds them (FR-6).
- Given Caption JSON, when exported, then SRT and VTT parse in a standard parser (FR-9).

## Tasks (one task = one session)
Mode: AI for all tasks.
### 2.1 Caption JSON model + invariants — AI
Tests: 1. test_caption_when_word_outside_segment_rejected
Build: `domain/caption.py`.
### 2.2 Revision + edit ops + undo — AI
Tests: 1. test_edit_when_stale_revision_rejected 2. test_undo_when_edit_applied_restores_text
Build: `domain/edits.py`.
### 2.3 Segmentation — AI
Tests: 1. test_line_when_over_42_chars_splits 2. test_line_when_pause_over_300ms_breaks
Build: `domain/segmentation.py`.
### 2.4 SRT/VTT export — AI
Tests: 1. test_srt_when_two_lines_has_index_and_arrow
Build: `services/export.py`.

## Interfaces
`apply_edit(c: Caption, edit: Edit, base_revision: int) -> Caption` · `segment(c: Caption, limits: Limits) -> list[CaptionLine]`

## Security notes
Text is untrusted: escape when exporting to SRT/VTT and later ASS.

## Eval impact
Timing eval (hand-timed subset) can run on Caption JSON from here.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage ≥ 80% on domain · [ ] tracker updated
