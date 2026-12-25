from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.goals import (
    MAX_MONTHS,
    Goal,
    GoalStatus,
    months_to_cover,
    project_goal,
    required_monthly,
)

TODAY = date(2026, 1, 31)


def goal(
    target: int = 120_000, saved: int = 0, monthly: int = 0, deadline: date | None = None
) -> Goal:
    return Goal("g", "Trip", target, saved, monthly, deadline)


def test_projection_counts_whole_months_from_month_end() -> None:
    result = project_goal(goal(saved=20_001, monthly=50_000), TODAY)
    assert result.projected_date == date(2026, 3, 31)
    assert result.percent == 16
    assert result.remaining_cents == 99_999


@pytest.mark.parametrize(
    ("made", "status"),
    [
        (goal(saved=120_000), GoalStatus.DONE),
        (goal(saved=150_000, deadline=date(2020, 1, 1)), GoalStatus.DONE),
        (goal(monthly=10_000), GoalStatus.ON_TRACK),
        (goal(), GoalStatus.NO_PLAN),
        (goal(monthly=10_000, deadline=date(2027, 1, 31)), GoalStatus.ON_TRACK),
        (goal(monthly=9_999, deadline=date(2027, 1, 31)), GoalStatus.BEHIND),
        (goal(monthly=10_000, deadline=TODAY), GoalStatus.OVERDUE),
        (goal(target=10_000_000_000, monthly=1), GoalStatus.BEHIND),
    ],
)
def test_status(made: Goal, status: GoalStatus) -> None:
    assert project_goal(made, TODAY).status is status


def test_required_amount_rounds_up_and_needs_a_future_deadline() -> None:
    assert required_monthly(goal(target=100_000, deadline=date(2026, 4, 30)), TODAY) == 33_334
    assert required_monthly(goal(deadline=date(2026, 2, 10)), TODAY) == 120_000
    assert required_monthly(goal(deadline=TODAY), TODAY) is None
    assert required_monthly(goal(), TODAY) is None


def test_months_to_cover_limits() -> None:
    assert months_to_cover(0, 0) == 0
    assert months_to_cover(1, 0) is None
    assert months_to_cover(MAX_MONTHS, 1) == MAX_MONTHS
    assert months_to_cover(MAX_MONTHS + 1, 1) is None


@given(
    st.integers(1, 100_000_000),
    st.integers(1, 5_000),
    st.dates(date(2020, 1, 1), date(2060, 1, 1)),
)
def test_saving_the_required_amount_always_meets_the_deadline(
    target: int, days_ahead: int, today: date
) -> None:
    deadline = date.fromordinal(today.toordinal() + 31 + days_ahead)
    needed = required_monthly(goal(target=target, deadline=deadline), today)
    assert needed is not None
    plan = goal(target=target, monthly=needed, deadline=deadline)
    assert project_goal(plan, today).status is GoalStatus.ON_TRACK
