"""Structured JSON logging with secret redaction (architecture §9, CLAUDE.md §10)."""

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"
_SECRET_KEY = re.compile(r"secret|token|password|passwd|api[_-]?key|authorization|sig|cookie", re.I)
_SECRET_VALUE = re.compile(r"sk-[A-Za-z0-9_-]{10,}|(?<=[?&]sig=)[0-9a-fA-F]+")
# Attributes every LogRecord has. Anything else came from `extra=`.
_STD = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}


def _clean_value(value: object) -> object:
    return _SECRET_VALUE.sub(REDACTED, value) if isinstance(value, str) else value


def redact(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: REDACTED if _SECRET_KEY.search(k) else _clean_value(v) for k, v in data.items()}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extras = {k: v for k, v in vars(record).items() if k not in _STD}
        body: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **extras,
        }
        if record.exc_info:
            body["exc"] = self.formatException(record.exc_info)
        return json.dumps(redact(body), default=str)


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
