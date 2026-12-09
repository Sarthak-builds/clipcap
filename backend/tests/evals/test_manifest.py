import json
from pathlib import Path

import pytest

from evals.manifest import ManifestError, load_manifest

CLIP: dict[str, object] = {
    "id": "c1",
    "source": "synthetic",
    "license": "CC0",
    "language": "hinglish",
    "duration_s": 42.5,
    "script_refs": {"roman": "refs/c1.roman.txt"},
    "review_status": "unreviewed",
}


def _write(tmp_path: Path, clip: dict[str, object]) -> Path:
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"clips": [clip]}), encoding="utf-8")
    return path


def test_manifest_when_license_missing_raises(tmp_path: Path) -> None:
    clip = {k: v for k, v in CLIP.items() if k != "license"}
    with pytest.raises(ManifestError, match="license"):
        load_manifest(_write(tmp_path, clip))


def test_manifest_when_source_missing_raises(tmp_path: Path) -> None:
    clip = {k: v for k, v in CLIP.items() if k != "source"}
    with pytest.raises(ManifestError, match="source"):
        load_manifest(_write(tmp_path, clip))


def test_manifest_when_license_blank_raises(tmp_path: Path) -> None:
    with pytest.raises(ManifestError, match="license"):
        load_manifest(_write(tmp_path, {**CLIP, "license": "  "}))


def test_manifest_when_valid_loads_clip(tmp_path: Path) -> None:
    manifest = load_manifest(_write(tmp_path, CLIP))
    assert manifest.clips[0].language == "hinglish"
    assert manifest.clips[0].review_status == "unreviewed"


def test_manifest_when_language_unknown_raises(tmp_path: Path) -> None:
    with pytest.raises(ManifestError, match="language"):
        load_manifest(_write(tmp_path, {**CLIP, "language": "fr"}))


def test_manifest_when_clip_ids_repeat_raises(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"clips": [CLIP, CLIP]}), encoding="utf-8")
    with pytest.raises(ManifestError, match="duplicate"):
        load_manifest(path)


def test_manifest_when_example_file_loads() -> None:
    example = Path(__file__).parents[3] / "docs" / "eval-reports" / "manifest.example.json"
    assert len(load_manifest(example).clips) >= 1
