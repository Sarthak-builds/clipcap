"""Pick the Transcriber from env (ADR 0004). The hosted opt-in is checked here, first.

`CLIPFORGE_ASR` is one of `local` (default), `hinglish`, `groq`, `sarvam`.
A hosted choice without the project's opt-in fails before any key is read or audio is sent.
"""

from collections.abc import Mapping

from app.adapters.transcriber.base import HostedAsrNotEnabledError, Transcriber
from app.adapters.transcriber.faster_whisper import FasterWhisperTranscriber
from app.adapters.transcriber.groq import GroqTranscriber
from app.adapters.transcriber.hinglish import HinglishWhisperTranscriber
from app.adapters.transcriber.hosted import HttpClient
from app.adapters.transcriber.sarvam import SarvamTranscriber

HOSTED = ("groq", "sarvam")
LOCAL = ("local", "hinglish")


def build_transcriber(
    env: Mapping[str, str], hosted_opt_in: bool, http: HttpClient | None = None
) -> Transcriber:
    name = env.get("CLIPFORGE_ASR", "local").strip().lower()
    if name in HOSTED and not hosted_opt_in:
        raise HostedAsrNotEnabledError(
            f"ASR backend {name!r} sends audio to a third party. "
            "Enable hosted ASR for this project first."
        )
    match name:
        case "local":
            return FasterWhisperTranscriber.from_env(env)
        case "hinglish":
            return HinglishWhisperTranscriber.from_env(env)
        case "groq":
            return GroqTranscriber.from_env(env, hosted_opt_in, http)
        case "sarvam":
            return SarvamTranscriber.from_env(env, hosted_opt_in, http)
        case _:
            raise ValueError(
                f"unknown ASR backend {name!r}: use one of local, hinglish, groq, sarvam"
            )
