from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.adapters.transcriber.faster_whisper import (
    FasterWhisperTranscriber,
    RawSegment,
    RawWord,
)
from app.adapters.transcriber.hinglish import (
    HINGLISH_LICENSE_STATUS,
    HinglishWhisperTranscriber,
)
from app.config import AsrSettings, Settings


def asr(env: dict[str, str]) -> AsrSettings:
    return Settings.from_env(env).asr


@dataclass
class FakeModel:
    segments: list[RawSegment]
    seen: dict[str, object]

    def transcribe(
        self,
        audio: str,
        *,
        language: str | None,
        word_timestamps: bool,
        vad_filter: bool,
        condition_on_previous_text: bool,
        initial_prompt: str | None,
    ) -> tuple[Iterable[RawSegment], object]:
        self.seen.update(
            audio=audio,
            language=language,
            word_timestamps=word_timestamps,
            vad_filter=vad_filter,
            condition_on_previous_text=condition_on_previous_text,
            initial_prompt=initial_prompt,
        )
        return iter(self.segments), None


def word(text: str, start: float, end: float, p: float = 0.9) -> RawWord:
    return RawWord(word=text, start=start, end=end, probability=p)


def make(segments: list[RawSegment]) -> tuple[FasterWhisperTranscriber, dict[str, object]]:
    seen: dict[str, object] = {}
    model = FakeModel(segments, seen)
    return FasterWhisperTranscriber(model_factory=lambda: model), seen


def test_transcribe_when_language_hi_forces_hi_and_asks_word_timestamps() -> None:
    adapter, seen = make([])

    adapter.transcribe(Path("a.wav"), "hi")

    assert seen["language"] == "hi"
    assert seen["word_timestamps"] is True


def test_transcribe_when_words_returned_maps_text_time_and_conf() -> None:
    seg = RawSegment(
        start=0.0, end=1.0, words=[word(" kya", 0.0, 0.4, 0.8), word(" hai", 0.4, 1.0)]
    )
    adapter, _ = make([seg])

    result = adapter.transcribe(Path("a.wav"), "hi")

    words = result.segments[0].words
    assert [w.text for w in words] == ["kya", "hai"]
    assert words[0].conf == pytest.approx(0.8)
    assert result.language == "hi"


def test_transcribe_when_word_times_overlap_repairs_to_monotonic() -> None:
    seg = RawSegment(start=0.0, end=1.0, words=[word("a", 0.0, 0.6), word("b", 0.5, 0.5)])
    adapter, _ = make([seg])

    words = adapter.transcribe(Path("a.wav"), "en").segments[0].words

    assert words[0].end <= words[1].start
    assert all(w.start < w.end for w in words)


def test_transcribe_when_word_ends_after_segment_extends_segment() -> None:
    seg = RawSegment(start=0.0, end=1.0, words=[word("a", 0.0, 1.2)])
    adapter, _ = make([seg])

    assert adapter.transcribe(Path("a.wav"), "en").segments[0].end == pytest.approx(1.2)


def test_transcribe_when_blank_word_skips_it() -> None:
    seg = RawSegment(start=0.0, end=1.0, words=[word(" ", 0.0, 0.2), word("hi", 0.2, 0.5)])
    adapter, _ = make([seg])

    assert len(adapter.transcribe(Path("a.wav"), "en").segments[0].words) == 1


def test_transcribe_when_auto_hinglish_stock_model_forces_hi() -> None:
    adapter, seen = make([])

    result = adapter.transcribe(Path("a.wav"), "auto-hinglish")

    assert seen["language"] == "hi"
    assert result.language == "auto-hinglish"


def test_hinglish_transcribe_when_auto_hinglish_forces_en_for_roman_output() -> None:
    seen: dict[str, object] = {}
    model = FakeModel([], seen)
    adapter = HinglishWhisperTranscriber(model_factory=lambda: model)

    adapter.transcribe(Path("a.wav"), "auto-hinglish")

    assert seen["language"] == "en"


def test_hinglish_from_settings_when_model_id_missing_raises() -> None:
    with pytest.raises(ValueError, match="HINGLISH_ASR_MODEL_ID"):
        HinglishWhisperTranscriber.from_settings(asr({}))


def test_hinglish_license_when_not_verified_is_marked_to_verify() -> None:
    assert HINGLISH_LICENSE_STATUS.startswith("TO VERIFY")


def test_transcribe_when_called_filters_silence_and_stops_conditioning_on_previous_text() -> None:
    adapter, seen = make([])

    adapter.transcribe(Path("a.wav"), "hi")

    assert seen["vad_filter"] is True
    assert seen["condition_on_previous_text"] is False
    assert seen["initial_prompt"] is None


def test_transcribe_when_prompt_is_set_passes_it_as_initial_prompt() -> None:
    seen: dict[str, object] = {}
    model = FakeModel([], seen)
    adapter = FasterWhisperTranscriber(
        model_factory=lambda: model, initial_prompt="Article 370, Geneva Convention"
    )

    adapter.transcribe(Path("a.wav"), "hi")

    assert seen["initial_prompt"] == "Article 370, Geneva Convention"


def test_from_settings_reads_the_initial_prompt_when_env_has_one() -> None:
    adapter = FasterWhisperTranscriber.from_settings(
        asr({"WHISPER_MODEL_ID": "m", "WHISPER_INITIAL_PROMPT": "names here"})
    )

    assert adapter.initial_prompt == "names here"


def test_from_settings_loads_with_device_and_compute_type_when_env_sets_them() -> None:
    calls: list[tuple[str, str, str]] = []

    def loader(model_id: str, device: str, compute_type: str) -> FakeModel:
        calls.append((model_id, device, compute_type))
        return FakeModel([], {})

    adapter = FasterWhisperTranscriber.from_settings(
        asr(
            {
                "WHISPER_MODEL_ID": "m",
                "WHISPER_DEVICE": "cuda",
                "WHISPER_COMPUTE_TYPE": "int8_float16",
            }
        ),
        loader=loader,
    )
    adapter.transcribe(Path("a.wav"), "hi")

    assert calls == [("m", "cuda", "int8_float16")]


def test_from_settings_defaults_to_auto_device_and_int8_when_env_has_neither() -> None:
    calls: list[tuple[str, str, str]] = []

    def loader(model_id: str, device: str, compute_type: str) -> FakeModel:
        calls.append((model_id, device, compute_type))
        return FakeModel([], {})

    adapter = FasterWhisperTranscriber.from_settings(asr({"WHISPER_MODEL_ID": "m"}), loader=loader)
    adapter.transcribe(Path("a.wav"), "hi")

    assert calls == [("m", "auto", "int8")]
