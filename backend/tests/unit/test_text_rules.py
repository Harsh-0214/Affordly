import pytest

from affordly.domain.text_rules import TextRule, match_text

GAMBLING = TextRule("paydirect", "gambling", "refund")


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("PAYDIRECT*LUCKY 123", "gambling"),
        ("POS PAYDIRECT", "gambling"),
        ("XPayDirectX", "gambling"),
        ("PÄYDIRÉCT", "gambling"),
        ("PAY DIRECT", None),
        ("PAYDIRECT REFUND", None),
        ("TIM HORTONS", None),
    ],
)
def test_text_is_found_anywhere(description: str, expected: str | None) -> None:
    assert match_text(description, [GAMBLING]) == expected


def test_accents_and_spaces_in_the_rule_do_not_matter() -> None:
    assert match_text("METRO  PLUS 12", [TextRule("  métro plus", "groceries")]) == "groceries"


def test_the_longest_text_wins_then_the_newest() -> None:
    newer, older = TextRule("lucky", "fun"), TextRule("quest", "travel")
    longer = TextRule("paydirect lucky", "giving")
    assert match_text("PAYDIRECT LUCKY QUEST", [newer, older, longer]) == "giving"
    assert match_text("LUCKY QUEST", [newer, older]) == "fun"
    assert match_text("LUCKY QUEST", [older, newer]) == "travel"


def test_wildcards_are_plain_text() -> None:
    assert match_text("50% OFF", [TextRule("50% off", "shopping")]) == "shopping"
    assert match_text("500 OFF", [TextRule("50% off", "shopping")]) is None
    assert match_text("A.B", [TextRule("a_b", "shopping")]) is None


def test_a_blank_rule_matches_nothing() -> None:
    assert match_text("ANYTHING", [TextRule(" ", "shopping")]) is None
