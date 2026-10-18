import pytest

from app.services.answer_check import answers_match


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("I'm tired.", "I'm tired."),
        ("  i'm TIRED  ", "I'm tired."),
        ("I’m tired!", "I'm tired."),
        ("He's   getting on my nerves", "He's getting on my nerves."),
        ("Ｉ'm tired", "I'm tired."),
        ("What's up", "What's up?"),
    ],
)
def test_typed_answers_ignore_case_spacing_punctuation_and_quote_style(
    typed: str, expected: str
) -> None:
    assert answers_match(typed, expected)


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("I'm tire", "I'm tired."),
        ("Im tired", "I'm tired."),
        ("", "I'm tired."),
        ("I am tired", "I'm tired."),
    ],
)
def test_typed_answers_must_otherwise_match_exactly(typed: str, expected: str) -> None:
    assert not answers_match(typed, expected)
