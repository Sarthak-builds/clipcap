"""Model registry: build ASR adapters by name from env config (ADR 0004).

Local models are the default. Hosted models need `allow_hosted=True` (CLI `--allow-hosted`).
Prices and licenses come from env, never from code: `<NAME>_COST_PER_MIN_USD`, `<NAME>_LICENSE`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.adapters.transcriber.base import HostedAsrNotEnabledError, Transcriber
from app.adapters.transcriber.faster_whisper import FasterWhisperTranscriber
from app.adapters.transcriber.groq import GroqTranscriber
from app.adapters.transcriber.hinglish import HinglishWhisperTranscriber
from app.adapters.transcriber.sarvam import SarvamTranscriber
from app.config import Settings


@dataclass(frozen=True)
class ModelEntry:
    name: str
    transcriber: Transcriber
    license: str
    cost_per_min_usd: float | None = None  # from config; None when not configured
    max_audio_s: float | None = None  # chunk longer audio (Sarvam REST: 30 s)


LOCAL_MODELS = ("whisper", "hinglish")
HOSTED_MODELS = ("groq", "sarvam")
# Sarvam REST takes audio under 30 s (adapter docs). Longer clips are chunked by the harness.
SARVAM_MAX_AUDIO_S = 29.0
UNVERIFIED = "unverified: read the model card"


class UnknownModelError(ValueError):
    """Model name is not in the registry."""


def _cost(env: Mapping[str, str], name: str) -> float | None:
    raw = env.get(f"{name.upper()}_COST_PER_MIN_USD")
    return float(raw) if raw else None


def _license(env: Mapping[str, str], name: str) -> str:
    return env.get(f"{name.upper()}_LICENSE") or UNVERIFIED


def build_model_entry(name: str, env: Mapping[str, str], allow_hosted: bool) -> ModelEntry:
    if name in HOSTED_MODELS and not allow_hosted:
        raise HostedAsrNotEnabledError(
            f"{name} sends audio to a third party. Pass --allow-hosted to opt in."
        )
    lic, cost = _license(env, name), _cost(env, name)
    asr = Settings.from_env(env).asr
    if name == "whisper":
        return ModelEntry(name, FasterWhisperTranscriber.from_settings(asr), lic, cost)
    if name == "hinglish":
        return ModelEntry(name, HinglishWhisperTranscriber.from_settings(asr), lic, cost)
    if name == "groq":
        return ModelEntry(name, GroqTranscriber.from_settings(asr, opted_in=True), lic, cost)
    if name == "sarvam":
        adapter = SarvamTranscriber.from_settings(asr, opted_in=True)
        return ModelEntry(name, adapter, lic, cost, SARVAM_MAX_AUDIO_S)
    known = ", ".join((*LOCAL_MODELS, *HOSTED_MODELS))
    raise UnknownModelError(f"unknown model {name!r}; known: {known}")


def build_model_entries(
    names: Sequence[str], env: Mapping[str, str], allow_hosted: bool
) -> list[ModelEntry]:
    return [build_model_entry(n, env, allow_hosted) for n in names]
