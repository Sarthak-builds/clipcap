"""Caption style presets (FR-8). Values use the Caption JSON `styles` schema.

Montserrat is OFL-licensed and is not bundled. See spec 04 "Fonts".
"""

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
        outline_width=5,
        shadow=2,
    ),  # fmt: skip
    ALTERNATE_PRESET: Style(
        font="Montserrat",
        size=64,
        color="#FFFFFF",
        outline="#000000",
        background="#000000A6",
        position="middle",
        highlight="#00E5FF",
        # With a background box, "outline" is the padding of the box.
        outline_width=14,
        shadow=0,
    ),  # fmt: skip
}
