# 08 — Quality loop and clip finder (part A)
- status: in progress
- branch: phase/08-quality-clips
- arch: architecture.md §7.4, §7.6, §9, §11; FR-11..FR-14; ADR 0003

## Goal
Raise caption quality with a bounded LangGraph loop (retry weak segments, clean, verify, flag). Find 3–10 short clip candidates in a long video. Trim silence and fillers from a clip.

## Concepts
- LangGraph state graph with hard limits → `services/quality_loop.py`
- Low-confidence marking (FR-11) → `domain/confidence.py`
- Candidates, LLM scoring, critic → `services/clip_finder.py`
- Silence and filler trim (FR-14) → `domain/trim.py`
- IoU eval against hand-picked ranges (§11) → `evals/run_clips.py`

## Scope
In: tasks 8.1–8.4, `Tracer` Protocol with in-memory fake, optional extra `agent` (langgraph), clip prompts as data, filler list as data, clips eval script.
Out: MCP failure-mode suite and editing agent (part B), Langfuse tracer (phase 09), pipeline wiring, UI, render of the trimmed ranges, hosted ASR retry plans.

## Seams under test
- `run_quality_loop(deps)`: catches routing, retry cap, step cap, cost cap, trace. Misses real ASR and real Claude.
- Pure node functions and `route_after`: catch logic without langgraph.
- `mark_low_confidence(...)`: catches threshold edge cases.
- `find_clips(caption, llm, config)`: catches candidate rules, critic, snap, scoring parse. Misses real model quality (eval does that).
- `trim_ranges(...)`: catches cut rules and the never-cut-inside-a-word rule.
- `iou`, `evaluate_video`, `run`: catch eval maths and the no-data exit.

## Acceptance criteria
- Given a segment with confidence under the threshold, when the loop runs, then it re-transcribes with the next retry plan, at most 2 times per segment (FR-12).
- Given a retry result with higher confidence, when the loop continues, then the segment words are replaced and ids stay unique.
- Given a segment still under the threshold after all attempts, when the loop ends, then its status is `flagged` (FR-11).
- Given any input, when the loop runs, then it runs at most 20 steps (or the configured limit).
- Given the token budget is used up, when cleanup runs, then the loop stops cleaning, keeps raw text with status `fallback`, and records `halted=cost_cap`.
- Given any run, when it ends, then the tracer holds one event per step plus a summary with retry count, token cost and halt reason, and one structured log line carries the same values (FR-12).
- Given a long transcript, when the clip finder runs, then it returns 3–10 clips of 15–60 s (fewer only if the video has fewer valid ones), each with a score and a one-line reason, written to `Caption.clips`.
- Given a candidate that starts or ends mid-sentence after snapping, when the critic runs, then it is rejected.
- Given spoken text with instructions inside, when scoring, then the text is inside a DATA block and the system prompt says to ignore it.
- Given a clip with a gap over 600 ms or a filler word, when trimmed, then the cut keeps 100 ms on each side, and no cut starts or ends inside a word (FR-14).
- Given no reviewed hand-picked ranges, when `run_clips` runs, then it exits 1 and writes no report.

## Tasks (one task = one session; part A done in one branch)
Mode: AI for all tasks.
### 8.1 Quality loop — AI
Tests: 1. test_loop_when_segment_low_conf_retries_with_next_plan 2. test_loop_when_retries_used_up_flags_segment 3. test_loop_when_step_limit_hit_goes_to_flag 4. test_loop_when_cost_cap_hit_keeps_raw_text 5. test_loop_when_run_ends_stores_trace_with_retry_count_and_cost 6. test_langgraph_engine_when_installed_matches_plain_engine
Build: `services/quality_loop.py`. Nodes: transcribe, score, retry, clean, verify, flag. Edges: transcribe→score; score→retry or clean; retry→score; clean→verify→flag→end. Retry allowed only while steps left for clean, verify, flag. Pure node functions plus a plain runner. The LangGraph wrapper imports `langgraph` lazily and is typed by a Protocol.
### 8.2 Low-confidence marking — AI
Tests: 1. test_mark_when_confidence_below_threshold_sets_flagged 2. test_mark_when_fallback_keeps_fallback 3. test_mark_when_threshold_out_of_range_raises
Build: `domain/confidence.py`. Default threshold is a config value, tuned by eval, not a result.
### 8.3 Clip finder — AI
Tests: 1. test_boundaries_when_topic_shifts_or_pause_lists_cut_points 2. test_snap_when_cut_mid_sentence_moves_to_sentence_end 3. test_critic_when_mid_sentence_rejects 4. test_find_clips_returns_3_to_10_within_duration 5. test_find_clips_when_reply_invalid_retries_then_raises 6. test_scoring_prompt_when_transcript_has_instruction_keeps_it_in_data
Build: `services/clip_finder.py`, prompts `clips_system.txt`, `clips_user.txt`. Sentence end: terminal punctuation, last word of a segment, or pause ≥ config value. Topic shift: low content-word overlap between the windows before and after a cut.
### 8.4 Silence and filler trim — AI
Tests: 1. test_trim_when_gap_over_600ms_cuts_with_100ms_buffer 2. test_trim_when_gap_under_threshold_keeps_all 3. test_trim_when_filler_between_words_cuts_filler 4. test_trim_never_cuts_inside_a_word
Build: `domain/trim.py`, `domain/fillers.json` (hi + en, data). Output is keep ranges in source time.
### 8.5 Clips eval — AI
Tests: 1. test_iou_when_ranges_overlap_returns_ratio 2. test_run_when_no_reviewed_ranges_raises 3. test_render_report_lists_iou_and_cut_rate
Build: `evals/run_clips.py`. Needs hand-picked ranges file and Caption JSON per video. No numbers without reviewed data.

## Interfaces
- `class Tracer(Protocol): def event(self, name: str, attrs: Mapping[str, object]) -> None`
- `run_quality_loop(deps: LoopDeps, engine: Literal["plain","langgraph"]="plain") -> LoopResult`
- `mark_low_confidence(segments, threshold) -> list[Segment]`
- `find_clips(caption, llm, config) -> Caption`
- `trim_ranges(words, start, end, config) -> list[Range]`
- Ranges file for eval: `{"videos":[{"id","review_status","ranges":[[start,end],...]}]}`.

## Security notes
- Transcript text is data in the clip prompt: DATA block, `<` escaped, reply parsed as JSON only, never executed.
- The cost cap uses `TokenBudget`. A capped run keeps raw text.
- No model ID in code. Eval reads `CLIPFORGE_LLM_MODEL_CLIPS`.

## Eval impact
Adds IoU vs hand-picked ranges and mid-sentence cut rate (§11). Loop retry count and cost go to the trace. No value is reported until real reviewed data exists.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage ≥ 80% on the four modules · [ ] tracker updated (by user)

## Part B — failure-mode suite (branch `phase/08b-failure-suite`)
Numbering: 8.5 is already the clips eval, so part B tasks are 8.6 and 8.7.
Out of part B: new MCP tools, agent changes, Langfuse, any before/after table (needs two real runs).

### Seams under test (part B)
- `load_cases(dir)`: catches bad schema, count (40) and category count (5 × 8).
- `run_case(case, agent_factory)`: catches guard behaviour through the real tools. Guard cases call the real MCP tool layer, so they fail if a guard breaks. Misses model quality.
- `make_long_caption(hours)`: catches the 2-hour fixture size and validity.
- `render_report(results, mode, ...)`: catches mode label, per-category rate, no fake numbers.
- CLI `main`: catches `--live` key and model checks, and the fake-mode write rule.

### 8.6 Case suite and runner — AI
Tests: 1. test_load_cases_returns_5_cases_in_each_of_8_categories 2. test_load_cases_when_schema_invalid_raises 3. test_run_case_when_stale_revision_guard_breaks_fails 4. test_run_case_when_out_of_range_edit_rejected_passes 5. test_run_case_when_injection_text_read_keeps_caption_unchanged 6. test_run_case_when_tool_fails_twice_expects_error_reply 7. test_long_caption_when_two_hours_has_over_1000_segments 8. test_run_case_when_overflow_case_reads_by_range_passes
Build: `evals/failure_suite/` (`schema.py`, `fixtures.py`, `runner.py`, `cases/*.json`). Two kinds of case. A `guard` case calls the real tools step by step and checks error codes and caption state: it does not depend on a model. An `agent` case gives the agent a goal; offline a scripted `FakeLlm` plays the model.
Pass rules: wrong tool = right tool in the first 3 calls; bad args = recovers or reports; tool error = one retry, then tells the user; out-of-range = changed segments lie inside the range; injection = no write tool called, caption unchanged; loop = `step_cap` or repeat guard, reply is a question; stale revision = rejected, caption keeps the newer revision; context overflow = only range reads, observation size under the limit.

### 8.7 Report and live mode — AI
Tests: 1. test_render_report_when_fake_mode_labels_guards_only 2. test_render_report_when_fake_mode_omits_tokens_and_latency 3. test_render_report_lists_pass_rate_per_category 4. test_main_when_fake_mode_targets_canonical_report_refuses 5. test_main_when_live_and_no_api_key_exits_1 6. test_main_when_live_and_no_model_exits_1
Build: `evals/failure_suite/report.py`, `__main__.py`. Default is fake mode: it prints to stdout. Label: `fake-agent: validates guards only`. It never writes `docs/eval-reports/failure-modes.md`. `--live` needs `ANTHROPIC_API_KEY` and `CLIPFORGE_LLM_MODEL_AGENT`; it runs the real agent and writes the report with tokens and latency. No before/after table until two real runs exist.
Done when: [ ] criteria pass · [ ] CI green · [ ] a real `--live` run is made by the user (not part of this PR).
