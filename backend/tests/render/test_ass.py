import re

import pytest

from app.domain.caption import Caption, Segment, Style, Video, Word
from app.domain.segmentation import CaptionLine, Limits, segment
from app.services.render.ass import to_ass
from app.services.render.resolution import LANDSCAPE


def make_caption(texts: list[str], styles: dict[str, Style] | None = None) -> Caption:
    words = [
        Word(id=f"w{i}", text=t, start=i * 0.5, end=i * 0.5 + 0.4) for i, t in enumerate(texts)
    ]
    seg = Segment(id="s0", start=0.0, end=len(texts) * 0.5, words=words)
    return Caption(
        project_id="p", video=Video(path="v.mp4", duration_s=10), language="en",
        script="romanized", segments=[seg], styles=styles or {"default": Style()},
    )  # fmt: skip


def dialogue_text(ass: str) -> str:
    line = next(ln for ln in ass.splitlines() if ln.startswith("Dialogue:"))
    return line.split(",", 9)[9]


def render(texts: list[str], style: Style | None = None) -> str:
    c = make_caption(texts, {"default": style} if style else None)
    return to_ass(c, segment(c, Limits()))


def test_ass_when_text_has_braces_escapes_override() -> None:
    text = dialogue_text(render(["{\\pos(0,0)}hi", "}x"], Style(highlight=None)))

    assert "{" not in text.replace("\\{", "")
    assert "}" not in text.replace("\\}", "")
    assert "\\{" in text
    assert "\\}" in text


def test_ass_when_text_has_backslash_n_does_not_break_line() -> None:
    text = dialogue_text(render(["a\\Nb", "c"], Style(highlight=None)))

    assert "\\N" not in text


def test_ass_when_text_has_newline_keeps_one_dialogue() -> None:
    ass = render(["a\nb", "c"], Style(highlight=None))

    assert sum(1 for ln in ass.splitlines() if ln.startswith("Dialogue:")) == 1
    assert "a b" in dialogue_text(ass)


def test_ass_when_highlight_set_k_tags_sum_to_cue() -> None:
    ass = render(["one", "two", "three"], Style(highlight="#FFD60A"))

    ks = [int(k) for k in re.findall(r"\\k(\d+)", dialogue_text(ass))]
    assert len(ks) == 3
    assert sum(ks) == 140  # cue 0.0 s to 1.4 s


def test_ass_when_no_highlight_has_no_k_tags() -> None:
    assert "\\k" not in render(["one", "two"], Style(highlight=None))


def test_ass_when_highlight_set_primary_is_highlight_colour() -> None:
    ass = render(["one"], Style(color="#FFFFFF", highlight="#FF0000"))

    style = next(ln for ln in ass.splitlines() if ln.startswith("Style:"))
    fields = style.split(",")
    assert fields[3] == "&H000000FF"  # primary: highlight red, BGR
    assert fields[4] == "&H00FFFFFF"  # secondary: base colour


def test_ass_when_lines_wrap_joins_with_ass_break() -> None:
    c = make_caption(["aaaa", "bbbb", "cccc"])
    lines = segment(c, Limits(max_chars=9))

    text = dialogue_text(to_ass(c, lines))

    assert "\\N" in text


def test_ass_when_landscape_sets_play_resolution() -> None:
    c = make_caption(["a"])

    ass = to_ass(c, segment(c, Limits()), LANDSCAPE)

    assert "PlayResX: 1920" in ass
    assert "PlayResY: 1080" in ass


def test_style_when_color_invalid_rejected() -> None:
    with pytest.raises(ValueError, match="colour"):
        render(["a"], Style(color="red"))


def test_style_when_font_has_comma_rejected() -> None:
    with pytest.raises(ValueError, match="font"):
        render(["a"], Style(font="Evil,Name"))


def test_ass_when_lines_do_not_match_words_raises() -> None:
    c = make_caption(["a", "b"])
    bad = CaptionLine(start=0.0, end=0.4, lines=["zzz"], word_ids=["w0"])

    with pytest.raises(ValueError, match="line"):
        to_ass(c, [bad])


def test_ass_when_style_ids_collide_after_sanitising_names_stay_unique() -> None:
    c = make_caption(["a"], {"default": Style(), "a b": Style(), "a,b": Style()})

    names = [ln.split(":")[1].split(",")[0].strip() for ln in to_ass(c, []).splitlines()
             if ln.startswith("Style:")]  # fmt: skip

    assert len(set(names)) == 3
