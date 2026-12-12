from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from app.adapters.transcriber.base import HostedAsrNotEnabledError
from app.adapters.transcriber.factory import build_transcriber
from app.adapters.transcriber.faster_whisper import FasterWhisperTranscriber
from app.adapters.transcriber.groq import GroqTranscriber
from app.adapters.transcriber.hosted import Json
from app.adapters.transcriber.sarvam import SarvamTranscriber
from app.config import AsrSettings, Settings


def asr(env: dict[str, str]) -> AsrSettings:
    return Settings.from_env(env).asr


HOSTED_ENV = {
    "CLIPCAP_ASR": "groq",
    "GROQ_API_KEY": "k",
    "GROQ_ASR_MODEL_ID": "m",
}


class NoHttp:
    def post_file(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        fields: Sequence[tuple[str, str]],
        file_field: str,
        file_path: Path,
    ) -> Json:
        raise AssertionError("no audio may leave the machine")


def test_factory_rejects_hosted_when_not_opted_in() -> None:
    with pytest.raises(HostedAsrNotEnabledError, match="groq"):
        build_transcriber(asr(HOSTED_ENV), hosted_opt_in=False, http=NoHttp())


def test_factory_builds_hosted_when_opted_in() -> None:
    t = build_transcriber(asr(HOSTED_ENV), hosted_opt_in=True, http=NoHttp())

    assert isinstance(t, GroqTranscriber)
    assert t.opted_in is True


def test_factory_builds_sarvam_when_opted_in() -> None:
    env = {"CLIPCAP_ASR": "sarvam", "SARVAM_API_KEY": "k", "SARVAM_ASR_MODEL_ID": "m"}

    assert isinstance(build_transcriber(asr(env), True, http=NoHttp()), SarvamTranscriber)


def test_factory_builds_local_when_asr_unset() -> None:
    t = build_transcriber(asr({"WHISPER_MODEL_ID": "m"}), hosted_opt_in=False)

    assert isinstance(t, FasterWhisperTranscriber)


def test_factory_ignores_opt_in_when_local() -> None:
    t = build_transcriber(asr({"WHISPER_MODEL_ID": "m"}), hosted_opt_in=True)

    assert isinstance(t, FasterWhisperTranscriber)


def test_factory_raises_when_asr_name_unknown() -> None:
    with pytest.raises(ValueError, match="unknown"):
        build_transcriber(asr({"CLIPCAP_ASR": "nope"}), hosted_opt_in=False)
