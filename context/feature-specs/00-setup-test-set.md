# 00 — Setup, test set, labeling guide
- status: not started
- branch: phase/00-setup-test-set
- arch: architecture.md §10, §11, §13

## Goal
Build the toolchain and the eval data first. Every later change gets a before/after number. Check competitors on our clips.

## Concepts
- WER and text normalization (architecture §11) → `backend/evals/normalize.py`
- Variants table (glossary) → `docs/eval-reports/labeling-guide.md`

## Scope
In: toolchain, `backend/` scaffold, labeling guide, normalizer + WER function, test-set manifest, reference drafts, competitor check.
Out: any ASR model run (phase 01); raw media in git.

## Acceptance criteria
- Given a fresh checkout, when `uv sync` and `uv run pytest` run, then they pass on Python 3.12.
- Given `ffmpeg -version`, when run, then it prints a version.
- Given two texts differing only by case, punctuation or a variants-table spelling, when WER runs, then WER is 0.
- Given the manifest, when loaded, then each clip lists source, license, language, duration and review status.
- Given the competitor check, when done, then results sit in `docs/eval-reports/competitors.md` and the README makes no unmeasured claim.

## Tasks (one task = one session)
Mode: AI for all tasks (learning mode `AI`).
### 0.1 Toolchain — AI
Tests: 1. test_smoke_when_package_imports
Build: install FFmpeg (winget), `backend/pyproject.toml` (Python 3.12, ruff, pyright, pytest), `.github/workflows/ci.yml`, `.env.example`.
### 0.2 Labeling guide — AI (done)
Build: `docs/eval-reports/labeling-guide.md` (rules from grilling round 4).
### 0.3 Normalizer + WER — AI (done)
Tests: 1. test_normalize_when_case_and_punctuation_differ 2. test_wer_when_variant_spelling 3. test_wer_when_word_missing
Build: `backend/evals/normalize.py`, `backend/evals/wer.py`, `docs/eval-reports/variants.json`.
### 0.4 Manifest + clip loader — AI (done)
Tests: 1. test_manifest_when_license_missing_raises
Build: `backend/evals/manifest.py`, manifest schema. User supplies clips (outside git).
### 0.5 Reference drafts — AI
Build: draft from a union of two models; user corrects 100% of words; mark `reviewed` in manifest.
### 0.6 Competitor check — AI
Build: run OpusClip, Submagic, CapCut on the same clips (user operates the tools); write `competitors.md`.

## Interfaces
`normalize(text: str) -> list[str]` · `wer(ref: list[str], hyp: list[str], variants: dict[str, set[str]]) -> float`

## Security notes
No raw media in git. `.env` never committed. Clip sources and licenses listed.

## Eval impact
Creates the test set. All later numbers depend on it.

## Done
- [ ] Criteria pass · [ ] CI green · [ ] coverage gate on `evals/` logic · [ ] tracker updated
