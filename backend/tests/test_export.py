import re

from app.domain.segmentation import CaptionLine
from app.services.export import to_srt, to_vtt


def _line(start: float, end: float, *lines: str) -> CaptionLine:
    return CaptionLine(start=start, end=end, lines=list(lines), word_ids=[])


LINES = [_line(0.0, 1.5, "namaste dosto"), _line(3723.25, 3725.0, "kaise ho", "aap sab")]

_TIME = r"(\d\d):(\d\d):(\d\d)[,.](\d\d\d)"


def _secs(m: tuple[str, ...]) -> float:
    h, mi, s, ms = (int(x) for x in m)
    return h * 3600 + mi * 60 + s + ms / 1000


def _parse(text: str, sep: str) -> list[tuple[float, float, list[str]]]:
    """Tiny independent parser: cue blocks split on blank lines."""
    cues: list[tuple[float, float, list[str]]] = []
    for block in re.split(r"\n\n+", text.strip()):
        rows = block.split("\n")
        idx = next(i for i, r in enumerate(rows) if "-->" in r)
        m = re.fullmatch(rf"{_TIME} --> {_TIME}", rows[idx].replace(sep, "."))
        if m is None:
            continue
        g = m.groups()
        cues.append((_secs(g[:4]), _secs(g[4:]), rows[idx + 1 :]))
    return cues


def test_srt_when_two_lines_has_index_and_arrow() -> None:
    out = to_srt(LINES)
    assert out.startswith("1\n00:00:00,000 --> 00:00:01,500\nnamaste dosto\n\n2\n")
    assert "01:02:03,250 --> 01:02:05,000\nkaise ho\naap sab\n" in out


def test_srt_when_round_tripped_keeps_times_and_text() -> None:
    cues = _parse(to_srt(LINES), ",")
    assert cues == [(0.0, 1.5, ["namaste dosto"]), (3723.25, 3725.0, ["kaise ho", "aap sab"])]


def test_vtt_when_exported_has_header_and_dot_millis() -> None:
    out = to_vtt(LINES)
    assert out.startswith("WEBVTT\n\n")
    assert "00:00:00.000 --> 00:00:01.500" in out


def test_vtt_when_round_tripped_keeps_times_and_text() -> None:
    cues = _parse(to_vtt(LINES).removeprefix("WEBVTT\n\n"), ".")
    assert cues == [(0.0, 1.5, ["namaste dosto"]), (3723.25, 3725.0, ["kaise ho", "aap sab"])]


def test_export_when_text_has_markup_escapes_it() -> None:
    hostile = [_line(0.0, 1.0, "<b>hi</b> & <script>")]
    for out in (to_srt(hostile), to_vtt(hostile)):
        assert "<b>" not in out and "<script>" not in out
        assert "&lt;b&gt;hi&lt;/b&gt; &amp; &lt;script&gt;" in out


def test_export_when_text_has_arrow_cannot_forge_cue() -> None:
    hostile = [_line(0.0, 1.0, "a --> b")]
    for out in (to_srt(hostile), to_vtt(hostile)):
        assert out.count("-->") == 1


def test_export_when_text_has_blank_line_or_control_chars_stays_one_cue() -> None:
    hostile = [_line(0.0, 1.0, "one", "", "tw\x00o\x1b", "   ")]
    for out in (to_srt(hostile), to_vtt(hostile)):
        assert "\n\n\n" not in out
        assert "\x00" not in out and "\x1b" not in out
        assert (
            len(_parse(out.removeprefix("WEBVTT\n\n"), "." if out.startswith("WEBVTT") else ","))
            == 1
        )


def test_export_when_cue_text_empty_skips_cue_and_renumbers() -> None:
    mixed = [_line(0.0, 1.0, "  "), _line(1.0, 2.0, "ok")]
    assert to_srt(mixed).startswith("1\n00:00:01,000")
