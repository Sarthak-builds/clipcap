"""Caption style presets (FR-8). Values use the Caption JSON `styles` schema.

Montserrat is OFL-licensed and is not bundled. See spec 04 "Fonts".
"""

from pydantic import BaseModel, ConfigDict

from app.domain.caption import Style

DEFAULT_PRESET = "default"
ALTERNATE_PRESET = "alternate"

PRESETS: dict[str, Style] = {
    DEFAULT_PRESET: Style(
        font="Montserrat",
        size=72,
        color="#FFFFFF",
        outline="#000000",
        background=None,
        position="bottom",
        highlight="#FFD60A",
    ),  # fmt: skip
    ALTERNATE_PRESET: Style(
        font="Montserrat",
        size=64,
        color="#FFFFFF",
        outline="#000000",
        background="#000000A6",
        position="middle",
        highlight="#00E5FF",
    ),  # fmt: skip
}


class Finish(BaseModel):
    """Render-only values that `Style` does not hold yet (see spec 04, spec drift)."""

    model_config = ConfigDict(frozen=True)

    outline_width: int
    shadow: int
    bold: bool = True


_FALLBACK = Finish(outline_width=4, shadow=0)
FINISH: dict[str, Finish] = {
    DEFAULT_PRESET: Finish(outline_width=5, shadow=2),
    # With a background box, "outline" is the padding of the box.
    ALTERNATE_PRESET: Finish(outline_width=14, shadow=0),
}


def finish_for(style_id: str) -> Finish:
    return FINISH.get(style_id, _FALLBACK)
