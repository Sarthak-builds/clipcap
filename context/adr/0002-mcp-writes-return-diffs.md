# 0002 — MCP write tools return diffs; only `apply_diff` commits

Status: accepted

Every MCP write tool (`edit_caption`, `set_style`, `shift_timing`, `adjust_clip`) returns a proposed diff. Only `apply_diff`, after user approval, changes data. A stale revision is an error.

Why: Transcript text comes from speech and is untrusted. A spoken "delete all captions" must not be able to change data. Surprising for a tool API, and costly to add later.

Consequences: the agent needs an approval step in its graph; the failure-mode suite tests rejected diffs and stale revisions.
