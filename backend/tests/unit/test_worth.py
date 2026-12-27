from datetime import date, timedelta

import pytest

from affordly.domain.categories import ESSENTIAL, Category
from affordly.domain.goals import Goal
from affordly.domain.ledger import Entry
from affordly.domain.recurring import Rhythm, find_recurring
from affordly.domain.worth import (
    Decision,
    GoalBoost,
    LeakKind,
    Opinion,
    Review,
    review_spending,
    shops,
)

END = date(2026, 3, 31)
START = END - timedelta(days=89)


def spend(
    merchant: str, category: str, cents: int, times: int = 1, *, account: str = "a", every: int = 5
) -> list[Entry]:
    return [
        Entry(account, END - timedelta(days=n * every), merchant, -cents, category)
        for n in range(times)
    ]


def review(
    entries: list[Entry],
    *,
    decisions: list[Decision] | None = None,
    goals: list[Goal] | None = None,
    needs: frozenset[str] = ESSENTIAL,
) -> Review:
    # A deposit on the first and last day, so every test covers the whole window.
    span = [Entry("a", day, "PAY", 100, Category.INCOME) for day in (START, END)]
    return review_spending(
        entries=[*span, *entries],
        recurring=find_recurring(entries, END),
        typical={Category.GROCERIES: 30_000, Category.DINING: 20_000},
        needs=needs,
        goals=goals or [],
        decisions=decisions or [],
    )


@pytest.mark.parametrize(
    ("entries", "kind"),
    [
        (spend("MONTHLY FEE", Category.FEES, 1_195), LeakKind.FEES),
        (spend("UBER EATS", Category.DINING, 3_000), LeakKind.DELIVERY),
        (spend("OLG LOTTERY", Category.UNCATEGORIZED, 2_000), LeakKind.GAMBLING),
        (spend("MONEY MART", Category.UNCATEGORIZED, 5_000), LeakKind.BORROWING),
        (spend("7-ELEVEN", Category.UNCATEGORIZED, 900), LeakKind.CONVENIENCE),
        (spend("NETFLIX", Category.SUBSCRIPTIONS, 1_899, 3, every=30), LeakKind.SUBSCRIPTION),
        (spend("TIM HORTONS", Category.DINING, 600, 15), LeakKind.SMALL_HABIT),
        (spend("AMAZON.CA", Category.SHOPPING, 4_000, 9, every=9), LeakKind.OFTEN),
    ],
)
def test_each_kind_of_leak_is_found(entries: list[Entry], kind: LeakKind) -> None:
    found = review(entries)
    [leak] = [*found.waste, *found.maybe]
    assert leak.kind is kind
    assert leak in (found.waste if leak.is_waste else found.maybe)


def test_a_price_rise_is_named_before_the_subscription() -> None:
    old = spend("NETFLIX", Category.SUBSCRIPTIONS, 1_899, 4, every=30)
    newest = Entry("a", END, "NETFLIX", -2_099, Category.SUBSCRIPTIONS)
    [leak] = review([*old[1:], newest]).maybe
    assert leak.kind is LeakKind.PRICE_RISE


@pytest.mark.parametrize(
    "entries",
    [
        spend("NO FRILLS", Category.GROCERIES, 900, 15),
        spend("PRESTO FARE", Category.TRANSPORT, 330, 40, every=2),
        spend("MAPLEVIEW RENT", Category.HOUSING, 150_000, 3, every=30),
        spend("KESTREL & CO", Category.UNCATEGORIZED, 900, 15),
        spend("KINTON RAMEN", Category.DINING, 3_000, 2),
        spend("DEPARTMENT STORE", Category.SHOPPING, 9_000),
    ],
)
def test_needs_and_the_odd_treat_are_left_alone(entries: list[Entry]) -> None:
    found = review(entries)
    assert (found.waste, found.maybe) == ([], [])


def test_a_category_marked_as_a_need_is_left_alone() -> None:
    entries = spend("UBER EATS", "own_0000000000000000", 3_000, 5)
    assert review(entries).waste
    assert not review(entries, needs=ESSENTIAL | {"own_0000000000000000"}).waste


def test_amounts_are_for_a_usual_month_and_refunds_count() -> None:
    bought = spend("UBER EATS", Category.DINING, 3_000, 9)
    refund = Entry("a", END, "UBER EATS", 3_000, Category.DINING)
    [leak] = review([*bought, refund]).waste
    # $240 over 90 days.
    assert leak.shop.monthly_cents == 8_111
    assert (leak.shop.times_a_month, leak.shop.each_cents) == (3, 3_000)


def test_a_steady_bill_costs_what_it_says() -> None:
    # Four of these fall in the ninety days, which is not $16 a month.
    [fee] = review(spend("MONTHLY FEE", Category.FEES, 1_195, 4, every=30)).waste
    assert (fee.shop.monthly_cents, fee.shop.each_cents) == (1_195, 1_195)
    assert (fee.shop.times_a_month, fee.shop.rhythm) == (1, Rhythm.MONTHLY)


def test_a_refund_still_counts_for_a_steady_bill() -> None:
    fees = spend("MONTHLY FEE", Category.FEES, 1_195, 4, every=30)
    [fee] = review([*fees, Entry("a", END, "MONTHLY FEE", 1_195, Category.FEES)]).waste
    assert fee.shop.rhythm is None


def test_a_few_days_are_not_stretched_to_a_month() -> None:
    found = shops(spend("UBER EATS", Category.DINING, 3_000, 2, every=1))
    assert found["UBER EATS"].monthly_cents == 6_083


def test_an_account_with_no_recent_statements_is_ignored() -> None:
    old = Entry("b", END - timedelta(days=63), "UBER EATS", -3_000, Category.DINING)
    assert "UBER EATS" not in shops([old, *spend("CAFE", Category.DINING, 500)])


def test_what_the_person_says_wins() -> None:
    entries = [*spend("UBER EATS", Category.DINING, 3_000, 3), *spend("OLG", Category.GIVING, 500)]
    kept = Decision("UBER EATS", Opinion.KEEP, END, 3_000)
    found = review(entries, decisions=[kept])
    assert [leak.shop.merchant for leak in found.waste] == ["OLG"]
    assert [shop.merchant for shop in found.kept] == ["UBER EATS"]


def test_progress_compares_the_same_number_of_days() -> None:
    entries = spend("UBER EATS", Category.DINING, 1_000, 3)
    cut = Decision("UBER EATS", Opinion.CUT, END - timedelta(days=10), 7_300)
    [progress] = review(entries, decisions=[cut]).cutting
    # $73 a month is $24 over ten days. The purchase on the day of the decision is not counted.
    assert (progress.days, progress.since_cents, progress.saved_cents) == (10, 2_000, 400)


def test_progress_waits_for_a_week_of_newer_statements() -> None:
    entries = spend("UBER EATS", Category.DINING, 1_000, 3)
    for days in (-20, 0, 6):
        cut = Decision("UBER EATS", Opinion.CUT, END - timedelta(days=days), 7_300)
        [progress] = review(entries, decisions=[cut]).cutting
        assert (progress.days, progress.saved_cents) == (max(days, 0), None)


def test_progress_only_counts_days_the_card_statement_covers() -> None:
    card = [
        Entry("card", END - timedelta(days=n), "UBER EATS", -1_000, Category.DINING)
        for n in (20, 25)
    ]
    cut = Decision("UBER EATS", Opinion.CUT, END - timedelta(days=22), 7_300)
    [progress] = review(card, decisions=[cut]).cutting
    assert (progress.days, progress.saved_cents) == (2, None)


def test_wasted_money_would_finish_a_goal_sooner() -> None:
    entries = spend("UBER EATS", Category.DINING, 9_863, 3)
    goal = Goal("1", "Trip", 100_000, 0, 10_000, None)
    assert review(entries, goals=[goal]).boost == GoalBoost("Trip", 5)
    assert review(entries).boost is None
    assert review([], goals=[goal]).boost is None


def test_needs_and_wants_add_up() -> None:
    found = review([])
    assert (found.needs_cents, found.wants_cents) == (30_000, 20_000)
    assert found.needs == {Category.GROCERIES: 30_000}
