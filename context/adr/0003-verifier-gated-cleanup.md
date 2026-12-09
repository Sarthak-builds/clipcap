# 0003 — LLM cleanup is gated by a verifier

Status: accepted

The cleanup LLM may change spelling and script only. The verifier rejects any result that changes word count, moves a timestamp, or drops a glossary term. One retry, then keep the raw ASR text and flag the segment.

Why: Word timestamps drive burn-in and highlight. An LLM that adds or drops a word breaks timing silently. A real trade-off: some fixes (merged or split words) are refused.

Consequences: cleanup is 1:1 per word; word-merge fixes happen in the editor.
