# 0005 — Offline fake runs validate guards, never model quality

Status: accepted

The failure-mode suite and the other evals can run offline with scripted fakes. Such runs prove that the safety guards work (approval, revision, range, data labeling). They never count as a measure of agent or model quality. Report writers label the run mode, refuse to write the quality report in fake mode, and a before/after table needs two live runs.

Why: Eval numbers are the core claim of this project. A fake run that passes 40/40 is easy to mistake for a quality result. The labeling rule keeps every published number tied to a real run.

Consequences: `--live` runs cost tokens and need keys. CI never writes eval reports.
