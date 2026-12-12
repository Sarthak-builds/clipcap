"""faster-whisper adapter: local ASR, int8, forced language, word timestamps.

Library: https://github.com/SYSTRAN/faster-whisper (optional extra `asr`, imported lazily).
Int8 keeps large models inside a 4 GB GPU (spec 01 concepts).
The model id comes from config (env), never from code.
"""

import importlib
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Self, cast

from app.domain.split import collapse_repeats, split_segment
from app.domain.transcript import Lang, Transcript, TranscriptSegment, TranscriptWord

MIN_WORD_S = 0.01
# Whisper has no "auto-hinglish" code. Hindi forced is the safe default for stock models.
DEFAULT_LANGUAGE_MAP: Mapping[Lang, str] = {"hi": "hi", "en": "en", "auto-hinglish": "hi"}


@dataclass(frozen=True)
class RawWord:
    word: str
    start: float
    end: float
    probability: float


@dataclass(frozen=True)
class RawSegment:
    start: float
    end: float
    words: list[RawWord] | None


class WhisperModelLike(Protocol):
    def transcribe(
        self,
        audio: str,
        *,
        language: str | None,
        word_timestamps: bool,
        vad_filter: bool,
        condition_on_previous_text: bool,
        initial_prompt: str | None,
    ) -> tuple[Iterable[RawSegment], object]: ...


def _register_cuda_dlls() -> None:
    """Windows: make the pip CUDA libraries (extra `gpu`) visible to CTranslate2.

    No-op elsewhere, and when the extra is not installed (CPU use, or system CUDA).
    """
    if os.name != "nt":
        return
    for pkg in ("nvidia.cublas", "nvidia.cudnn"):
        try:
            module = importlib.import_module(pkg)
        except ImportError:
            continue
        for base in list(getattr(module, "__path__", [])):
            dll_dir = os.path.join(str(base), "bin")
            if os.path.isdir(dll_dir):
                os.add_dll_directory(dll_dir)
                os.environ["PATH"] = dll_dir + os.pathsep + os.environ.get("PATH", "")


def load_whisper_model(model_id: str, device: str, compute_type: str) -> WhisperModelLike:
    """Build a real faster-whisper model. Fails with a clear message if the extra is missing."""
    _register_cuda_dlls()
    try:
        module = importlib.import_module("faster_whisper")
    except ImportError as exc:
        raise RuntimeError("faster-whisper missing: run `uv sync --extra asr`") from exc
    model_cls = cast(Callable[..., WhisperModelLike], module.WhisperModel)
    return model_cls(model_id, device=device, compute_type=compute_type)


def repair_words(words: list[RawWord], seg_start: float, seg_end: float) -> TranscriptSegment:
    """Build a valid segment. Whisper word times can overlap or have zero length.

    We nudge by at most a few ms so the Transcript invariants hold (FR-3). Text is untouched.
    """
    out: list[TranscriptWord] = []
    prev_end = seg_start
    for w in words:
        text = w.word.strip()
        if not text:
            continue
        start = max(w.start, prev_end)
        end = max(w.end, start + MIN_WORD_S)
        out.append(TranscriptWord(text=text, start=start, end=end, conf=w.probability))
        prev_end = end
    return TranscriptSegment(start=seg_start, end=max(seg_end, prev_end), words=out)


class FasterWhisperTranscriber:
    model_env_var = "WHISPER_MODEL_ID"

    def __init__(
        self,
        model_factory: Callable[[], WhisperModelLike],
        language_map: Mapping[Lang, str] = DEFAULT_LANGUAGE_MAP,
        initial_prompt: str | None = None,
    ) -> None:
        self._factory = model_factory
        self._model: WhisperModelLike | None = None
        self._language_map = language_map
        # Optional vocabulary hint: names, numbers and terms the speech is likely to contain.
        self.initial_prompt = initial_prompt

    @classmethod
    def from_env(
        cls,
        env: Mapping[str, str] | None = None,
        device: str = "auto",
        loader: Callable[[str, str, str], WhisperModelLike] | None = None,
    ) -> Self:
        """WHISPER_DEVICE (auto|cpu|cuda) and WHISPER_COMPUTE_TYPE (int8, int8_float16, ...)."""
        source = os.environ if env is None else env
        model_id = source.get(cls.model_env_var)
        if not model_id:
            raise ValueError(f"{cls.model_env_var} is not set")
        chosen_device = source.get("WHISPER_DEVICE") or device
        compute_type = source.get("WHISPER_COMPUTE_TYPE") or "int8"
        load = loader or load_whisper_model
        prompt = source.get("WHISPER_INITIAL_PROMPT") or None
        return cls(lambda: load(model_id, chosen_device, compute_type), initial_prompt=prompt)

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        if self._model is None:
            self._model = self._factory()
        # VAD drops silence and noise-only stretches. Off conditioning stops one bad line
        # from poisoning the next and stops repeated text (research: docs/research).
        segments, _info = self._model.transcribe(
            str(wav),
            language=self._language_map[language],
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt=self.initial_prompt,
        )
        repaired = (collapse_repeats(repair_words(s.words or [], s.start, s.end)) for s in segments)
        out = [piece for seg in repaired for piece in split_segment(seg)]
        return Transcript(language=language, segments=out)
