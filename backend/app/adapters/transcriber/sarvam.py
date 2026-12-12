"""Sarvam hosted ASR adapter (REST speech-to-text). Opt-in only.

API docs (checked 2026-12-09): https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe.md
- POST https://api.sarvam.ai/speech-to-text, multipart, header `api-subscription-key`.
- Form fields: file, model, mode, language_code (BCP-47, `unknown` = auto-detect),
  timestamp_granularity=word (docs say word needs model saaras:v4 and a supported mode).
- REST handles audio under 30 seconds. Longer audio needs the caller to chunk it
  (MediaTool.chunk_audio) or the Batch API. This adapter does not chunk.
- Words carry text/start/end only, so word confidence is 1.0 (no value is invented).
- Price differs between doc pages (tracker to-do): check the live pricing page before cost claims.
The model id comes from env SARVAM_ASR_MODEL_ID. The key comes from SARVAM_API_KEY.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from app.adapters.transcriber.faster_whisper import RawWord, repair_words
from app.adapters.transcriber.hosted import (
    HttpClient,
    HttpxClient,
    dict_list,
    number,
    require_opt_in,
    require_setting,
    text,
)
from app.config import AsrSettings
from app.domain.transcript import Lang, Transcript

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
LANGUAGE_CODES: Mapping[Lang, str] = {"hi": "hi-IN", "en": "en-IN", "auto-hinglish": "hi-IN"}


@dataclass
class SarvamTranscriber:
    http: HttpClient
    api_key: str = field(repr=False)
    model_id: str
    opted_in: bool
    mode: str = "transcribe"

    @classmethod
    def from_settings(
        cls, cfg: AsrSettings, opted_in: bool, http: HttpClient | None = None
    ) -> Self:
        return cls(
            http=http or HttpxClient(),
            api_key=require_setting(cfg.sarvam_key, "SARVAM_API_KEY"),
            model_id=require_setting(cfg.sarvam_model_id, "SARVAM_ASR_MODEL_ID"),
            opted_in=opted_in,
        )

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        require_opt_in(self.opted_in, "Sarvam")
        body = self.http.post_file(
            SARVAM_URL,
            headers={"api-subscription-key": self.api_key},
            fields=[
                ("model", self.model_id),
                ("mode", self.mode),
                ("language_code", LANGUAGE_CODES[language]),
                ("timestamp_granularity", "word"),
            ],
            file_field="file",
            file_path=wav,
        )
        raw = [
            RawWord(text(w.get("text")), number(w.get("start")), number(w.get("end")), 1.0)
            for w in dict_list(body.get("words"))
        ]
        if not raw:
            return Transcript(language=language, segments=[])
        segment = repair_words(raw, raw[0].start, raw[-1].end)
        return Transcript(language=language, segments=[segment])
