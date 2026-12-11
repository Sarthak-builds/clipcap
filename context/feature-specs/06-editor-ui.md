# 06 — Editor UI
- status: implemented; contract aligned with backend (branch phase/06b-contract-align); manual run pending
- branch: phase/06-editor-ui
- arch: architecture.md §5, §6, §4; design.md; FR-7, FR-8, FR-11

## Goal
A minimal Next.js editor: upload a video, watch project status, then edit captions with a live preview. The chat box is the visible demo of the editing agent: it shows a proposed diff as before/after and waits for Approve or Reject.

## Concepts
- Generated API client from the FastAPI OpenAPI schema → `frontend/src/api/schema.gen.ts`
- Typed client interface + fake (no network in unit tests) → `frontend/src/api/client.ts`
- Pure edit helpers that build `Edit` ops (no state, no React) → `frontend/src/lib/edits.ts`
- Overlay timing: active line and active word at time `t` → `frontend/src/lib/overlay.ts`
- Diff view model: before/after text per touched segment → `frontend/src/lib/diffView.ts`
- Stale revision (409): refetch, tell the user → `frontend/src/lib/session.ts`

## Scope
In: pages upload → project status → editor; caption list with inline edit, undo, split, merge, retime, low-confidence mark (FR-11); two style presets toggle (FR-8); video + caption overlay; chat panel with diff review; loading/empty/error states; biome, `tsc`, vitest; CI job.
Out: auth, render/export buttons beyond SRT/VTT links, timeline waveform, drag-to-retime, multi-user, clip editor UI, component (DOM) tests, e2e browser tests.

## Contract (aligned with the real backend, phase 06b)
Routes the UI uses: `POST /projects`, `GET /projects/{id}`, `PATCH /projects/{id}/captions`, `POST /projects/{id}/captions/undo`, `GET /projects/{id}/video`, `POST /projects/{id}/chat`, `GET|POST /projects/{id}/diffs/{diff_id}[/approve|/reject]`. Types come from `frontend/openapi.json` (export with `backend/scripts/export_openapi.py`, then `npm run gen:api`).
- Video: `GET /projects/{id}/video` streams the stored upload with Range support. The path comes from the media store, never from the request.
- Chat: `POST /chat` `{message, range?}` → `{status, reply, diff_ids}`. The UI then calls `GET /diffs/{id}` for each id to show before/after. Nothing is saved at this step.
- Approve: `POST /diffs/{id}/approve`. The server records the Approval and applies the diff (ADR 0002). 409 = stale diff. Reject: `POST /diffs/{id}/reject`.
- Presets: new projects store `default` and `alternate` in `caption.styles`. The select is enabled when the caption has two or more styles; older projects keep one.
- Undo: `POST /captions/undo` `{base_revision}`. The server keeps a stack (20 entries) of captions before each saved edit (PATCH or approved diff) and restores the last one as a new revision. 409 = stale revision or nothing to undo. Merge can be undone.
Gap: the undo stack and the diff store are per server. The UI enables Undo only after a save in the current session.

## Seams under test
- `edits.ts` (pure): catches wrong op shape, wrong ids, invalid split/retime guards; misses the server's own validation.
- `overlay.ts` (pure): catches wrong active line/word, boundaries, size scaling; misses real video decode.
- `diffView.ts` (pure): catches wrong before/after text; misses visual layout.
- `session.ts` with the fake `ApiClient`: catches 409 handling, undo stack, approve/reject flow; misses real HTTP.
- Real HTTP client: typed by the generated schema; checked by `tsc`, not by unit tests.

## Acceptance criteria
- Given a mp4 chosen on the upload page, when submitted, then `POST /projects` is called and the page goes to `/projects/{id}`.
- Given status `queued|running`, when the status page polls, then it shows the step state; given `failed`, then it shows the error and a retry-upload link.
- Given status `done` with captions, when the page loads, then the editor opens.
- Given a word is edited inline, when saved, then `PATCH` carries `base_revision` and one `edit_word_text` op, and the list shows the returned revision.
- Given the server answers 409, when any edit is sent, then the client refetches, shows the stale banner, and keeps no optimistic change.
- Given an edit was saved, when Undo is pressed, then `POST /captions/undo` is sent with the current revision and the text returns to before (merge too).
- Given a segment with ≥ 2 words, when Split is used before word k (k ≥ 1), then a `split_segment` op is sent; the first word has no Split.
- Given the last segment, then Merge is disabled; otherwise a `merge_segments` op is sent.
- Given a retime with `start ≥ end` or a word outside its segment, when submitted, then no request is sent and a field error shows.
- Given words with `conf` below the threshold (default 0.6), when listed, then they are marked (dashed underline + chip text) (FR-11).
- Given time `t` in a segment, when the player plays, then the overlay shows that segment's text with the active word highlighted; between segments it shows nothing.
- Given the segment's style, when overlaid, then colour, outline, position and highlight come from `caption.styles[style_id]`, and size scales by video height / 1920.
- Given the preset toggle, when switched, then `set_style` ops are sent for the selected segment.
- Given a chat message, when sent, then the reply shows; when a diff returns, then it shows before/after per touched segment with Approve and Reject.
- Given Approve, then `POST /diffs/{id}/approve` is sent; given Reject, then `POST /diffs/{id}/reject` is sent and no caption PATCH is sent.
- Given a diff that is stale at approval (409), then the diff is marked stale and cannot be approved.
- Given loading, empty and error data, then each screen shows its state from design.md.
- Given keyboard use, then every control is reachable and shows a focus ring.

## Tasks (one task = one session)
Mode: AI for all tasks. (This branch does them in one pass by request.)
### 6.1 Scaffold + generated client
Fill `context/design.md`. Next.js App Router, strict TS, biome, vitest. Backend script `backend/scripts/export_openapi.py` → `frontend/openapi.json`; `npm run gen:api` → `schema.gen.ts` (marked generated). `ApiClient` interface, HTTP impl, fake. Pages: upload, project status.
Tests: test_client_sends_multipart_when_uploading · test_client_throws_stale_error_when_409.
### 6.2 Caption list + edits
Tests: test_edit_word_builds_op_when_text_changed · test_split_rejects_first_word · test_merge_disabled_when_last_segment · test_retime_rejects_when_start_not_before_end · test_low_confidence_marks_words_below_threshold · test_undo_builds_inverse_op_when_text_edited · test_session_refetches_when_409.
### 6.3 Player + overlay
Tests: test_active_line_found_when_time_inside_segment · test_no_line_between_segments · test_active_word_at_boundary · test_overlay_size_scales_when_video_height_changes · test_overlay_style_read_from_caption_styles.
### 6.4 Chat + diff review
Tests: test_diff_view_shows_before_after_when_edit_word_text · test_diff_view_handles_split_merge_retime_style · test_approve_sends_diff_ops_with_base_revision · test_reject_sends_no_request · test_diff_marked_stale_when_409.
### 6.5 States
Loading, empty, error screens; stale banner; focus; responsive layout. Checked by `tsc` + manual run (no DOM tests).

### 6.6 Redesign: landing, themes, three-column editor
Design source: `context/design.md` (Geist, light + dark, plnty.app-style landing as inspiration only). New dependency: `geist` (approved by the user: Vercel's design system).
Scope: landing page at `/`; upload moves to `/upload` (same client logic, plus drag and drop); theme toggle (system / light / dark) with no flash; editor layout LEFT captions, CENTER video, RIGHT chat; API client and generated types untouched.
Out: a script-change control (the API has no op for it: the editor shows the script as a read-only chip), mp4 export (no link in the API: SRT and VTT only), any fake logos, quotes or numbers.
Pure logic under test (vitest): `lib/theme.ts` (resolve, parse, next choice) and `lib/upload.ts` (file validation, drop handling).
Tests: test_theme_resolves_system_to_media_query_when_no_choice · test_theme_ignores_invalid_stored_value · test_theme_cycle_order · test_upload_accepts_mp4_and_mov · test_upload_rejects_other_types_with_fix_hint.
Criteria:
- Given no stored choice, then the theme follows `prefers-color-scheme`; given a stored choice, it wins and no flash occurs on load.
- Given `localStorage` throws, then the page still renders and the toggle still works for the session.
- Given the landing page, then it shows only real content: no logos, quotes, counts or activity.
- Given width >= 1024 px, then the editor shows captions left, video centre, chat right; below 1024 px, video first then Captions / Chat tabs; no horizontal scroll at 375 px.
- Given both themes, then text, muted text and the yellow signal meet WCAG AA on their backgrounds.
- Given `prefers-reduced-motion`, then no animation or transition runs.
- Given a video dropped on the upload zone, then it is validated like a picked file.

## Interfaces
`ApiClient { uploadVideo, getProject, patchCaptions, chat, getDiff, approveDiff, rejectDiff, undo, videoUrl }` · pure `lib/*` modules · `EditorSession` (state + actions, takes an `ApiClient`).

## Security notes
Transcript text is untrusted: render as text nodes only, never `dangerouslySetInnerHTML`. Chat replies and diff text are data. Approve is the only commit path. No secrets in the client; API base URL from `NEXT_PUBLIC_API_URL`. Upload type/size are checked by the server; the client filters `.mp4,.mov` for convenience only.

## Eval impact
None. Adds no metric.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] tracker updated (by user)
