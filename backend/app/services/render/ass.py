"""Caption JSON + caption lines -> ASS text (architecture §7.7).

Caption text is untrusted. It is escaped here so it cannot open an override block.
"""

import re
import unicodedata

from app.domain.caption import Caption, Style, Word
from app.domain.segmentation import CaptionLine
from app.services.render.presets import Finish, finish_for
from app.services.render.resolution import VERTICAL, Resolution

_HEX = re.compile(r"^#([0-9A-Fa-f]{6})([0-9A-Fa-f]{2})?$")
_NAME_BAD = re.compile(r"[^A-Za-z0-9_-]")
_WORD_JOINER = "\u2060"
_SHADOW_COLOUR = "&H80000000"
_ALIGNMENT = {"bottom": 2, "middle": 5, "top": 8}
_MARGIN_V = {"bottom": 0.12, "middle": 0.0, "top": 0.08}

_STYLE_FORMAT = (
    "Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, "
    "Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)
_EVENT_FORMAT = "Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"


def ass_colour(value: str) -> str:
    """`#RRGGBB` or `#RRGGBBAA` (AA = opacity) -> `&HAABBGGRR` (AA = transparency)."""
    m = _HEX.match(value)
    if m is None:
        raise ValueError(f"invalid colour {value!r}: use #RRGGBB or #RRGGBBAA")
    rgb, opacity = m.group(1), m.group(2)
    alpha = 255 - int(opacity, 16) if opacity else 0
    r, g, b = rgb[0:2], rgb[2:4], rgb[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def escape_text(text: str) -> str:
    """Make `text` literal inside an ASS Text field."""
    kept = "".join(
        " " if ch in "\r\n\t" else ch
        for ch in text
        if ch in "\r\n\t" or unicodedata.category(ch) not in ("Cc", "Cf")
    )
    # libass reads "\{" and "\}" as literal braces. A word joiner after "\" keeps
    # "\N", "\n" and "\h" from turning into line breaks or spaces.
    out = kept.replace("\\", "\\" + _WORD_JOINER).replace("{", "\\{").replace("}", "\\}")
    return " ".join(out.split())


def _stamp(seconds: float) -> str:
    cs = round(seconds * 100)
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def _style_names(styles: dict[str, Style]) -> dict[str, str]:
    names: dict[str, str] = {}
    for style_id in styles:
        base = _NAME_BAD.sub("_", style_id) or "style"
        name, n = base, 1
        while name in names.values():
            n += 1
            name = f"{base}_{n}"
        names[style_id] = name
    return names


def _style_line(name: str, style_id: str, s: Style, res: Resolution) -> str:
    if "," in s.font or any(unicodedata.category(c).startswith("C") for c in s.font):
        raise ValueError(f"invalid font name {s.font!r}")
    f: Finish = finish_for(style_id)
    base = ass_colour(s.color)
    primary = ass_colour(s.highlight) if s.highlight else base
    if s.background:
        border, outline, back = 3, ass_colour(s.background), _SHADOW_COLOUR
    else:
        border, outline, back = 1, ass_colour(s.outline), _SHADOW_COLOUR
    margin_v = round(_MARGIN_V[s.position] * res.height)
    margin_h = round(0.06 * res.width)
    bold = -1 if f.bold else 0
    return (
        f"Style: {name},{s.font},{s.size},{primary},{base},{outline},{back},"
        f"{bold},0,0,0,100,100,0,0,{border},{f.outline_width},{f.shadow},"
        f"{_ALIGNMENT[s.position]},{margin_h},{margin_h},{margin_v},1"
    )


def _words_of_line(line: CaptionLine, by_id: dict[str, Word]) -> list[list[Word]]:
    """Map each text line back to the words that built it."""
    rows: list[list[Word]] = []
    ids = iter(line.word_ids)
    for text in line.lines:
        row: list[Word] = []
        while " ".join(w.text for w in row) != text:
            wid = next(ids, None)
            if wid is None or len(" ".join(w.text for w in row)) > len(text):
                raise ValueError(f"caption line {text!r} does not match its words")
            row.append(by_id[wid])
        rows.append(row)
    return rows


def _karaoke(rows: list[list[Word]], start: float, end: float, with_k: bool) -> str:
    flat = [w for row in rows for w in row]
    bounds = [round((w.start - start) * 100) for w in flat] + [round((end - start) * 100)]
    k_of = {w.id: bounds[i + 1] - bounds[i] for i, w in enumerate(flat)}
    out_rows: list[str] = []
    for row in rows:
        parts = [(f"{{\\k{k_of[w.id]}}}" if with_k else "") + escape_text(w.text) for w in row]
        out_rows.append(" ".join(parts))
    return "\\N".join(out_rows)


def to_ass(caption: Caption, lines: list[CaptionLine], res: Resolution = VERTICAL) -> str:
    names = _style_names(caption.styles)
    by_id = {w.id: w for s in caption.segments for w in s.words}
    style_of = {w.id: s.style_id for s in caption.segments for w in s.words}
    out = [
        "[Script Info]", "ScriptType: v4.00+",
        f"PlayResX: {res.width}", f"PlayResY: {res.height}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "YCbCr Matrix: None",
        "", "[V4+ Styles]", f"Format: {_STYLE_FORMAT}",
    ]  # fmt: skip
    out += [_style_line(names[i], i, s, res) for i, s in caption.styles.items()]
    out += ["", "[Events]", f"Format: {_EVENT_FORMAT}"]
    for line in lines:
        style_id = style_of[line.word_ids[0]]
        highlight = caption.styles[style_id].highlight is not None
        text = _karaoke(_words_of_line(line, by_id), line.start, line.end, highlight)
        out.append(
            f"Dialogue: 0,{_stamp(line.start)},{_stamp(line.end)},{names[style_id]},,0,0,0,,{text}"
        )
    return "\n".join(out) + "\n"
