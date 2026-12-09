from pathlib import Path

import pytest

from app.adapters.media import AudioChunk
from app.adapters.transcriber.base import FakeTranscriber, HostedAsrNotEnabledError
from app.domain.transcript import Lang, Transcript, TranscriptSegment, TranscriptWord
from evals.manifest import ClipEntry, Manifest
from evals.registry import ModelEntry
from evals.run_asr import NoReviewedClipsError, run_eval

VARIANTS = {"hai": {"hain"}}


def make_transcript(words: list[str], start: float = 0.0) -> Transcript:
    items = [
        TranscriptWord(text=w, start=start + i, end=start + i + 0.5) for i, w in enumerate(words)
    ]
    end = start + len(words)
    seg = TranscriptSegment(start=start, end=end, words=items)
    return Transcript(language="hi", segments=[seg])


class FakeMedia:
    def __init__(self, duration: float = 12.0) -> None:
        self.duration = duration
        self.chunk_calls = 0

    def extract_audio(self, src: Path, dst: Path) -> Path:
        return dst

    def probe_duration(self, path: Path) -> float:
        return self.duration

    def chunk_audio(
        self, wav: Path, out_dir: Path, max_s: float, overlap_s: float
    ) -> list[AudioChunk]:
        self.chunk_calls += 1
        half = self.duration / 2
        return [
            AudioChunk(out_dir / "c0.wav", 0.0, half),
            AudioChunk(out_dir / "c1.wav", half, self.duration),
        ]


class ChunkFake:
    """Returns one canned transcript per call, in order."""

    def __init__(self, transcripts: list[Transcript]) -> None:
        self._items = transcripts

    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        return self._items.pop(0)


class FailingTranscriber:
    def transcribe(self, wav: Path, language: Lang) -> Transcript:
        raise HostedAsrNotEnabledError("no")


def clip(clip_id: str, status: str = "reviewed", lang: str = "hi") -> ClipEntry:
    return ClipEntry.model_validate(
        {
            "id": clip_id, "source": "s", "license": "CC0", "language": lang,
            "duration_s": 10.0, "script_refs": {"roman": f"refs/{clip_id}.txt"},
            "review_status": status,
        }
    )  # fmt: skip


def setup(tmp_path: Path, ids: list[str], ref: str = "yeh hai theek") -> tuple[Path, Path]:
    (tmp_path / "refs").mkdir()
    clips = tmp_path / "clips"
    clips.mkdir()
    for i in ids:
        (tmp_path / "refs" / f"{i}.txt").write_text(ref, encoding="utf-8")
        (clips / f"{i}.mp4").write_bytes(b"x")
    return tmp_path, clips


def entry(t: object, cost: float | None = None, max_s: float | None = None) -> ModelEntry:
    return ModelEntry("m", t, "MIT", cost, max_s)  # type: ignore[arg-type]


def run(
    tmp_path: Path, manifest: Manifest, models: list[ModelEntry], media: FakeMedia | None = None
):
    base, clips = tmp_path, tmp_path / "clips"
    return run_eval(manifest, base, clips, models, media or FakeMedia(), VARIANTS, tmp_path / "w")


def test_run_eval_when_no_reviewed_clips_raises(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    manifest = Manifest(clips=[clip("a", "unreviewed")])

    with pytest.raises(NoReviewedClipsError):
        run(tmp_path, manifest, [entry(FakeTranscriber(make_transcript([])))])


def test_run_eval_when_variant_spelling_scores_zero_wer(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    fake = FakeTranscriber(make_transcript(["Yeh", "hain", "theek."]))

    [result] = run(tmp_path, Manifest(clips=[clip("a")]), [entry(fake)])

    assert result.scores[0].wer == 0.0


def test_run_eval_when_unreviewed_clip_present_skips_it(tmp_path: Path) -> None:
    setup(tmp_path, ["a", "b"])
    fake = FakeTranscriber(make_transcript(["yeh", "hai", "theek"]))
    manifest = Manifest(clips=[clip("a"), clip("b", "unreviewed")])

    [result] = run(tmp_path, manifest, [entry(fake)])

    assert [s.clip_id for s in result.scores] == ["a"]
    assert len(fake.calls) == 1


def test_run_eval_when_hinglish_clip_passes_auto_hinglish(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    fake = FakeTranscriber(make_transcript(["yeh"]))

    run(tmp_path, Manifest(clips=[clip("a", lang="hinglish")]), [entry(fake)])

    assert fake.calls[0][1] == "auto-hinglish"


def test_run_eval_when_price_configured_computes_cost(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    fake = FakeTranscriber(make_transcript(["yeh"]))

    [result] = run(tmp_path, Manifest(clips=[clip("a")]), [entry(fake, cost=0.5)], FakeMedia(60.0))

    assert result.scores[0].cost_usd == pytest.approx(0.5)


def test_run_eval_when_no_price_gives_no_cost(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    fake = FakeTranscriber(make_transcript(["yeh"]))

    [result] = run(tmp_path, Manifest(clips=[clip("a")]), [entry(fake)])

    assert result.scores[0].cost_usd is None


def test_run_eval_when_audio_over_limit_chunks_and_joins_words(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    parts = [make_transcript(["yeh", "hai"]), make_transcript(["theek"])]
    media = FakeMedia(40.0)

    [result] = run(
        tmp_path, Manifest(clips=[clip("a")]), [entry(ChunkFake(parts), max_s=30.0)], media
    )

    assert media.chunk_calls == 1
    assert result.scores[0].wer == 0.0


def test_run_eval_when_audio_within_limit_does_not_chunk(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])
    media = FakeMedia(20.0)

    run(
        tmp_path,
        Manifest(clips=[clip("a")]),
        [entry(FakeTranscriber(make_transcript([])), max_s=30.0)],
        media,
    )

    assert media.chunk_calls == 0


def test_run_eval_when_transcriber_fails_records_error_without_wer(tmp_path: Path) -> None:
    setup(tmp_path, ["a"])

    [result] = run(tmp_path, Manifest(clips=[clip("a")]), [entry(FailingTranscriber())])

    assert result.scores[0].wer is None
    assert result.scores[0].error == "no"
