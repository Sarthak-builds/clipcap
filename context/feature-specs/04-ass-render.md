# 04 — ASS render and FFmpeg burn-in
- status: done (pending PR merge)
- branch: phase/04-ass-render
- arch: architecture.md §4, §7.7, §10

## Goal
Turn Caption JSON and caption lines into an ASS file with karaoke word highlight. Burn it into the video with FFmpeg (libass). Two style presets.

## Concepts
- ASS format, `\k` karaoke tags, `PrimaryColour` / `SecondaryColour` roles → `services/render/ass.py`
- Untrusted text in ASS override blocks (injection) → `services/render/ass.py`
- Filtergraph escaping (two levels) → `services/render/burn.py`
- Golden test (snapshot) vs frame SSIM → `tests/golden/`, `tests/render/`

## Scope
In: ASS writer, escaping, 2 presets (`default`, `alternate`), burn-in command builder with injectable runner, 1080×1920 (default) and 1920×1080, scale+pad or scale+crop, `fontsdir` arg, golden snapshots, integration test for frame SSIM.
Out: clip trimming (`-ss`/`-to`, phase 08), API and queue (phase 05), preview UI (phase 06), font binaries, progress reporting.

## Acceptance criteria
- Given Caption JSON and lines, when converted, then the ASS text equals the golden file (FR-9).
- Given a word with `{`, `}`, `\` or a newline, when converted, then the ASS Text field has no live override block and no `\N` from text (security).
- Given a preset with `highlight`, when converted, then each word has a `\k` tag and the cue length equals the sum of the tags (±1 cs).
- Given the two presets, when read, then both load as Caption JSON `styles` and differ in position, background and highlight (FR-8).
- Given a resolution and fit, when the command is built, then the filter has `scale`, `pad` or `crop`, and `ass=` with `fontsdir`.
- Given a path with `:`, `\`, `'` or `,`, when put in a filter, then it is escaped for both levels.
- Given FFmpeg and a preview frame, when one frame is rendered, then SSIM vs the preview is measured (integration).

## Tasks (one task = one session)
Mode: AI for all tasks.
### 4.1 ASS writer + escaping — AI
Tests: 1. test_ass_when_text_has_braces_escapes_override 2. test_ass_when_text_has_backslash_n_does_not_break_line 3. test_ass_when_word_timing_gives_k_tags_sum_to_cue
Build: `services/render/ass.py`, `resolution.py`.
### 4.2 Style presets — AI
Tests: 1. test_presets_when_loaded_validate_as_caption_styles 2. test_style_when_color_invalid_rejected
Build: `services/render/presets.py`.
### 4.3 Burn-in command — AI
Tests: 1. test_burn_when_vertical_pads_to_1080x1920 2. test_burn_when_path_has_colon_escapes_both_levels 3. test_burn_when_ffmpeg_fails_raises
Build: `services/render/burn.py` (uses `CommandRunner` from `adapters/media.py`).
### 4.4 Golden snapshots — AI
Tests: 1. test_ass_when_default_preset_matches_golden 2. test_ass_when_alternate_preset_matches_golden
Build: `tests/golden/*.json` + `*.ass`.
### 4.5 Frame SSIM (integration) — AI
Tests: 1. test_render_when_frame_vs_preview_measures_ssim (marked `integration`)
Build: `tests/render/test_frame_ssim.py`, `parse_ssim`.

## Interfaces
`to_ass(c: Caption, lines: list[CaptionLine], res: Resolution = VERTICAL) -> str`
`build_burn_command(src, ass, dst, res, fit, fonts_dir) -> list[str]`
`FfmpegBurner(runner: CommandRunner).burn(...) -> Path`

## Design notes
- Colours: `#RRGGBB` or `#RRGGBBAA` (AA = opacity, 00 clear). ASS wants `&HAABBGGRR` with AA = transparency. Convert in one function.
- Karaoke: `\k` shows `SecondaryColour` until the word is sung, then `PrimaryColour`. So Primary = `highlight`, Secondary = `color`. No `highlight` → no `\k` tags.
- Each word gets `\k` = gap to the next word start (last word: to cue end). Centisecond boundaries are rounded from cue start, so no drift.
- `background` set → `BorderStyle 3` (box drawn with `OutlineColour`). Else `BorderStyle 1`.
- `WrapStyle 2`: segmentation already broke the lines. Lines join with `\N`.
- Escape: drop control/format chars, `{`→`\{`, `}`→`\}`, `\`→`\`+U+2060 (word joiner), so `\N`, `\h` stay literal. Style names and fonts are checked (no comma, no newline).
- Margins by position: bottom 12% of height, top 8%, middle 0. Side margins 6% of width.
- Burn command: `-vf scale…,pad…|crop…,ass=filename=…:fontsdir=…`; libx264 CRF 20, yuv420p, AAC, `+faststart`.
- Filter value escape: level 1 (option) escapes `\ ' :`; level 2 (graph) escapes `\ ' [ ] , ;`. Paths use `/`.
- No shell. Arguments never come from caption text.

## Spec drift to decide (ask user)
`Style` (`domain/caption.py`) has no `shadow` or `outline_width`. Phase 04 may touch only `services/render/`. So both live as render constants per preset id (`FINISH` in `presets.py`). Custom style ids get defaults. Options: add both fields to `Style` in a later branch (preferred, small), or keep constants.
`Style.font` default is `Inter`. Presets use `Montserrat`. The default `Style()` is unchanged.

## Fonts
Montserrat, SIL Open Font License 1.1 (OFL). Not bundled. Get it from Google Fonts (https://fonts.google.com/specimen/Montserrat) or https://github.com/JulietaUla/Montserrat. Put `Montserrat-Bold.ttf` etc. in a local dir and pass it as `fonts_dir` (env `CLIPFORGE_FONTS_DIR` for integration tests). Keep the OFL text with any copy. Do not commit the binaries.

## Security notes
Caption text is untrusted. ASS override tags can move, hide or restyle text, so text never reaches the file unescaped. Golden tests include an injection case. Runner uses an argument list, no shell.

## Eval impact
None. Render is not scored by an eval in this phase.

## SSIM threshold
Golden frame test compares a burned frame with a browser preview frame (`tests/golden/preview/*.png`, captured in phase 06). The threshold is set after the first real measurement; do not guess it. Until then the test asserts only that SSIM parses and is > 0, and prints the value. Needs FFmpeg + Montserrat; fails loudly when missing. Run with `-m integration`.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage ≥ 80% on render · [ ] tracker updated (by user)
