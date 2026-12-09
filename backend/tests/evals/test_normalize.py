from evals.normalize import normalize


def test_normalize_when_case_and_punctuation_differ() -> None:
    assert normalize("Hello, World!  Kya HAI?") == ["hello", "world", "kya", "hai"]


def test_normalize_when_text_has_apostrophe_or_hyphen() -> None:
    assert normalize("don't stop-start") == ["dont", "stop", "start"]


def test_normalize_when_text_is_empty() -> None:
    assert normalize("  ...  ") == []
