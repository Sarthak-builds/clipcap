"""Output frame sizes for render (architecture §7.7)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Fit = Literal["pad", "crop"]


class Resolution(BaseModel):
    model_config = ConfigDict(frozen=True)

    width: int
    height: int


VERTICAL = Resolution(width=1080, height=1920)
LANDSCAPE = Resolution(width=1920, height=1080)
