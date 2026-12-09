from pathlib import Path

from app.config import Settings


def test_settings_reads_values_when_env_has_them() -> None:
    s = Settings.from_env(
        {
            "CLIPFORGE_DATA_DIR": "/d",
            "CLIPFORGE_MAX_UPLOAD_MB": "5",
            "CLIPFORGE_RETENTION_DAYS": "2",
        }
    )
    assert s.data_dir == Path("/d")
    assert s.max_upload_bytes == 5 * 1024 * 1024
    assert s.retention_days == 2


def test_settings_uses_defaults_when_env_empty() -> None:
    s = Settings.from_env({})
    assert s.max_attempts == 3
    assert s.signing_secret


def test_settings_secret_not_in_repr_when_printed() -> None:
    s = Settings.from_env({"CLIPFORGE_SIGNING_SECRET": "hunter2-secret"})
    assert "hunter2-secret" not in repr(s)
