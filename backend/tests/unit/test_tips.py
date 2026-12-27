from dataclasses import replace
from datetime import date

import pytest

from affordly.domain.categories import Category
from affordly.domain.gaps import Gap
from affordly.domain.goals import Goal
from affordly.domain.periods import Month
from affordly.domain.recurring import RecurringCharge, Rhythm
from affordly.domain.spending import CategoryChange, MonthComparison
from affordly.domain.tips import MAX_TIPS, TipInput, TipKind, find_tips

TODAY = date(2026, 3, 20)
CALM = TipInput(
    comparison=MonthComparison(
        month=Month(2026, 3),
        through_day=20,
        is_partial=True,
        has_previous=True,
        current_cents=0,
        previous_cents=0,
        categories=[],
        current_running_cents=[],
        previous_running_cents=[],
    ),
    typical={Category.GROCERIES: 50_000},
    recurring=[],
    income_cents=None,
    goals=[],
    as_of=TODAY,
)


def charge(merchant: str, previous: int | None = None) -> RecurringCharge:
    return RecurringCharge(
        merchant=merchant,
        category=Category.SUBSCRIPTIONS,
        rhythm=Rhythm.MONTHLY,
        latest_cents=2_000,
        monthly_cents=2_000,
        charge_count=4,
        last_charged=TODAY,
        next_expected=date(2026, 4, 20),
        is_active=True,
        previous_cents=previous,
    )


def rise(current: int, previous: int, category: Category = Category.DINING) -> TipInput:
    change = CategoryChange(category, current, previous)
    return replace(CALM, comparison=replace(CALM.comparison, categories=[change]))


def only(data: TipInput) -> tuple[TipKind, dict[str, int | str]]:
    [tip] = find_tips(data)
    return tip.kind, {fact.id: fact.value for fact in tip.facts}


def test_nothing_to_say() -> None:
    assert find_tips(CALM) == []


def test_overspending() -> None:
    assert only(replace(CALM, income_cents=45_000)) == (TipKind.OVERSPENDING, {"short": 5_000})


def test_money_left_over_suggests_a_goal() -> None:
    data = replace(CALM, income_cents=60_000)
    assert only(data) == (TipKind.START_A_GOAL, {"left": 10_000})
    goal = Goal("1", "Trip", 100, 0, 100, None)
    assert find_tips(replace(data, goals=[goal])) == []


def test_fees() -> None:
    data = replace(CALM, typical={Category.FEES: 1_695})
    assert only(data) == (TipKind.FEES, {"fees": 1_695, "yearly": 20_340})
    assert find_tips(replace(CALM, typical={Category.FEES: 499})) == []


def test_price_rise() -> None:
    kind, facts = only(replace(CALM, recurring=[charge("NETFLIX", 1_800)]))
    assert kind is TipKind.PRICE_RISE
    assert facts == {"merchant": "NETFLIX", "increase": 200, "latest": 2_000}


def test_subscriptions_need_at_least_two() -> None:
    assert find_tips(replace(CALM, recurring=[charge("A")])) == []
    kind, facts = only(replace(CALM, recurring=[charge("A"), charge("B")]))
    assert (kind, facts) == (TipKind.SUBSCRIPTIONS, {"monthly": 4_000, "yearly": 48_000})


def test_goal_behind_schedule() -> None:
    goal = Goal("1", "Trip", 100_000, 0, 10_000, date(2026, 7, 20))
    kind, facts = only(replace(CALM, goals=[goal]))
    assert kind is TipKind.GOAL_BEHIND
    assert facts == {"goal": "Trip", "required": 25_000, "planned": 10_000}


@pytest.mark.parametrize(
    ("data", "shown"),
    [
        (rise(14_000, 10_000), True),
        (rise(13_999, 10_000), False),
        (rise(105_000, 100_000), False),
        (rise(50_000, 0, Category.UNCATEGORIZED), False),
    ],
)
def test_only_noticeable_rises_are_mentioned(data: TipInput, shown: bool) -> None:
    assert [tip.kind for tip in find_tips(data)] == ([TipKind.CATEGORY_RISE] if shown else [])


def test_at_most_a_few_tips() -> None:
    data = replace(
        rise(50_000, 10_000),
        typical={Category.FEES: 5_000},
        income_cents=100,
        recurring=[charge("A", 100), charge("B")],
    )
    data = replace(data, goals=[Goal("1", "Trip", 100_000, 0, 10_000, date(2026, 7, 20))])
    data = replace(data, unsorted_count=2, oldest_balance=("Visa", date(2026, 1, 1)))
    tips = find_tips(data)
    watch = [tip.kind for tip in tips if tip.is_warning]
    steps = [tip.kind for tip in tips if not tip.is_warning]
    assert watch == [TipKind.OVERSPENDING, TipKind.PRICE_RISE, TipKind.GOAL_BEHIND]
    assert steps == [TipKind.SORT, TipKind.OLD_BALANCE, TipKind.FEES]
    assert len(watch) == len(steps) == MAX_TIPS


def test_a_fresh_balance_is_left_alone() -> None:
    assert find_tips(replace(CALM, oldest_balance=("Visa", date(2026, 3, 1)))) == []


def test_a_missing_statement_is_named() -> None:
    gap = Gap(date(2026, 2, 1), date(2026, 2, 28))
    kind, facts = only(replace(CALM, missing=("Visa", gap)))
    assert kind is TipKind.MISSING_STATEMENT
    assert facts == {"account": "Visa", "start": "2026-02-01", "end": "2026-02-28"}


def test_waste_covers_fees_too() -> None:
    data = replace(CALM, typical={Category.FEES: 1_695}, wasted_monthly_cents=9_000)
    assert only(data) == (TipKind.WASTE, {"wasted": 9_000, "yearly": 108_000})
    assert only(replace(data, wasted_monthly_cents=1_999))[0] is TipKind.FEES
