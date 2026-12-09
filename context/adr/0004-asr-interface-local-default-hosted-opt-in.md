# 0004 — ASR behind one interface; local default, hosted opt-in

Status: accepted

All ASR backends implement one `Transcriber` Protocol. The default is local faster-whisper (int8, 4 GB GPU). Hosted backends (Groq, Sarvam) are opt-in per project and off by default, with a UI and README notice.

Why: Uploads must stay private (a stated requirement), and the repo is public. Hosted APIs send audio to third parties. The interface also lets the eval compare models fairly. Considered: hosted by default (better Hinglish maybe, breaks privacy).

Consequences: hosted keys are optional; benchmarks on own clips only; the deploy host is chosen after the phase 01 WER table.
