import pytest

from app.adapters.transcriber.base import HostedAsrNotEnabledError
from evals.registry import UnknownModelError, build_model_entry

ENV = {
    "WHISPER_MODEL_ID": "some/model",
    "WHISPER_LICENSE": "MIT",
    "GROQ_API_KEY": "k",
    "GROQ_ASR_MODEL_ID": "m",
    "GROQ_COST_PER_MIN_USD": "0.002",
    "SARVAM_API_KEY": "k",
    "SARVAM_ASR_MODEL_ID": "m",
}


def test_build_when_local_model_reads_license_from_env() -> None:
    entry = build_model_entry("whisper", ENV, allow_hosted=False)

    assert entry.license == "MIT"
    assert entry.cost_per_min_usd is None


def test_build_when_license_not_configured_marks_unverified() -> None:
    entry = build_model_entry("whisper", {"WHISPER_MODEL_ID": "x"}, allow_hosted=False)

    assert entry.license.startswith("unverified")


def test_build_when_hosted_without_flag_raises() -> None:
    with pytest.raises(HostedAsrNotEnabledError):
        build_model_entry("groq", ENV, allow_hosted=False)


def test_build_when_hosted_with_flag_reads_cost_from_env() -> None:
    entry = build_model_entry("groq", ENV, allow_hosted=True)

    assert entry.cost_per_min_usd == pytest.approx(0.002)


def test_build_when_sarvam_sets_chunk_limit_under_30s() -> None:
    entry = build_model_entry("sarvam", ENV, allow_hosted=True)

    assert entry.max_audio_s is not None and entry.max_audio_s < 30


def test_build_when_name_unknown_raises() -> None:
    with pytest.raises(UnknownModelError):
        build_model_entry("nope", ENV, allow_hosted=True)


def test_build_when_model_env_missing_raises() -> None:
    with pytest.raises(ValueError, match="WHISPER_MODEL_ID"):
        build_model_entry("whisper", {}, allow_hosted=False)
