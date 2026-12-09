# Design system

Status: headings only. Fill in during phase 06 (minimal Next.js editor). Keep it to one page. This file is the source of truth for every visual value.

## Colour (light / dark)

## Type

## Spacing

## Radius and shadow

## Layout

## Chart palette

## Components

## States (loading / empty / error)

## Caption style presets
Two presets: one default, one alternate. Values live in Caption JSON `styles`. Preview and render read the same schema.

Presets (phase 04, `backend/app/services/render/presets.py`). Font Montserrat (OFL, not bundled). Colours are `#RRGGBB` or `#RRGGBBAA` (AA = opacity).

| id | size | color | outline | background | position | highlight |
|---|---|---|---|---|---|---|
| `default` | 72 | `#FFFFFF` | `#000000` + shadow | none | bottom | `#FFD60A` |
| `alternate` | 64 | `#FFFFFF` | `#000000` | `#000000A6` box | middle | `#00E5FF` |

Highlight: spoken words switch to the highlight colour (ASS `\k`). Preview in the editor reads the same `styles` values. Outline width and shadow are render constants for now (spec 04, spec drift).
