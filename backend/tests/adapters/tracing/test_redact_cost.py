from app.adapters.tracing.cost import Prices, cost_usd
from app.adapters.tracing.redact import REDACTED, redact


def test_redact_when_secret_key_masks_value() -> None:
    out = redact({"api_key": "abc", "step": "asr", "nested": {"Authorization": "Bearer x"}})
    assert out == {"api_key": REDACTED, "step": "asr", "nested": {"Authorization": REDACTED}}


def test_redact_when_value_looks_like_token_masks_value() -> None:
    out = redact(
        {"note": "key sk-ant-abcdefghijklmnop1234 used", "list": ["pk-lf-1234567890abcdef"]}
    )
    assert out == {"note": f"key {REDACTED} used", "list": [REDACTED]}


def test_cost_when_prices_set_multiplies_per_million() -> None:
    prices = Prices(input_per_mtok=3.0, output_per_mtok=15.0)
    assert cost_usd(tokens_in=1_000_000, tokens_out=200_000, prices=prices) == 6.0


def test_cost_when_only_total_uses_higher_price_as_upper_bound() -> None:
    prices = Prices(input_per_mtok=3.0, output_per_mtok=15.0)
    assert cost_usd(total=100_000, prices=prices) == 1.5


def test_cost_when_prices_missing_returns_none() -> None:
    assert cost_usd(total=100, prices=None) is None
