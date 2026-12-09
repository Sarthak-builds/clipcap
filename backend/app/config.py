"""Runtime settings, read from the environment. No model IDs or prices here (CLAUDE.md §9)."""

import secrets
from collections.abc import Mapping
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

_MB = 1024 * 1024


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
    max_attempts: int = 3
    backoff_base_s: float = 1.0
    # USD per million tokens, from config. None = cost is not computed.
    price_in_per_mtok: float | None = None
    price_out_per_mtok: float | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Self:
        def get(name: str) -> str | None:
            return env.get(f"CLIPFORGE_{name}")

        values: dict[str, object] = {}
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
        return cls.model_validate(values)
