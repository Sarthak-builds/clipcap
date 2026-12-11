# Design system

Source of truth for every visual value. Code reads these as CSS variables in `frontend/app/tokens.css`. Components use semantic tokens only: no raw hex outside `tokens.css`.

Direction: Vercel's design language (Geist Sans and Geist Mono, hairline borders, flat surfaces), with a landing page in the spirit of plnty.app (inspiration only: no copied logo, text, images or brand). Quiet neutral surfaces in light and dark. One signal colour: caption yellow. The video, its caption overlay and the tilted product frames on the landing page are the loud elements.

## Colour (light / dark)
| Token | Light | Dark | Use |
|---|---|---|---|
| `--surface` | `#F8F8F8` | `#000000` | page |
| `--surface-raised` | `#FFFFFF` | `#0A0A0A` | panels, frames |
| `--surface-sunken` | `#EFEFEE` | `#111111` | inputs, video stage |
| `--border` | `rgb(0 0 0 / 0.10)` | `rgb(255 255 255 / 0.10)` | hairlines |
| `--border-strong` | `rgb(0 0 0 / 0.25)` | `rgb(255 255 255 / 0.25)` | outline buttons, inputs |
| `--text` | `#1A1A19` | `#EDEDED` | body |
| `--text-muted` | `#5F5F5C` | `#A1A1A1` | meta (AA >= 4.5:1 on page and raised) |
| `--text-subtle` | `#737373` | `#8F8F8F` | disabled hints, large text only |
| `--action` | `#1A1A19` | `#FFFFFF` | primary pill |
| `--action-text` | `#F8F8F8` | `#000000` | text on primary pill |
| `--signal` | `#FFD60A` | `#FFD60A` | active word, sticker fill |
| `--signal-text` | `#1A1A19` | `#000000` | text on signal fill (AA) |
| `--signal-ink` | `#7A5C00` | `#FFD60A` | signal as text or underline on page (AA) |
| `--signal-tint` | `rgb(255 214 10 / 0.28)` | `rgb(255 214 10 / 0.16)` | active line, low-confidence fill |
| `--danger` | `#B3261E` | `#FF8A8D` | errors, reject |
| `--add-tint` | `rgb(0 112 243 / 0.10)` | `rgb(0 112 243 / 0.22)` | diff "after" side |
| `--focus` | `#0070F3` | `#52A8FF` | focus ring, 2 px + 2 px offset |
| `--overlay-scrim` | `rgb(0 0 0 / 0.55)` | same | caption backing |

Theme resolution: `data-theme="light|dark"` on `<html>` wins. With no attribute (choice "system"), `prefers-color-scheme` decides. A tiny inline script in `app/layout.tsx` sets the attribute before paint. The choice lives in `localStorage` key `clipcap-theme` (try/catch, the page works without it). `color-scheme` follows the theme.

## Type
- Families: Geist Sans (`--font-geist-sans`) for all text. Geist Mono (`--font-geist-mono`) for timecodes and the diff. Packages `geist/font/sans` and `geist/font/mono`, loaded in `app/layout.tsx`. Caption text in the overlay uses the style's `font`.
- Display: `clamp(48px, 8vw, 112px)`, weight 500-600, line-height 1, letter-spacing -0.04em, `text-wrap: balance`.
- Section title: `clamp(40px, 6vw, 80px)`, weight 500, line-height 1.02, letter-spacing -0.035em.
- Scale (px): 12 meta · 14 body (app) · 16-17 body (landing) · 20 title · 28 page.
- Weights: 400 body, 500 buttons and titles. Sentence case everywhere. No all caps. No eyebrow labels. No middle-dot meta strings. No "->" text arrows (the primary pill may carry an arrow icon).
- Line length under 75 ch.

## Spacing
Scale 8 / 12 / 16 / 24 / 32 / 48 / 64 / 96 / 120 as `--space-1`..`--space-9` (plus `--space-0` = 4). Container 1280 px. Side gutter 16 px on mobile, 32 px from 768 px.

## Radius and shadow
`--radius-sm` 6 (inputs, chips) · `--radius-md` 12 (panels) · `--radius-lg` 20 (landing frames) · `--radius-pill` 999 (buttons). One shadow, `--shadow-frame`, for tilted landing frames and the diff card. App panels use hairlines, not shadows.

## Motion
Ease `cubic-bezier(.16, 1, .3, 1)`, 180 ms for user actions. One orchestrated hero reveal on load (opacity + translate on the headline and the frames, about 700 ms, staggered). No scroll-triggered effects. `prefers-reduced-motion` removes all of it.

## Layout
- Landing `/`: transparent fixed nav, 80 px high (logo wordmark left, links, theme toggle, "Upload a video" pill). Hero centred: display headline on two lines, muted subhead (17 px), two pills (primary with arrow icon, outline). Below: a showcase of 3-4 tilted frames of different sizes (rotation -4 to +5 degrees, slight overlap, bleeding off both edges), built in HTML/CSS from real product states. One yellow sticker note. Then three feature blocks with section titles (not identical cards), a privacy block, a closing call to action, a footer with real links only.
- Upload `/upload` and status: one centred column, max 560 px.
- Editor, >= 1024 px: three columns. LEFT caption editor (380-440 px, own scroll). CENTER video stage with a compact bar under it (script chip, style preset, SRT/VTT links). RIGHT chat panel (340-380 px, own scroll). Top bar: logo, filename, status chip, theme toggle.
- Editor, < 1024 px: one column. Video first, then tabs Captions / Chat. 16 px gutter. No horizontal scroll at 375 px.

## Components
- Pill button: primary (`--action` fill), outline (`--border-strong`), danger (`--danger` border + text). Min height 40 px, 44 px on touch. Hover: fill shifts, 180 ms.
- Theme toggle: three-state segmented control (System / Light / Dark), `aria-pressed` per option.
- Caption row: timecode (mono), text as word buttons. Active row has `--signal-tint` fill and a 3 px `--signal` left bar. Active word: `--signal` fill with `--signal-text`.
- Low-confidence word: `--signal-tint` fill + dashed `--signal-ink` underline. Colour is never the only signal: the underline is dashed and the row chip says "Low confidence".
- Diff card: "Before" / "After" sides in Geist Mono. Removed text on `--surface-sunken` with strike-through, added text on `--add-tint`. Buttons Approve / Reject.
- Sticker: `--signal` fill, `--signal-text`, rotated -3 degrees, used once on the landing page.
- Toast/banner: `role="status"` for info, `role="alert"` for error.

## States (loading / empty / error)
- Loading: skeleton rows with `aria-busy`, no spinner-only screens. Reduced motion: no shimmer.
- Empty: one sentence + one action (for example "No captions yet. Upload a video.").
- Error: what failed + how to fix + a retry button. Never "Something went wrong".
- Upload: drag-over state on the drop zone, progress text while sending ("Uploading..."), error with next step.
- Stale revision (409): banner "Captions changed elsewhere. Reloaded the latest version. Your last edit was not saved." Then refetch.
- Focus: every control shows the `--focus` ring on `:focus-visible`.
- Motion: user-action transitions only (<= 180 ms), plus the single hero reveal.

## Caption style presets
Two presets: one default, one alternate. Values live in Caption JSON `styles` (`font, size, color, outline, background, position, highlight`). Preview and render read the same schema. The UI shows the preset toggle ("Default" / "Alternate") and sends `set_style` ops. The overlay scales `size` by `video height / 1920`, so a 64 px style looks the same share of the frame as in the render.

Presets (phase 04, `backend/app/services/render/presets.py`). Font Montserrat (OFL, not bundled). Colours are `#RRGGBB` or `#RRGGBBAA` (AA = opacity).

| id | size | color | outline | background | position | highlight |
|---|---|---|---|---|---|---|
| `default` | 72 | `#FFFFFF` | `#000000` + shadow | none | bottom | `#FFD60A` |
| `alternate` | 64 | `#FFFFFF` | `#000000` | `#000000A6` box | middle | `#00E5FF` |

Highlight: spoken words switch to the highlight colour (ASS `\k`). Preview in the editor reads the same `styles` values. Outline width and shadow are render constants for now (spec 04, spec drift).

## Measured contrast (WCAG ratio, computed from the tokens)
Light: text on page 16.4, muted on page 6.0, signal-ink on page 5.9, signal-text on signal 12.3, danger 6.2, focus ring 4.3 (needs 3). Dark: text 17.9, muted on raised 7.7, signal on page 14.9, danger 9.3, focus 8.4. All meet AA (4.5 for text, 3 for the ring).
