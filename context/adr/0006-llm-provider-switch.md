# 0006 — LLM provider switch: Gemini or Claude behind one factory

Status: accepted

The `Llm` Protocol has two adapters: `ClaudeLlm` (SDK) and `GeminiLlm` (REST, injectable `JsonHttp`, no SDK). One factory, `build_llm`, picks the adapter. Jobs and the `/chat` agent both call it.

Selection: `CLIPFORGE_LLM_PROVIDER=gemini|anthropic` wins. If unset: `anthropic` when `ANTHROPIC_API_KEY` is set, else `gemini` when `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) is set, else none. A forced provider without its key gives none. With none, `/chat` returns 501 and jobs fail with a config error.

Why: The user has a free Gemini key and Claude stays supported. A Protocol and one factory keep provider code out of services.

Consequences: Model IDs stay in env (`CLIPFORGE_LLM_MODEL_*`), never in code. Gemini token counts come from `usageMetadata` into the same `TokenBudget`. Errors: `LlmRequestError`, `LlmBlockedError`, `LlmEmptyError`; text never carries the key. Eval results from one provider must not be compared with the other without a labeled run. Gemini free-tier data terms are the user's to check.
