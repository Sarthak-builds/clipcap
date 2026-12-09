# Eval reports

Measured results only. Never write a number that a real run did not produce.

Each report names: date, git commit, dataset manifest version, model and config, command used.
Raw media is not committed (the repo is public). Clip sources and licenses are listed in the manifest.

Planned reports: `asr-wer.md`, `cleanup.md`, `timing.md`, `clips.md`, `failure-modes.md`, `competitors.md`.

`failure-modes.md` is written only by `uv run python -m evals.failure_suite --live` (real model). Fake mode (`fake-agent: validates guards only`) prints to stdout and is never committed as agent quality.
