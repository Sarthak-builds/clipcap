from pathlib import Path

from app.config import Settings


def test_settings_reads_values_when_env_has_them() -> None:
    s = Settings.from_env(
        {
            "CLIPCAP_DATA_DIR": "/d",
            "CLIPCAP_MAX_UPLOAD_MB": "5",
            "CLIPCAP_RETENTION_DAYS": "2",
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
    s = Settings.from_env({"CLIPCAP_SIGNING_SECRET": "hunter2-secret"})
    assert "hunter2-secret" not in repr(s)


def test_settings_defaults_off_when_flags_unset() -> None:
    s = Settings.from_env({})
    assert (s.cleanup_enabled, s.quality_loop_enabled) == (False, False)
    assert s.resolved_fonts_dir == s.data_dir / "fonts"


def test_settings_reads_flags_and_caps_when_env_has_them() -> None:
    s = Settings.from_env(
        {
            "CLIPCAP_CLEANUP": "true",
            "CLIPCAP_QUALITY_LOOP": "1",
            "CLIPCAP_AGENT_TOKEN_CAP": "1234",
            "CLIPCAP_CLEANUP_TOKEN_CAP": "99",
            "CLIPCAP_FONTS_DIR": "/f",
        }
    )
    assert (s.cleanup_enabled, s.quality_loop_enabled) == (True, True)
    assert (s.agent_token_cap, s.cleanup_token_cap) == (1234, 99)
    assert s.resolved_fonts_dir == Path("/f")


def test_cors_origins_parsed_when_env_lists_two_origins() -> None:
    cfg = Settings.from_env({"CLIPCAP_CORS_ORIGINS": "http://a.example, http://b.example"})

    assert cfg.cors_origins == ("http://a.example", "http://b.example")
