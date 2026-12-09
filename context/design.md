# Design system

Source of truth for every visual value. Code reads these as CSS variables in `frontend/app/tokens.css`. Components use semantic tokens only: no raw hex outside `tokens.css`.

Direction: a film-slate editing desk. Cool graphite surfaces, one signal colour (slate teal) for action, one warning colour (amber) for low confidence. The video and its caption overlay are the one loud element. Everything else stays quiet.

## Colour (light / dark)
| Token | Light | Dark | Use |
|---|---|---|---|
| `--surface` | `#F2F4F6` | `#0F1317` | page |
| `--surface-raised` | `#FFFFFF` | `#171C22` | panels |
| `--surface-sunken` | `#E6EAEE` | `#0A0D10` | inputs, video stage |
| `--border` | `#C5CCD3` | `#2C343D` | dividers |
| `--text` | `#12171C` | `#E8ECF0` | body (AA on all surfaces) |
| `--text-muted` | `#4A5560` | `#9AA6B2` | meta (AA, ≥ 4.5:1) |
| `--accent` | `#0A6B73` | `#4FC3CC` | actions, active line |
| `--accent-text` | `#FFFFFF` | `#06191B` | text on accent |
| `--warn-bg` | `#FFF1CC` | `#3A2E0B` | low-confidence word |
| `--warn-line` | `#8A5A00` | `#F0B429` | low-confidence underline |
| `--danger` | `#A61E22` | `#FF8A8D` | errors, reject |
| `--focus` | `#0A6B73` | `#4FC3CC` | focus ring (2 px + 2 px offset) |
| `--overlay-scrim` | `rgb(0 0 0 / 0.55)` | same | caption backing |

Dark follows `prefers-color-scheme`. `data-theme` on `<html>` overrides it.

## Type
- Family: system UI stack (`--font-ui`). Timecodes use `font-variant-numeric: tabular-nums` in the same family. Caption text in the overlay uses the style's `font`.
- Scale (px): 12 meta · 14 body · 16 control · 20 title · 28 page. Line height 1.5 body, 1.2 titles.
- Weights: 400 body, 600 titles and buttons. Sentence case everywhere. No all caps.
- Line length ≤ 70 ch.

## Spacing
4-px base: `--space-1`..`--space-6` = 4, 8, 12, 16, 24, 32.

## Radius and shadow
`--radius-sm` 4 (inputs, chips) · `--radius-md` 8 (panels). One shadow, `--shadow-raised`, for the chat diff card only. Panels use borders, not shadows.

## Layout
- Editor, ≥ 960 px: three columns. Left: video stage (sticky). Centre: caption list (scrolls). Right: chat (scrolls).
- < 960 px: one column, order video, tabs (Captions / Chat). 16 px side gutter. No horizontal scroll.
- Upload and status pages: one centred column, max 560 px.

## Chart palette
None. The app has no charts.

## Components
- Button: primary (`--accent`), secondary (border only), danger (`--danger` border + text). Min height 36 px, 44 px on touch.
- Caption row: timecode, text as word buttons, status chip. Active row has a 3 px `--accent` left bar.
- Low-confidence word: `--warn-bg` fill + `--warn-line` underline. Colour is never the only signal: the underline is dashed and the row chip says "Low confidence".
- Diff card: two columns "Before" / "After" (stacked on mobile). Removed text on `--surface-sunken` with strike-through, added text on `--accent` tint. Buttons Approve / Reject.
- Toast/banner: `role="status"` for info, `role="alert"` for error.

## States (loading / empty / error)
- Loading: skeleton rows with `aria-busy`, no spinner-only screens. Reduced motion: no shimmer.
- Empty: one sentence + one action (for example "No captions yet. Upload a video.").
- Error: what failed + how to fix + a retry button. Never "Something went wrong".
- Stale revision (409): banner "Captions changed elsewhere. Reloaded the latest version. Your last edit was not saved." Then refetch.
- Focus: every control shows `--focus` ring on `:focus-visible`.
- Motion: only on user action (≤ 150 ms). `prefers-reduced-motion` removes it.

## Caption style presets
Two presets: one default, one alternate. Values live in Caption JSON `styles` (`font, size, color, outline, background, position, highlight`). Preview and render read the same schema. The UI shows the preset toggle ("Default" / "Alternate") and sends `set_style` ops. The overlay scales `size` by `video height / 1920`, so a 64 px style looks the same share of the frame as in the render.
Two presets: one default, one alternate. Values live in Caption JSON `styles`. Preview and render read the same schema.

Presets (phase 04, `backend/app/services/render/presets.py`). Font Montserrat (OFL, not bundled). Colours are `#RRGGBB` or `#RRGGBBAA` (AA = opacity).

| id | size | color | outline | background | position | highlight |
|---|---|---|---|---|---|---|
| `default` | 72 | `#FFFFFF` | `#000000` + shadow | none | bottom | `#FFD60A` |
| `alternate` | 64 | `#FFFFFF` | `#000000` | `#000000A6` box | middle | `#00E5FF` |

Highlight: spoken words switch to the highlight colour (ASS `\k`). Preview in the editor reads the same `styles` values. Outline width and shadow are render constants for now (spec 04, spec drift).
