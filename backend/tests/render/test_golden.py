import json
from pathlib import Path

from app.domain.caption import Caption
from app.domain.segmentation import Limits, segment
from app.services.render.ass import escape_text, to_ass

GOLDEN = Path(__file__).parent.parent / "golden"


def render_golden(style_id: str) -> str:
    data = json.loads((GOLDEN / "caption_hinglish.json").read_text(encoding="utf-8"))
    data["segments"][0]["style_id"] = style_id
    caption = Caption.model_validate(data)
    return to_ass(caption, segment(caption, Limits(max_chars=14)))


def test_ass_when_default_preset_matches_golden() -> None:
    expected = (GOLDEN / "hinglish_default.ass").read_text(encoding="utf-8")

    assert render_golden("default") == expected


def test_ass_when_alternate_preset_matches_golden() -> None:
    expected = (GOLDEN / "hinglish_alternate.ass").read_text(encoding="utf-8")

    assert render_golden("alternate") == expected


def test_escape_when_override_tag_in_text_is_literal() -> None:
    joiner = "⁠"

    assert escape_text("{\\pos(0,0)}") == f"\\{{\\{joiner}pos(0,0)\\}}"
