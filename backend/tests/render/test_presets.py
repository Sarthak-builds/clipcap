from app.domain.caption import Caption, Style, Video
from app.services.render.presets import ALTERNATE_PRESET, DEFAULT_PRESET, PRESETS


def test_presets_when_loaded_validate_as_caption_styles() -> None:
    c = Caption(
        project_id="p", video=Video(path="v.mp4", duration_s=1), language="en",
        script="romanized", segments=[], styles=dict(PRESETS),
    )  # fmt: skip

    restored = Caption.model_validate_json(c.model_dump_json())

    assert set(restored.styles) == {DEFAULT_PRESET, ALTERNATE_PRESET}
    assert all(isinstance(s, Style) for s in restored.styles.values())


def test_presets_when_compared_differ_in_look() -> None:
    a, b = PRESETS[DEFAULT_PRESET], PRESETS[ALTERNATE_PRESET]

    assert a.position != b.position
    assert a.background != b.background
    assert a.highlight != b.highlight
    assert a.font == b.font == "Montserrat"


def test_style_defaults_apply_when_finish_fields_missing() -> None:
    style = Style.model_validate({"font": "Inter"})

    assert (style.shadow, style.outline_width) == (0, 4)


def test_presets_hold_finish_values_when_loaded() -> None:
    assert (PRESETS[DEFAULT_PRESET].outline_width, PRESETS[DEFAULT_PRESET].shadow) == (5, 2)
    assert (PRESETS[ALTERNATE_PRESET].outline_width, PRESETS[ALTERNATE_PRESET].shadow) == (14, 0)
