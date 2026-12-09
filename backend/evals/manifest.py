"""Test-set manifest: one entry per clip. Raw media stays outside git."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator


class ManifestError(ValueError):
    """Manifest file is invalid (missing license, source, bad language...)."""


class ClipEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    source: str
    license: str
    language: Literal["hi", "en", "hinglish"]
    duration_s: float
    # Keys: "roman" (all clips) and "devanagari" (only ~10 clips). Values: paths.
    script_refs: dict[Literal["roman", "devanagari"], str] = {}
    review_status: Literal["unreviewed", "reviewed"] = "unreviewed"

    @field_validator("id", "source", "license")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("duration_s")
    @classmethod
    def _positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("must be > 0")
        return value


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clips: list[ClipEntry]


def load_manifest(path: Path) -> Manifest:
    """Load and validate a manifest. Raise ManifestError naming the bad field."""
    try:
        manifest = Manifest.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ManifestError(_describe(exc)) from exc
    ids = [clip.id for clip in manifest.clips]
    if len(ids) != len(set(ids)):
        raise ManifestError("duplicate clip id")
    return manifest


def _describe(exc: json.JSONDecodeError | ValidationError) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
    return f"invalid JSON: {exc}"
