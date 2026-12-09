import json
import logging

from app.api.jsonlog import JsonFormatter, redact


def test_redact_hides_value_when_key_looks_secret() -> None:
    out = redact({"api_key": "abc", "Authorization": "Bearer x", "sig": "dead", "ok": "fine"})
    assert out == {
        "api_key": "[REDACTED]",
        "Authorization": "[REDACTED]",
        "sig": "[REDACTED]",
        "ok": "fine",
    }


def test_redact_hides_value_when_text_has_key_pattern() -> None:
    out = redact({"msg": "called with sk-ant-abcdefghijklmnop1234 ok"})
    assert "sk-ant" not in out["msg"]


def test_redact_hides_signature_when_in_query_string() -> None:
    out = redact({"url": "/p/export?format=srt&expires=1&sig=abcdef0123"})
    assert "abcdef0123" not in out["url"]
    assert "format=srt" in out["url"]


def test_formatter_writes_json_line_when_record_has_extras() -> None:
    rec = logging.LogRecord("t", logging.INFO, "f", 1, "hello", None, None)
    rec.project_id = "p1"
    rec.token = "xyz"  # noqa: S105
    data = json.loads(JsonFormatter().format(rec))
    assert data["message"] == "hello"
    assert data["level"] == "INFO"
    assert data["project_id"] == "p1"
    assert data["token"] == "[REDACTED]"  # noqa: S105
