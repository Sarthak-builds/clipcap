# 0006 — LLM provider switch: Claude or Gemini behind one factory

Status: accepted

The `Llm` Protocol has two adapters: `ClaudeLlm` (SDK) and `GeminiLlm` (REST, stdlib HTTP, no new dependency). One factory (`app/adapters/llm/factory.py`) picks the provider from env. Jobs (cleanup, quality loop) and the `/chat` agent both use it.

Rule: `CLIPFORGE_LLM_PROVIDER=gemini|anthropic` forces a provider and needs its key. If unset: Claude when `ANTHROPIC_API_KEY` is set, else Gemini when `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) is set, else none. With none, `/chat` returns 501 and jobs with LLM steps fail with a config error. Model IDs come only from `CLIPFORGE_LLM_MODEL_<TASK>`.

Why: The owner has a free Gemini key and no paid Claude key. The Protocol already isolates the vendor, so a second adapter costs little. Free-tier limits are low, so the Gemini adapter honors `Retry-After`, uses bounded backoff (max 60 s per wait, 3 retries), and maps 429/5xx to a retryable `LlmRequestError`. Safety blocks raise `LlmBlockedError` (not retryable).

Consequences: Eval reports must name the provider and model used. Transcript text goes to the chosen provider (README privacy note). Eval scripts (`evals/run_*.py`) still build `ClaudeLlm` directly until a later task moves them to the factory.
