"""Groq hosted ASR adapter (OpenAI-compatible transcription endpoint). Opt-in only.

API docs (checked 2026-12-09): https://console.groq.com/docs/speech-to-text
- POST https://api.groq.com/openai/v1/audio/transcriptions, `Authorization: Bearer <key>`.
- Form fields: file, model, language (ISO-639-1), response_format=verbose_json,
  timestamp_granularities[]=word (needs verbose_json).
- Upload limit 25 MB (free tier), 100 MB (dev tier). Word entries carry word/start/end only,
  so per-word confidence is a segment-level proxy: exp(avg_logprob), else 1.0.
The model id comes from env GROQ_ASR_MODEL_ID. The key comes from GROQ_API_KEY.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from app.adapters.transcriber.faster_whisper import DEFAULT_LANGUAGE_MAP, RawWord, repair_words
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
from app.domain.transcript import Lang, Transcript, TranscriptSegment

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_FREE_TIER_BYTES = 25 * 1024 * 1024


@dataclass
class GroqTranscriber:
    http: HttpClient
    api_key: str = field(repr=False)
    model_id: str
    opted_in: bool
    max_bytes: int = GROQ_FREE_TIER_BYTES

    @classmethod
    def from_settings(
        cls, cfg: AsrSettings, opted_in: bool, http: HttpClient | None = None
    ) -> Self:
        return cls(
            http=http or HttpxClient(),
            api_key=require_setting(cfg.groq_key, "GROQ_API_KEY"),
            model_id=require_setting(cfg.groq_model_id, "GROQ_ASR_MODEL_ID"),
            opted_in=opted_in,
        )

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        require_opt_in(self.opted_in, "Groq")
        if wav.stat().st_size > self.max_bytes:
            raise ValueError(f"audio is over the Groq upload limit of {self.max_bytes} bytes")
        body = self.http.post_file(
            GROQ_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            fields=[
                ("model", self.model_id),
                ("language", DEFAULT_LANGUAGE_MAP[language]),
                ("response_format", "verbose_json"),
                ("timestamp_granularities[]", "word"),
                ("timestamp_granularities[]", "segment"),
            ],
            file_field="file",
            file_path=wav,
        )
        return _to_transcript(body, language)


def _to_transcript(body: Mapping[str, object], language: Lang) -> Transcript:
    words = dict_list(body.get("words"))
    segments: list[TranscriptSegment] = []
    for seg in dict_list(body.get("segments")):
        start, end = number(seg.get("start")), number(seg.get("end"))
        conf = math.exp(min(0.0, number(seg.get("avg_logprob"), 0.0)))
        raw = [
            RawWord(text(w.get("word")), number(w.get("start")), number(w.get("end")), conf)
            for w in words
            if start <= number(w.get("start")) < end
        ]
        segments.append(repair_words(raw, start, end))
    return Transcript(language=language, segments=segments)
