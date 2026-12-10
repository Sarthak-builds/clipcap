"""Real audio decode through faster-whisper + PyAV (needs the `asr` extra, no model download)."""

import math
import struct
import wave
from pathlib import Path

import pytest


@pytest.mark.integration
def test_decode_audio_returns_samples_when_av_and_faster_whisper_are_installed(
    tmp_path: Path,
) -> None:
    from faster_whisper.audio import decode_audio  # pyright: ignore[reportMissingTypeStubs]

    path = tmp_path / "tone.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        frames = (int(8000 * math.sin(i / 20)) for i in range(16000))
        w.writeframes(b"".join(struct.pack("<h", s) for s in frames))

    samples = decode_audio(str(path), sampling_rate=16000)

    assert len(samples) == 16000
