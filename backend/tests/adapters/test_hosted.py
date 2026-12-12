from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from app.adapters.transcriber.base import HostedAsrNotEnabledError
from app.adapters.transcriber.groq import GroqTranscriber
from app.adapters.transcriber.sarvam import SarvamTranscriber
from app.config import Settings

type Json = Mapping[str, object]


class FakeHttp:
    """Records the request and returns a canned JSON body."""

    def __init__(self, body: Json) -> None:
        self.body = body
        self.requests: list[dict[str, object]] = []

    def post_file(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        fields: Sequence[tuple[str, str]],
        file_field: str,
        file_path: Path,
    ) -> Json:
        self.requests.append(
            {"url": url, "headers": dict(headers), "fields": list(fields), "file": file_path}
        )
        return self.body


@pytest.fixture
def wav(tmp_path: Path) -> Path:
    path = tmp_path / "a.wav"
    path.write_bytes(b"RIFF")
    return path


GROQ_BODY: Json = {
    "segments": [{"start": 0.0, "end": 1.0, "avg_logprob": -0.1}],
    "words": [
        {"word": "kya", "start": 0.0, "end": 0.4},
        {"word": "hai", "start": 0.4, "end": 1.0},
    ],
}
SARVAM_BODY: Json = {
    "transcript": "kya hai",
    "words": [
        {"text": "kya", "start": 0.0, "end": 0.4},
        {"text": "hai", "start": 0.4, "end": 1.0},
    ],
}


def groq(http: FakeHttp, opt_in: bool = True) -> GroqTranscriber:
    return GroqTranscriber(http=http, api_key="gsk-secret", model_id="m", opted_in=opt_in)


def sarvam(http: FakeHttp, opt_in: bool = True) -> SarvamTranscriber:
    return SarvamTranscriber(http=http, api_key="sv-secret", model_id="m", opted_in=opt_in)


def test_groq_transcribe_when_not_opted_in_raises_and_sends_nothing(wav: Path) -> None:
    http = FakeHttp(GROQ_BODY)

    with pytest.raises(HostedAsrNotEnabledError):
        groq(http, opt_in=False).transcribe(wav, "hi")

    assert http.requests == []


def test_sarvam_transcribe_when_not_opted_in_raises_and_sends_nothing(wav: Path) -> None:
    http = FakeHttp(SARVAM_BODY)

    with pytest.raises(HostedAsrNotEnabledError):
        sarvam(http, opt_in=False).transcribe(wav, "hi")

    assert http.requests == []


def test_groq_transcribe_when_opted_in_sends_word_granularity_and_maps_words(wav: Path) -> None:
    http = FakeHttp(GROQ_BODY)

    result = groq(http).transcribe(wav, "hi")

    req = http.requests[0]
    assert req["url"] == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert req["headers"] == {"Authorization": "Bearer gsk-secret"}
    assert ("timestamp_granularities[]", "word") in req["fields"]  # type: ignore[operator]
    assert ("response_format", "verbose_json") in req["fields"]  # type: ignore[operator]
    assert [w.text for w in result.segments[0].words] == ["kya", "hai"]


def test_groq_transcribe_when_file_over_limit_raises_before_upload(tmp_path: Path) -> None:
    big = tmp_path / "big.wav"
    big.write_bytes(b"x" * 20)
    http = FakeHttp(GROQ_BODY)
    adapter = GroqTranscriber(http=http, api_key="k", model_id="m", opted_in=True, max_bytes=10)

    with pytest.raises(ValueError, match="limit"):
        adapter.transcribe(big, "hi")

    assert http.requests == []


def test_sarvam_transcribe_when_opted_in_sends_key_header_and_maps_words(wav: Path) -> None:
    http = FakeHttp(SARVAM_BODY)

    result = sarvam(http).transcribe(wav, "hi")

    req = http.requests[0]
    assert req["url"] == "https://api.sarvam.ai/speech-to-text"
    assert req["headers"] == {"api-subscription-key": "sv-secret"}
    assert ("language_code", "hi-IN") in req["fields"]  # type: ignore[operator]
    assert ("timestamp_granularity", "word") in req["fields"]  # type: ignore[operator]
    assert [w.text for w in result.segments[0].words] == ["kya", "hai"]


def test_from_settings_when_key_missing_raises_without_leaking_values() -> None:
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        GroqTranscriber.from_settings(
            Settings.from_env({"GROQ_ASR_MODEL_ID": "m"}).asr, opted_in=True, http=FakeHttp({})
        )


def test_repr_when_adapter_built_hides_api_key() -> None:
    assert "gsk-secret" not in repr(groq(FakeHttp(GROQ_BODY)))
    assert "sv-secret" not in repr(sarvam(FakeHttp(SARVAM_BODY)))
