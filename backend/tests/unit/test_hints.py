from datetime import date

import pytest

from affordly.domain.categories import Category
from affordly.domain.hints import Bought, SharedWord, shared_words, suggest_category

ONCE = [Bought(date(2026, 3, 4), -2_000)]


def monthly(cents: int, months: int = 3) -> list[Bought]:
    return [Bought(date(2026, 1 + n, 1), -cents) for n in range(months)]


@pytest.mark.parametrize(
    ("description", "guess"),
    [
        ("KABOB HUT 12", Category.DINING),
        ("HOUSE OF LAMPS", Category.DINING),
        ("OAKWOOD FARMS MARKET", Category.GROCERIES),
        ("KESTREL PROPERTIES INC", Category.HOUSING),
        ("LUMEN DENTAL", Category.HEALTH),
        ("KESTREL & CO", None),
        # Part of a longer word says nothing.
        ("BARNABY", None),
        # The words are about a person here, not a shop.
        ("INTERAC E-TRANSFER JOE BAR", None),
    ],
)
def test_loose_words_make_a_guess(description: str, guess: Category | None) -> None:
    assert suggest_category(description, ONCE) == guess


def test_the_same_large_amount_each_month_looks_like_rent() -> None:
    assert suggest_category("E-TRANSFER M SINGH", monthly(95_000)) is Category.HOUSING
    assert suggest_category("E-TRANSFER M SINGH", monthly(95_000, 2)) is None
    assert suggest_category("E-TRANSFER M SINGH", monthly(5_000)) is None
    changed = [*monthly(95_000), Bought(date(2026, 4, 1), -90_000)]
    assert suggest_category("E-TRANSFER M SINGH", changed) is None
    often = [*monthly(95_000), Bought(date(2026, 3, 9), -95_000)]
    assert suggest_category("E-TRANSFER M SINGH", often) is None


def test_a_word_in_front_of_many_names_is_offered_as_one_rule() -> None:
    names = ["PAYDIRECT*LUCKY", "PAYDIRECT*KESTREL", "PayDirect LUMEN", "KESTREL & CO"]
    assert shared_words(names) == [SharedWord("paydirect", 3)]
    assert shared_words(names[:2]) == []


def test_a_word_with_a_rule_is_not_offered_again() -> None:
    names = ["PAYDIRECT*LUCKY", "PAYDIRECT*KESTREL", "PAYDIRECT LUMEN"]
    assert shared_words(names, ["PayDirect"]) == []
    assert shared_words(names, ["coffee"]) == [SharedWord("paydirect", 3)]


def test_places_and_bank_words_are_not_offered() -> None:
    names = [f"INTERAC PURCHASE {name} TORONTO" for name in ("KESTREL", "LUMEN", "OAK")]
    assert shared_words(names) == []


def test_words_that_always_come_together_are_offered_once() -> None:
    names = [f"KESTREL ANNEX {name}" for name in ("ONE", "TWO", "SIX")]
    assert shared_words(names) == [SharedWord("annex", 3)]
