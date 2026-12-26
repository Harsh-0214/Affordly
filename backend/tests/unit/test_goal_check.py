from dataclasses import replace
from datetime import date

import pytest

from affordly.domain.affordability import MoneyNow, Verdict, can_afford, monthly_surplus
from affordly.domain.goal_check import GoalOutcome, check_goal, verdict_with_goal
from affordly.domain.goals import Goal

TODAY = date(2026, 3, 1)
JUNE = date(2026, 6, 30)
# $2,000 is free now, and $1,000 a month is left before goals.
MONEY = MoneyNow(300_000, 100_000, 400_000, 300_000, 0, 0, TODAY)


def trip(remaining: int, monthly: int = 25_000, deadline: date | None = JUNE) -> Goal:
    return Goal("trip", "Trip", 500_000, 500_000 - remaining, monthly, deadline)


def test_monthly_surplus_takes_off_spending_scheduled_payments_and_goals() -> None:
    money = replace(MONEY, scheduled_monthly_cents=5_000)
    surplus = monthly_surplus(money, [trip(100_000)])
    assert (surplus.goal_saving_cents, surplus.left_over_cents) == (25_000, 70_000)
    assert can_afford(1, money, [trip(100_000)], TODAY).monthly_free_cents == 70_000


@pytest.mark.parametrize(
    ("price", "remaining", "outcome", "shortfall", "verdict"),
    [
        # Three whole months fit before June 30, so the plan adds $750.
        (24_900, 75_000, GoalOutcome.ON_TIME, 0, Verdict.YES),
        (24_900, 75_001, GoalOutcome.NEEDS_TOP_UP, 1, Verdict.YES),
        (100_000, 175_000, GoalOutcome.NEEDS_TOP_UP, 100_000, Verdict.YES),
        (100_001, 175_000, GoalOutcome.PURCHASE_BLOCKS, 100_000, Verdict.NO),
        (100, 275_000, GoalOutcome.PURCHASE_BLOCKS, 200_000, Verdict.NO),
        (100, 275_001, GoalOutcome.LATE_ANYWAY, 200_001, Verdict.NO),
        # The purchase alone has to wait, and the goal is fine.
        (230_000, 75_000, GoalOutcome.ON_TIME, 0, Verdict.NOT_YET),
        (9_000_000, 75_000, GoalOutcome.ON_TIME, 0, Verdict.NO),
    ],
)
def test_a_purchase_and_a_goal_together(
    price: int, remaining: int, outcome: GoalOutcome, shortfall: int, verdict: Verdict
) -> None:
    goal = trip(remaining)
    answer = can_afford(price, MONEY, [goal], TODAY)
    check = check_goal(answer, goal, None, TODAY)
    assert (check.outcome, check.shortfall_cents, check.needed_by) == (outcome, shortfall, JUNE)
    assert verdict_with_goal(answer, check) is verdict


def test_the_date_in_the_question_wins_over_the_deadline() -> None:
    goal = trip(75_000)
    answer = can_afford(100, MONEY, [goal], TODAY)
    check = check_goal(answer, goal, date(2026, 5, 1), TODAY)
    assert (check.needed_by, check.shortfall_cents) == (date(2026, 5, 1), 25_000)


def test_without_any_date_there_is_nothing_to_miss() -> None:
    goal = trip(75_000, deadline=None)
    check = check_goal(can_afford(100, MONEY, [goal], TODAY), goal, None, TODAY)
    assert (check.outcome, check.needed_by) == (GoalOutcome.NO_DATE, None)
    assert check.finish_date == JUNE.replace(day=1)
