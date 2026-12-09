"""SRT and VTT writers. Caption text is untrusted, so it is sanitized and escaped here."""

import html
import unicodedata

from app.domain.segmentation import CaptionLine


def _clean_line(text: str) -> str:
    # Drop control and format chars: they can break cue structure or confuse players.
    kept = "".join(ch for ch in text if unicodedata.category(ch) not in ("Cc", "Cf"))
    # Escaping "<", ">" and "&" blocks markup injection. It also turns "-->" into "--&gt;",
    # so text can never forge a cue timing line.
    return html.escape(kept.strip(), quote=False)


def _cue_text(line: CaptionLine) -> list[str]:
    return [t for t in (_clean_line(x) for x in line.lines) if t]


def _stamp(seconds: float, sep: str) -> str:
    total_ms = round(seconds * 1000)
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _blocks(lines: list[CaptionLine], sep: str, numbered: bool) -> list[str]:
    blocks: list[str] = []
    for line in lines:
        text = _cue_text(line)
        if not text:
            continue
        timing = f"{_stamp(line.start, sep)} --> {_stamp(line.end, sep)}"
        head = [str(len(blocks) + 1), timing] if numbered else [timing]
        blocks.append("\n".join([*head, *text]))
    return blocks


def to_srt(lines: list[CaptionLine]) -> str:
    return "\n\n".join(_blocks(lines, ",", numbered=True)) + "\n"


def to_vtt(lines: list[CaptionLine]) -> str:
    return "WEBVTT\n\n" + "\n\n".join(_blocks(lines, ".", numbered=False)) + "\n"
