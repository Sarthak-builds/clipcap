"""Runtime settings, read from the environment. No model IDs or prices here (CLAUDE.md §9)."""

import secrets
from collections.abc import Mapping
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

_MB = 1024 * 1024
_TRUE = {"1", "true", "yes", "on"}


_MODEL_PREFIX = "CLIPCAP_LLM_MODEL_"


class LlmSettings(BaseModel):
    """LLM provider, keys and per-task model IDs (ADR 0006). Keys never reach repr or logs."""

    model_config = ConfigDict(frozen=True)

    provider: str | None = None  # "gemini" | "anthropic" | None = pick by key; checked at use
    gemini_key: str = Field(default="", repr=False, exclude=True)
    anthropic_key: str = Field(default="", repr=False, exclude=True)
    # Free tier allows few requests per minute: space Gemini calls out.
    min_interval_s: float = 4.0
    models: dict[str, str] = Field(default_factory=dict)  # task -> model ID


class AsrSettings(BaseModel):
    """Which speech backend to run, and its model IDs, device and hosted keys (ADR 0004)."""

    model_config = ConfigDict(frozen=True)

    backend: str = "local"  # local | hinglish | groq | sarvam
    whisper_model_id: str | None = None
    hinglish_model_id: str | None = None
    device: str = "auto"
    compute_type: str = "int8"
    initial_prompt: str | None = None
    groq_key: str = Field(default="", repr=False, exclude=True)
    groq_model_id: str | None = None
    sarvam_key: str = Field(default="", repr=False, exclude=True)
    sarvam_model_id: str | None = None


def _llm_from_env(env: Mapping[str, str]) -> LlmSettings:
    interval = env.get("CLIPCAP_LLM_MIN_INTERVAL_S")
    extra = {} if interval is None else {"min_interval_s": float(interval)}
    models = {
        k.removeprefix(_MODEL_PREFIX).lower(): v
        for k, v in env.items()
        if k.startswith(_MODEL_PREFIX) and v
    }
    return LlmSettings(
        provider=(env.get("CLIPCAP_LLM_PROVIDER", "").strip().lower() or None),
        gemini_key=env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY") or "",
        anthropic_key=env.get("ANTHROPIC_API_KEY", ""),
        models=models,
        **extra,
    )


def _asr_from_env(env: Mapping[str, str]) -> AsrSettings:
    return AsrSettings(
        backend=env.get("CLIPCAP_ASR", "local").strip().lower(),
        whisper_model_id=env.get("WHISPER_MODEL_ID") or None,
        hinglish_model_id=env.get("HINGLISH_ASR_MODEL_ID") or None,
        device=env.get("WHISPER_DEVICE") or "auto",
        compute_type=env.get("WHISPER_COMPUTE_TYPE") or "int8",
        initial_prompt=env.get("WHISPER_INITIAL_PROMPT") or None,
        groq_key=env.get("GROQ_API_KEY", ""),
        groq_model_id=env.get("GROQ_ASR_MODEL_ID") or None,
        sarvam_key=env.get("SARVAM_API_KEY", ""),
        sarvam_model_id=env.get("SARVAM_ASR_MODEL_ID") or None,
    )


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    data_dir: Path = Path("data")
    max_upload_bytes: int = 2048 * _MB
    max_duration_s: float = 3600.0
    retention_days: int = 7
    # repr=False keeps the secret out of logs and tracebacks.
    # The random default means links die on restart: safe, not convenient.
    signing_secret: str = Field(default_factory=lambda: secrets.token_hex(32), repr=False)
    link_ttl_s: int = 900
    rate_limit_per_min: int = 60
    redis_url: str = "redis://localhost:6379/0"
    # Browser origins allowed to call the API (the Next.js editor).
    cors_origins: tuple[str, ...] = ("http://localhost:3000", "http://127.0.0.1:3000")
    max_attempts: int = 3
    backoff_base_s: float = 1.0
    # USD per million tokens, from config. None = cost is not computed.
    price_in_per_mtok: float | None = None
    price_out_per_mtok: float | None = None
    # Fonts for burn-in (libass `fontsdir`). None means `<data_dir>/fonts`.
    fonts_dir: Path | None = None
    # Optional pipeline steps. Off by default: they call a paid LLM.
    cleanup_enabled: bool = False
    quality_loop_enabled: bool = False
    # Token caps per run (cost cap). The agent cap is per chat message, the cleanup cap per job.
    agent_token_cap: int = 50_000
    cleanup_token_cap: int = 200_000
    llm: LlmSettings = Field(default_factory=LlmSettings)
    asr: AsrSettings = Field(default_factory=AsrSettings)

    @property
    def resolved_fonts_dir(self) -> Path:
        return self.fonts_dir or self.data_dir / "fonts"

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Self:
        def get(name: str) -> str | None:
            return env.get(f"CLIPCAP_{name}")

        values: dict[str, object] = {"llm": _llm_from_env(env), "asr": _asr_from_env(env)}
        if (v := get("CORS_ORIGINS")) is not None:
            values["cors_origins"] = tuple(o.strip() for o in v.split(",") if o.strip())
        if (v := get("DATA_DIR")) is not None:
            values["data_dir"] = Path(v)
        if (v := get("MAX_UPLOAD_MB")) is not None:
            values["max_upload_bytes"] = int(v) * _MB
        if (v := get("MAX_DURATION_S")) is not None:
            values["max_duration_s"] = float(v)
        if (v := get("RETENTION_DAYS")) is not None:
            values["retention_days"] = int(v)
        if (v := get("SIGNING_SECRET")) is not None:
            values["signing_secret"] = v
        if (v := get("LINK_TTL_S")) is not None:
            values["link_ttl_s"] = int(v)
        if (v := get("RATE_LIMIT_PER_MIN")) is not None:
            values["rate_limit_per_min"] = int(v)
        if (v := get("REDIS_URL")) is not None:
            values["redis_url"] = v
        if (v := get("MAX_ATTEMPTS")) is not None:
            values["max_attempts"] = int(v)
        if (v := get("BACKOFF_BASE_S")) is not None:
            values["backoff_base_s"] = float(v)
        if (v := get("PRICE_IN_PER_MTOK")) is not None:
            values["price_in_per_mtok"] = float(v)
        if (v := get("PRICE_OUT_PER_MTOK")) is not None:
            values["price_out_per_mtok"] = float(v)
        if (v := get("FONTS_DIR")) is not None:
            values["fonts_dir"] = Path(v)
        for name, key in (("CLEANUP", "cleanup_enabled"), ("QUALITY_LOOP", "quality_loop_enabled")):
            if (v := get(name)) is not None:
                values[key] = v.strip().lower() in _TRUE
        if (v := get("AGENT_TOKEN_CAP")) is not None:
            values["agent_token_cap"] = int(v)
        if (v := get("CLEANUP_TOKEN_CAP")) is not None:
            values["cleanup_token_cap"] = int(v)
        return cls.model_validate(values)
