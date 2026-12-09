import pytest

from evals.wer import wer

VARIANTS = {"hai": {"hain", "he"}, "nahi": {"nahin", "nhi"}}


def test_wer_when_variant_spelling() -> None:
    assert wer(["ye", "nahi", "hai"], ["ye", "nhi", "hain"], VARIANTS) == 0.0


def test_wer_when_word_missing() -> None:
    assert wer(["a", "b", "c", "d"], ["a", "b", "d"], {}) == pytest.approx(0.25)


def test_wer_when_word_substituted_and_inserted() -> None:
    assert wer(["a", "b"], ["a", "x", "y"], {}) == pytest.approx(1.0)


def test_wer_when_reference_empty() -> None:
    assert wer([], [], {}) == 0.0
    assert wer([], ["a"], {}) == 1.0


def test_wer_when_variant_key_is_not_canonical_spelling() -> None:
    assert wer(["hain"], ["he"], VARIANTS) == 0.0


def test_load_variants_when_seed_file_read() -> None:
    from pathlib import Path

    from evals.wer import load_variants

    seed = Path(__file__).parents[3] / "docs" / "eval-reports" / "variants.json"
    variants = load_variants(seed)
    assert "hai" in variants["hai"] | {"hai"}
    assert len(variants) >= 25
    assert wer(["hai"], ["hain"], variants) == 0.0
