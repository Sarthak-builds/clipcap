import json
from collections import Counter
from pathlib import Path

import pytest

from evals.failure_suite.schema import CATEGORIES, CaseSchemaError, load_cases


def test_load_cases_returns_5_cases_in_each_of_8_categories() -> None:
    cases = load_cases()
    counts = Counter(c.category for c in cases)
    assert len(cases) == 40
    assert set(counts) == set(CATEGORIES)
    assert set(counts.values()) == {5}
    assert len({c.id for c in cases}) == 40


def test_load_cases_when_schema_invalid_raises(tmp_path: Path) -> None:
    (tmp_path / "bad.json").write_text(json.dumps([{"id": "x"}]), encoding="utf-8")
    with pytest.raises(CaseSchemaError):
        load_cases(tmp_path)
