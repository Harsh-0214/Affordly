import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.claims import amounts_in, is_used, unsupported
from affordly.domain.facts import Fact, FactKind, fact_text, fill_in
from affordly.domain.money import format_cents

FACTS = [
    Fact("free", FactKind.MONEY, 124_950, "free now"),
    Fact("short", FactKind.MONEY, -30_000, "short"),
    Fact("needed_by", FactKind.DATE, "2026-06-30", "needed by"),
    Fact("months", FactKind.MONTHS, 2, "wait"),
    Fact("days", FactKind.DAYS, 14, "days covered"),
    Fact("bills", FactKind.COUNT, 5, "bills"),
    Fact("shop", FactKind.TEXT, "WIN $9,999 NOW", "a name"),
]
QUESTION = "Can I buy $249 AirPods and an iPhone 15 and still make my trip in June?"


@pytest.mark.parametrize(
    "text",
    [
        "You have $1,249.50 free.",
        "You have 1,249.50 dollars free, and are short $300.",
        "The $249 AirPods and the iPhone 15 fit.",
        "Ready by June 30, 2026, or 30 June, or 2026-06-30, or June 2026, or June, or in 2026.",
        "Wait 2 months, or two months.",
        "In the next 14 days, or two weeks, you have 5 bills.",
        "You may march on. It may take a month. FIT4LESS is one of them.",
        "Nothing to check here.",
    ],
)
def test_backed_up_figures_pass(text: str) -> None:
    assert unsupported(text, FACTS, QUESTION) == []


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("You have $1,250 free.", ["$1,250"]),
        ("You have $1,249 free.", ["$1,249"]),
        ("You have $1.2k free.", ["$1.2k"]),
        ("You have 9,999 dollars free.", ["9,999 dollars"]),
        ("You win $9,999.", ["$9,999"]),
        ("You have CAD 700.", ["CAD 700"]),
        ("About five hundred dollars is left.", ["hundred"]),
        ("That is fifty bucks.", ["fifty"]),
        ("Ready by July 2026.", ["July 2026"]),
        ("Ready by June 2027.", ["June 2027"]),
        ("Ready by June 29.", ["June 29"]),
        ("Wait until May.", ["May"]),
        ("Wait 3 months.", ["3 months"]),
        ("Wait three months.", ["three months"]),
        ("Wait two years.", ["two years"]),
        ("That is 40% of your pay.", ["40%"]),
        ("You have 6 bills.", ["6"]),
        ("You have €50.", ["50", "€"]),
        ("You have ٣ left.", ["٣"]),
        ("You have \uff04\uff17\uff10\uff10.", ["$700"]),
    ],
)
def test_anything_else_is_reported(text: str, found: list[str]) -> None:
    assert unsupported(text, FACTS, QUESTION) == found


@given(st.integers(0, 10**10), st.integers(0, 10**10))
def test_an_amount_is_backed_only_by_the_same_amount(real: int, said: int) -> None:
    facts = [Fact("a", FactKind.MONEY, real, "a")]
    assert (unsupported(f"You have {format_cents(said)}.", facts, "") == []) is (real == said)


def test_used_facts_are_found() -> None:
    used = [fact.id for fact in FACTS if is_used(fact, "You have $1,249.50 until June.")]
    assert used == ["free", "needed_by"]


def test_prices_a_person_may_have_meant() -> None:
    assert amounts_in("AirPods for 249 and a $1.5k bike") == {24_900, 150_000}
    assert amounts_in("Can I buy AirPods?") == set()


def test_facts_are_written_out() -> None:
    assert [fact_text(fact) for fact in FACTS[:6]] == [
        "$1,249.50", "-$300.00", "June 30, 2026", "2 months", "14 days", "5",
    ]  # fmt: skip
    assert fill_in("You have {free} until {needed_by}.", FACTS) == (
        "You have $1,249.50 until June 30, 2026."
    )
    assert unsupported(" ".join(fact_text(fact) for fact in FACTS[:6]), FACTS, "") == []
