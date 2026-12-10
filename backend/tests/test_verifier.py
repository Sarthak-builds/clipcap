from app.domain.caption import GlossaryEntry, Segment, Word
from app.domain.verifier import verify


def _seg(texts: list[str], *, sid: str = "s0", shift: float = 0.0) -> Segment:
    words = [
        Word(id=f"{sid}_{i}", text=t, start=i + shift, end=i + 0.9 + shift)
        for i, t in enumerate(texts)
    ]
    return Segment(id=sid, start=0.0, end=len(texts) + 1.0, words=words)


def test_verify_when_only_spelling_changes_accepts() -> None:
    result = verify(_seg(["kya", "hal", "hai"]), _seg(["kya", "haal", "hai"]), [])
    assert result.ok
    assert result.violations == ()


def test_verify_when_word_count_changes_rejects() -> None:
    result = verify(_seg(["kya", "hal", "hai"]), _seg(["kya", "hal"]), [])
    assert not result.ok
    assert "word_count" in result.violations


def test_verify_when_timing_changes_rejects() -> None:
    result = verify(_seg(["kya", "hal"]), _seg(["kya", "hal"], shift=0.05), [])
    assert not result.ok
    assert "timing" in result.violations


def test_verify_when_word_id_changes_rejects() -> None:
    before = _seg(["kya", "hal"])
    after = _seg(["kya", "hal"], sid="other")
    assert "timing" in verify(before, after, []).violations


def test_verify_when_glossary_term_lost_rejects() -> None:
    glossary = [GlossaryEntry(term="ClipCap")]
    result = verify(_seg(["use", "ClipCap", "now"]), _seg(["use", "clip", "now"]), glossary)
    assert not result.ok
    assert "glossary" in result.violations


def test_verify_when_glossary_variant_normalised_accepts() -> None:
    glossary = [GlossaryEntry(term="ClipCap", variants=["clip forge", "clipforj"])]
    result = verify(_seg(["use", "clipforj", "now"]), _seg(["use", "ClipCap", "now"]), glossary)
    assert result.ok


def test_verify_when_glossary_term_kept_with_punctuation_accepts() -> None:
    glossary = [GlossaryEntry(term="ClipCap")]
    result = verify(_seg(["use", "ClipCap,", "now"]), _seg(["use", "ClipCap,", "now"]), glossary)
    assert result.ok


def test_verify_when_100_segments_change_count_or_timing_rejects_every_one() -> None:
    rejected = 0
    for n in range(100):
        before = _seg(["a", "b", "c"], sid=f"s{n}")
        after = (
            _seg(["a", "b"], sid=f"s{n}")
            if n % 2
            else _seg(["a", "b", "c"], sid=f"s{n}", shift=0.1)
        )
        rejected += not verify(before, after, []).ok
    assert rejected == 100


def test_verify_when_romanized_target_still_has_devanagari_rejects() -> None:
    result = verify(_seg(["kya", "hal"]), _seg(["kya", "हाल"]), [], "romanized")
    assert not result.ok
    assert "script" in result.violations


def test_verify_when_devanagari_target_has_devanagari_accepts() -> None:
    result = verify(_seg(["kya", "hal"]), _seg(["क्या", "हाल"]), [], "devanagari")
    assert result.ok
