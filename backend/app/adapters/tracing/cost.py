"""Cost from config-supplied prices. No price is hard-coded (CLAUDE.md §9)."""

from pydantic import BaseModel, ConfigDict, Field

_MTOK = 1_000_000


class Prices(BaseModel):
    """USD per million tokens, read from config."""

    model_config = ConfigDict(frozen=True)

    input_per_mtok: float = Field(ge=0)
    output_per_mtok: float = Field(ge=0)


def cost_usd(
    *,
    prices: Prices | None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    total: int | None = None,
) -> float | None:
    """Cost of a call. A plain total is priced at the higher price: an upper bound."""
    if prices is None:
        return None
    if tokens_in is not None or tokens_out is not None:
        return (
            (tokens_in or 0) * prices.input_per_mtok + (tokens_out or 0) * prices.output_per_mtok
        ) / _MTOK
    if total is None:
        return None
    return total * max(prices.input_per_mtok, prices.output_per_mtok) / _MTOK
