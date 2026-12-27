from dataclasses import replace
from datetime import date

import pytest

from affordly.domain.categories import NOT_SPENDING, Category
from affordly.domain.gaps import Gap
from affordly.domain.goals import Goal
from affordly.domain.periods import Month
from affordly.domain.recurring import RecurringCharge, Rhythm
from affordly.domain.spending import CategoryChange, MonthComparison, MonthGrid
from affordly.domain.tip_words import ANY_SUGGESTION, MORE, SUGGESTIONS
from affordly.domain.tips import MAX_TIPS, Limit, TipInput, TipKind, find_tips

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
    grid=MonthGrid([], [], [], []),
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
    data = replace(data, unsorted_shops=2, oldest_balance=("Visa", date(2026, 1, 1)))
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


def said(data: TipInput) -> str:
    [tip] = find_tips(data)
    return "".join(part.text or f"<{part.fact}>" for part in tip.segments)


def test_a_rise_sounds_like_a_friend_and_comes_with_a_suggestion() -> None:
    data = rise(50_000, 10_000)
    assert said(data) == "You ate out a lot more this month than last month! That is <rise> extra."
    [tip] = find_tips(data)
    assert tip.suggestion.startswith("Next month, ")

    past = replace(data, comparison=replace(data.comparison, is_partial=False))
    assert said(past).startswith("You ate out a lot more in March than in February!")
    assert "Next month" not in find_tips(past)[0].suggestion


def grid(*cents: int, first: Month = Month(2026, 1), category: str = Category.SHOPPING) -> TipInput:
    months = [first.shift(index) for index in range(len(cents))]
    comparison = replace(CALM.comparison, month=months[-1])
    row = (category, list(cents))
    return replace(CALM, comparison=comparison, grid=MonthGrid(months, [row], [], []))


def test_the_biggest_month_of_the_year() -> None:
    data = grid(5_000, 4_000, 5_000, 20_000)
    assert said(data) == (
        "New record! This month you spent the most on <category> all year! It came to <spent>."
    )
    assert only(data)[1] == {"category": "shopping", "spent": 20_000}


def test_a_record_only_claims_the_months_it_knows() -> None:
    data = grid(5_000, 4_000, 5_000, 20_000, first=Month(2026, 6))
    assert "in the <months> we can see" in said(data)
    assert only(data)[1]["months"] == 4


@pytest.mark.parametrize(
    "data",
    [
        grid(5_000, 4_000, 20_000),  # Too few months to call it a record.
        grid(5_000, 20_000, 5_000, 20_000),  # A tie.
        grid(5_000, 5_000, 5_000, 8_000),  # Too small to mention.
        grid(5_000, 4_000, 5_000, 20_000, category=Category.UNCATEGORIZED),
        grid(5_000, 4_000, 5_000, 20_000, first=Month(2025, 11)),  # Mostly last year.
    ],
)
def test_no_record(data: TipInput) -> None:
    assert find_tips(data) == []


def test_every_category_has_its_own_words() -> None:
    spending = set(Category) - NOT_SPENDING - {Category.UNCATEGORIZED}
    assert set(MORE) == set(SUGGESTIONS) == spending
    lines = [
        *MORE.values(),
        *ANY_SUGGESTION,
        *(line for pair in SUGGESTIONS.values() for line in pair),
    ]
    assert not any(character.isdigit() for line in lines for character in line)


def test_own_categories_are_named() -> None:
    change = CategoryChange("own_1", 50_000, 10_000)
    data = replace(CALM, comparison=replace(CALM.comparison, categories=[change]))
    assert said(data).startswith("<category> cost you a lot more this month")


def test_a_limit_warns_when_it_is_close_and_when_it_is_passed() -> None:
    def kinds(spent: int, limit: int = 10_000) -> list[TipKind]:
        data = replace(CALM, limits=[Limit(Category.DINING, limit, spent)])
        return [tip.kind for tip in find_tips(data)]

    assert kinds(7_999) == kinds(0, 0) == []
    assert kinds(8_000) == kinds(10_000) == [TipKind.NEAR_LIMIT]
    assert kinds(10_001) == kinds(1, 0) == [TipKind.OVER_LIMIT]


def test_the_limit_that_matters_most_is_the_one_we_mention() -> None:
    limits = [
        Limit(Category.DINING, 10_000, 10_500),
        Limit(Category.SHOPPING, 10_000, 14_000),
        Limit(Category.TRAVEL, 10_000, 8_500),
    ]
    over, near = find_tips(replace(CALM, limits=limits))
    assert {fact.id: fact.value for fact in over.facts} == {
        "category": Category.SHOPPING,
        "over": 4_000,
        "limit": 10_000,
    }
    assert {fact.id: fact.value for fact in near.facts}["days"] == 11


def test_a_month_that_is_over_has_nothing_left_to_be_careful_with() -> None:
    month = replace(CALM.comparison, through_day=31)
    data = replace(CALM, comparison=month, limits=[Limit(Category.DINING, 10_000, 9_000)])
    assert find_tips(data) == []
