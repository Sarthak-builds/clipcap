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


def test_llm_settings_read_provider_keys_models_and_interval_when_env_has_them() -> None:
    s = Settings.from_env(
        {
            "CLIPCAP_LLM_PROVIDER": "Gemini",
            "GOOGLE_API_KEY": "g-key",
            "ANTHROPIC_API_KEY": "a-key",
            "CLIPCAP_LLM_MIN_INTERVAL_S": "2.5",
            "CLIPCAP_LLM_MODEL_CLEANUP": "m-clean",
            "CLIPCAP_LLM_MODEL_AGENT": "m-agent",
        }
    )

    assert s.llm.provider == "gemini"
    assert s.llm.gemini_key == "g-key"
    assert s.llm.anthropic_key == "a-key"
    assert s.llm.min_interval_s == 2.5
    assert s.llm.models == {"cleanup": "m-clean", "agent": "m-agent"}


def test_llm_settings_default_when_env_is_empty() -> None:
    s = Settings.from_env({})

    assert (s.llm.provider, s.llm.gemini_key, s.llm.models) == (None, "", {})
    assert s.llm.min_interval_s == 4.0


def test_llm_settings_use_gemini_key_when_both_gemini_and_google_keys_set() -> None:
    s = Settings.from_env({"GEMINI_API_KEY": "one", "GOOGLE_API_KEY": "two"})

    assert s.llm.gemini_key == "one"


def test_llm_keys_stay_out_of_repr_and_dump_when_keys_set() -> None:
    s = Settings.from_env({"GEMINI_API_KEY": "secret-g", "ANTHROPIC_API_KEY": "secret-a"})

    assert "secret-g" not in repr(s) and "secret-a" not in repr(s)
    assert "secret-g" not in str(s.model_dump()) and "secret-a" not in str(s.model_dump())


def test_asr_settings_read_local_and_hosted_values_when_env_has_them() -> None:
    s = Settings.from_env(
        {
            "CLIPCAP_ASR": " Hinglish ",
            "WHISPER_MODEL_ID": "w",
            "HINGLISH_ASR_MODEL_ID": "h",
            "WHISPER_DEVICE": "cuda",
            "WHISPER_COMPUTE_TYPE": "int8_float16",
            "WHISPER_INITIAL_PROMPT": "Article 370",
            "GROQ_API_KEY": "gk",
            "GROQ_ASR_MODEL_ID": "gm",
            "SARVAM_API_KEY": "sk",
            "SARVAM_ASR_MODEL_ID": "sm",
        }
    )

    assert s.asr.backend == "hinglish"
    assert (s.asr.whisper_model_id, s.asr.hinglish_model_id) == ("w", "h")
    assert (s.asr.device, s.asr.compute_type) == ("cuda", "int8_float16")
    assert s.asr.initial_prompt == "Article 370"
    assert (s.asr.groq_key, s.asr.groq_model_id) == ("gk", "gm")
    assert (s.asr.sarvam_key, s.asr.sarvam_model_id) == ("sk", "sm")


def test_asr_settings_default_when_env_is_empty() -> None:
    s = Settings.from_env({})

    assert (s.asr.backend, s.asr.device, s.asr.compute_type) == ("local", "auto", "int8")
    assert s.asr.whisper_model_id is None and s.asr.initial_prompt is None


def test_asr_keys_stay_out_of_repr_and_dump_when_keys_set() -> None:
    s = Settings.from_env({"GROQ_API_KEY": "gk-secret", "SARVAM_API_KEY": "sk-secret"})

    assert "gk-secret" not in repr(s) and "sk-secret" not in repr(s)
    assert "gk-secret" not in str(s.model_dump()) and "sk-secret" not in str(s.model_dump())
