# 05b — Integration glue
- status: done (pending PR merge)
- branch: phase/05b-integration
- arch: architecture.md §5, §7.7; ADR 0001, ADR 0002, ADR 0004
- mode: AI (AI writes tests + code)

## Goal
Close the gaps left open by phases 03–08: render over HTTP, a real editing agent behind `/chat`, optional cleanup and quality loop in the pipeline, per-project hosted ASR opt-in, and diffs that survive a restart.

## Concepts
- Style holds all look values (ADR 0001): `shadow`, `outline_width` → `domain/caption.py`, `render/presets.py`
- RenderService behind a Protocol, run by the JobQueue → `services/render/service.py`
- Agent factory built from env → `api/wiring.py`
- Pipeline steps switched by config flags → `services/pipeline.py`, `services/quality_step.py`
- ASR selection with opt-in check → `adapters/transcriber/factory.py`
- Persistent DiffStore + ApprovalGate on SQLite → `store/sqlite.py`, `store/sqlite_gate.py`

## Scope
In: the five items above; settings `fonts_dir`, `cleanup_enabled`, `quality_loop_enabled`, `agent_token_cap`, `cleanup_token_cap`.
Out: real FFmpeg runs (integration only), frontend, Langfuse (09), new presets, clip export, auth.

## Seams under test
- `to_ass(...)` + golden files: catches style fields reaching ASS; misses libass output.
- HTTP (TestClient + `InlineQueue` + fake RenderService/Burner): catches routes, signed links, 409/403; misses real FFmpeg.
- `AssRenderService.render(...)` with a fake burner: catches ASS write, command inputs, output path.
- `build_agent_deps(env, ...)`: catches 501 vs wired; the Claude client is a fake.
- `run_pipeline(...)` with fakes: catches flag-driven steps and opt-in failure.
- `build_transcriber(env, hosted_opt_in)`: catches the ADR 0004 gate.
- Store contract (memory and SQLite): catches diff and approval persistence.

## Acceptance criteria
- Given a Caption JSON without `shadow` or `outline_width`, when loaded, then defaults apply (shadow 0, outline 4) and existing golden ASS files stay valid.
- Given the default and alternate presets, when rendered, then the ASS output equals the golden files (values now come from `Style`).
- Given a project with captions, when `POST /render`, then 202 and the render job runs through the JobQueue.
- Given a project without captions, when `POST /render`, then 409.
- Given a finished render, when `GET /export?format=mp4` has a valid signature, then the file is returned; a bad signature gives 403; an unfinished render gives 409.
- Given a failed render, when the project is read, then `render_status` is `failed` and the error is stored.
- Given `ANTHROPIC_API_KEY` is not set, when `POST /chat`, then 501 with a clear message.
- Given `ANTHROPIC_API_KEY` and `CLIPFORGE_LLM_MODEL_AGENT` are set, when the app is built, then `/chat` runs the LangGraph agent with the Claude adapter and the token cap from settings.
- Given `ANTHROPIC_API_KEY` is set and the model id is missing, when the app is built, then a config error names the missing variable.
- Given `cleanup_enabled` is off (default), when the pipeline runs, then no LLM call happens.
- Given `cleanup_enabled` is on, when the pipeline runs, then the verifier-gated cleanup text is in the Caption.
- Given `quality_loop_enabled` is on, when the pipeline runs, then the quality loop builds the Caption and the ASR step is not paid twice.
- Given a hosted ASR adapter and a project without opt-in, when the job starts, then it fails at once with no retry and no audio leaves the machine.
- Given a hosted ASR adapter and a project with opt-in, when selected, then the adapter has `opted_in=True`.
- Given a diff and an Approval saved in SQLite, when the store is reopened, then both are still there.
- Given a deleted project, when diffs exist, then its diffs and Approvals are gone.

## Tasks (one task = one session)
Mode: AI for all tasks. (This branch does them in one pass by request.)
### 5b.1 Style fields
Tests: test_style_defaults_apply_when_fields_missing · test_ass_matches_golden_when_presets_hold_finish_fields.
### 5b.2 Render service + routes
Tests: test_render_writes_ass_and_burns_when_caption_exists · test_render_returns_202_and_runs_job_when_caption_ready · test_render_returns_409_when_no_caption · test_export_mp4_returns_file_when_signature_valid · test_export_mp4_returns_403_when_signature_bad · test_export_mp4_returns_409_when_render_not_done · test_render_status_failed_when_burner_raises.
### 5b.3 Agent factory
Tests: test_agent_is_none_when_api_key_missing · test_agent_wired_when_key_and_model_set · test_agent_config_error_when_model_missing · test_chat_returns_501_when_agent_not_configured.
### 5b.4 Pipeline + ASR opt-in
Tests: test_pipeline_skips_llm_when_cleanup_flag_off · test_pipeline_cleans_text_when_cleanup_flag_on · test_pipeline_uses_quality_loop_when_flag_on · test_pipeline_fails_without_retry_when_hosted_not_opted_in · test_factory_rejects_hosted_when_not_opted_in · test_factory_builds_hosted_when_opted_in.
### 5b.5 Persistent diffs
Tests: test_diff_survives_reopen_when_saved · test_approval_survives_reopen_when_saved · test_diffs_deleted_when_project_deleted (memory and SQLite contract).
