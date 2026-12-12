"""Hinglish fine-tune adapter: a faster-whisper-compatible (CTranslate2) fine-tune.

The model id comes from `Settings.asr.hinglish_model_id`. No id is hard-coded.

Candidate found by web search (NOT yet verified against its model card):
  Oriserve/Whisper-Hindi2Hinglish-Prime, CT2 conversion Hub84/faster-whisper-hinglish-prime.
  Third-party cards say Apache 2.0 and Romanized (Latin) output with language "en".
  Both are claims from downstream cards. Read the upstream card before use and before
  the report names a license. Until then the status below stays TO VERIFY.
"""

from collections.abc import Callable, Mapping

from app.adapters.transcriber.faster_whisper import (
    FasterWhisperTranscriber,
    WhisperModelLike,
)
from app.config import AsrSettings
from app.domain.transcript import Lang

HINGLISH_LICENSE_STATUS = "TO VERIFY from the model card of the chosen model id"
# Romanized Hinglish fine-tunes expect language "en" (per third-party card; TO VERIFY).
HINGLISH_LANGUAGE_MAP: Mapping[Lang, str] = {"hi": "hi", "en": "en", "auto-hinglish": "en"}


class HinglishWhisperTranscriber(FasterWhisperTranscriber):
    model_env_var = "HINGLISH_ASR_MODEL_ID"

    @staticmethod
    def model_id_of(cfg: AsrSettings) -> str | None:
        return cfg.hinglish_model_id

    def __init__(
        self,
        model_factory: Callable[[], WhisperModelLike],
        language_map: Mapping[Lang, str] = HINGLISH_LANGUAGE_MAP,
        initial_prompt: str | None = None,
    ) -> None:
        super().__init__(model_factory, language_map, initial_prompt)
