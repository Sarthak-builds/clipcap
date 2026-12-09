# 0001 — Caption JSON is the single source of truth

Status: accepted

All caption data (text, timing, style, clips) lives in one Caption JSON per project with a `revision` counter. Editor, MCP server, clip finder and renderer read and write it. An edit never triggers ASR.

Why: Preview and render must agree, and the agent needs one place to propose diffs against. Hard to reverse because every module depends on its shape.

Consequences: every write carries a base revision; stale writes are rejected; style values live in the JSON, not in the UI.
