"""Mask secrets before a payload leaves the process (architecture §9)."""

import re
from typing import Any, cast

REDACTED = "[REDACTED]"
_SECRET_KEY = re.compile(r"key|secret|token(?!s)|password|authorization|credential", re.IGNORECASE)
_SECRET_VALUE = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|[ps]k-lf-[A-Za-z0-9-]{8,}|Bearer\s+\S+)")


def redact(value: object) -> object:
    """Return a copy with secret-named keys and token-like strings masked."""
    if isinstance(value, dict):
        data = cast(dict[Any, Any], value)
        return {
            str(k): REDACTED if _SECRET_KEY.search(str(k)) else redact(v) for k, v in data.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in cast(list[Any], value)]
    if isinstance(value, str):
        return _SECRET_VALUE.sub(REDACTED, value)
    return value
