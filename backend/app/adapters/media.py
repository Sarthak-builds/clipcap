"""MediaTool: audio extraction, probing and silence-aware chunking (architecture §7.1)."""

import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

SAMPLE_RATE = 16_000
_SILENCE_START = re.compile(r"silence_start:\s*(-?[\d.]+)")
_SILENCE_END = re.compile(r"silence_end:\s*(-?[\d.]+)")


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class AudioChunk:
    path: Path
    start: float
    end: float


class CommandRunner(Protocol):
    def run(self, args: Sequence[str]) -> CommandResult: ...


class MediaTool(Protocol):
    def extract_audio(self, src: Path, dst: Path) -> Path: ...

    def probe_duration(self, path: Path) -> float: ...

    def chunk_audio(
        self, wav: Path, out_dir: Path, max_s: float, overlap_s: float
    ) -> list[AudioChunk]: ...


class SubprocessRunner:
    """Runs a command without a shell. Arguments are never built from transcript text."""

    def run(self, args: Sequence[str]) -> CommandResult:
        proc = subprocess.run(  # noqa: S603
            list(args), capture_output=True, text=True, check=False
        )
        return CommandResult(proc.returncode, proc.stdout, proc.stderr)


def parse_silences(stderr: str) -> list[tuple[float, float]]:
    """Read (start, end) pairs from ffmpeg `silencedetect` log output."""
    silences: list[tuple[float, float]] = []
    start: float | None = None
    for line in stderr.splitlines():
        if m := _SILENCE_START.search(line):
            start = float(m.group(1))
        elif (m := _SILENCE_END.search(line)) and start is not None:
            silences.append((start, float(m.group(1))))
            start = None
    return silences


def plan_chunks(
    duration: float, silences: list[tuple[float, float]], max_s: float, overlap_s: float
) -> list[tuple[float, float]]:
    """Split [0, duration] into windows <= max_s, cutting at silence midpoints.

    Why overlap: a word cut at the boundary appears whole in one of the two chunks.
    Why the half-window floor: avoids tiny chunks that waste an ASR call.
    """
    chunks: list[tuple[float, float]] = []
    pos = 0.0
    while duration - pos > max_s:
        limit = pos + max_s
        mids = [(s + e) / 2 for s, e in silences]
        usable = [m for m in mids if pos + max_s / 2 < m <= limit]
        cut = max(usable) if usable else limit
        chunks.append((pos, cut))
        pos = cut - overlap_s
    chunks.append((pos, duration))
    return chunks


class FfmpegMediaTool:
    def __init__(self, runner: CommandRunner, silence_db: float = -35.0) -> None:
        self._runner = runner
        self._silence_db = silence_db

    def _run(self, args: Sequence[str]) -> CommandResult:
        result = self._runner.run(args)
        if result.returncode != 0:
            raise RuntimeError(f"{args[0]} failed: {result.stderr.strip()}")
        return result

    def extract_audio(self, src: Path, dst: Path) -> Path:
        self._run(
            [
                "ffmpeg", "-y", "-i", str(src), "-vn",
                "-ac", "1", "-ar", str(SAMPLE_RATE),
                "-af", "loudnorm", "-c:a", "pcm_s16le", str(dst),
            ]
        )  # fmt: skip
        return dst

    def probe_duration(self, path: Path) -> float:
        result = self._run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ]
        )  # fmt: skip
        return float(result.stdout.strip())

    def chunk_audio(
        self, wav: Path, out_dir: Path, max_s: float, overlap_s: float
    ) -> list[AudioChunk]:
        duration = self.probe_duration(wav)
        silences: list[tuple[float, float]] = []
        if duration > max_s:
            detect = self._run(
                [
                    "ffmpeg", "-i", str(wav),
                    "-af", f"silencedetect=noise={self._silence_db}dB:d=0.3",
                    "-f", "null", "-",
                ]
            )  # fmt: skip
            silences = parse_silences(detect.stderr)
        out_dir.mkdir(parents=True, exist_ok=True)
        chunks: list[AudioChunk] = []
        for i, (start, end) in enumerate(plan_chunks(duration, silences, max_s, overlap_s)):
            path = out_dir / f"chunk_{i:03d}.wav"
            self._run(
                [
                    "ffmpeg", "-y", "-i", str(wav), "-ss", f"{start:.3f}",
                    "-t", f"{end - start:.3f}", "-c:a", "pcm_s16le", str(path),
                ]
            )  # fmt: skip
            chunks.append(AudioChunk(path, start, end))
        return chunks
